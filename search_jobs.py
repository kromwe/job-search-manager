#!/usr/bin/env python3
"""Job Search Manager Public Edition 1.0.0. Durable, resumable provider tasks and local reports."""
import argparse, concurrent.futures as cf, csv, hashlib, html, json, os, re, sqlite3, subprocess, sys, time, uuid, webbrowser
from pathlib import Path
from datetime import datetime, timezone
import providers as p
from contextlib import contextmanager
import matching as m
import tracking
from description_format import format_description
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('JOBSEARCH_DATA',str(Path.home()/'Library/Application Support/JobSearchManagerPublic'))).expanduser().resolve()
REPORTS=DATA/'Reports'
SITES=['indeed','glassdoor','linkedin','google','zip_recruiter','ATS','ATS extended','Career sites','Remote feeds','Optional APIs']
DEFAULT_SITES=['ATS']
CATEGORIES=list(p.PROFILES)

@contextmanager
def db():
    DATA.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DATA/'jobs.sqlite3',timeout=30); c.executescript('''CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, settings TEXT, started TEXT, finished TEXT); CREATE TABLE IF NOT EXISTS tasks(run TEXT, name TEXT, status TEXT, seconds REAL, detail TEXT, PRIMARY KEY(run,name)); CREATE TABLE IF NOT EXISTS jobs(run TEXT, id TEXT, payload TEXT, PRIMARY KEY(run,id)); CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY); CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY, status TEXT);''')
    try:
        with c: yield c
    finally: c.close()

def configure(a):
    DATA.mkdir(parents=True,exist_ok=True); p.ROOT=DATA; p.BOARDS=DATA/'job_boards.json'; p.CACHE=DATA/'descriptions.json'; p.BOARD_CACHE=DATA/'employer_platforms.json'; p.QUICK=a.quick; p.MAX_AGE_HOURS=a.days*24; p.MIN_SALARY=a.min_salary
    if not p.BOARDS.exists():
        old=ROOT/'job_boards.json'; p.BOARDS.write_text(old.read_text() if old.exists() else '{}')

def location(r):
    loc=r['location']; d=r['description']; foreign=r'\b(?:israel|mexico(?!\s*,?\s*(?:us|usa)\b)|tel aviv|bengaluru|bangalore|india|canada|toronto|vancouver|london|united kingdom|germany|france|poland|australia|singapore|japan|china|brazil|argentina|colombia|philippines|romania|spain|portugal|netherlands|ireland|ukraine|czechia|sweden|finland|denmark|switzerland|italy|south africa|pakistan|vietnam|indonesia|malaysia|emea|apac)\b'
    us=bool(re.search(r'\b(?:united states|usa|u\.s\.|us|worldwide|global|anywhere)\b',loc,re.I))
    if re.search(foreign,loc,re.I) and not us and not re.search(r'\bnew mexico\b',loc,re.I): return 'excluded'
    if re.search(r'\b(?:this (?:role|position|job) is|work arrangement:)\s*(?:a\s+)?(?:hybrid|on.site|onsite|in.office)\b|\brequired to (?:work|be) (?:on.site|in the office)\b',d,re.I): return 'excluded'
    result=p.remote_status(r)
    if result=='confirmed' and not us: return 'review'
    if result=='confirmed' and re.search(r'\b(?:CA|NY|IL|OR|WA|TX|MA|CO|FL|VA|MD|NJ|PA|OH|GA|NC|AZ|UT|MI|MN|WI|TN|IN|MO|NV|CT|RI|NH|VT|ME|ID|MT|WY|ND|SD|NE|KS|OK|AR|LA|MS|AL|KY|WV|DE|HI|AK|NM|IA)\b',loc): return 'review'
    return result

def task_worker(a,name):
    configure(a); p.HEALTH.clear(); s=p.requests.Session(); rows=[]
    if name.startswith('board:'):
        _,kind,company,slug=name.split(':',3); p.boards_config=lambda:{kind:[{'company':company,'slug':slug}]}; rows=p.company_boards(s)
    elif name.startswith('site:'):
        site=name.split(':')[1]; from jobspy import scrape_jobs
        empty=0; blocked=0
        class Capture(p.logging.Handler):
            def __init__(self): super().__init__(); self.msg=[]
            def emit(self,r): self.msg.append(r.getMessage())
        for q in queries(a):
            cap=Capture(); logs=[p.logging.getLogger(),p.logging.getLogger('JobSpy:'+site.capitalize()),p.logging.getLogger('JobSpy:LinkedIn' if site=='linkedin' else 'JobSpy:'+site.title())]; logs=list(dict.fromkeys(logs)); [l.addHandler(cap) for l in logs]
            try:
                opts=dict(site_name=[site],search_term=q,location='United States',results_wanted=min(a.results,5) if a.quick else a.results,hours_old=a.days*24,country_indeed='USA',is_remote=True)
                if site=='google': opts['google_search_term']=q+' remote United States'
                if site=='linkedin': opts.pop('is_remote'); opts.update(search_term=q+' remote',results_wanted=min(opts['results_wanted'],25),fetch_description=False)
                if site=='glassdoor': opts['fetch_description']=True
                df=scrape_jobs(**opts); batch=[]
                if df is not None:
                    for _,j in df.iterrows(): batch.append(p.make_record(title=j.get('title'),company=j.get('company'),location=j.get('location'),description=p.plain(j.get('description')),site=site,url=p.clean(j.get('job_url_direct')) or p.clean(j.get('job_url')),source_url=j.get('job_url'),direct_url=j.get('job_url_direct'),date_posted=j.get('date_posted'),remote_flag=j.get('is_remote'),salary_min=j.get('min_amount'),salary_max=j.get('max_amount'),salary_interval=j.get('interval'),employment=j.get('job_type')))
                rows.extend(batch); store(a.run,batch); msg=' '.join(cap.msg); hit=bool(re.search(r'\b(?:429|403|307)\b',msg)); blocked=blocked+1 if hit else 0; empty=empty+1 if not batch else 0; print(f'{site}: {q}: {len(batch)}'+(' [rate limited]' if hit else ''),flush=True)
                if blocked>=2 or empty>=3: return rows,'partial' if rows else 'unavailable'
            finally:
                for l in logs:l.removeHandler(cap)
            time.sleep(1 if site=='linkedin' else .2)
    elif name=='ATS extended': rows=p.additional_boards(s)+p.new_boards(s)
    elif name=='Career sites':
        from bs4 import BeautifulSoup
        seeds={**p.SEEDS,**p.read_dict(p.BOARDS).get('career_sites',{})}; seeds=list(seeds.items())[:2] if a.quick else list(seeds.items())
        for company,seed in seeds:
            try:
                response=s.get(seed,timeout=12); response.raise_for_status(); soup=BeautifulSoup(response.text,'html.parser'); links=set()
                for tag in soup.select('a[href]'):
                    u=p.urljoin(response.url,tag['href']).split('#')[0].split('?')[0]
                    if p.allowed_career_link(seed,u,company) and re.search(r'/jobs/\d+(?:[-/]|$)|/postings/[a-f0-9-]{20,}|/jobs/[a-f0-9-]{20,}',u,re.I) and not re.search(r'/application|/hiring-process',u): links.add(u)
                for u in sorted(links)[:100]:
                    try:
                        r=p.extract_page(s,u,company)
                        if r: rows.append(r); store(a.run,[r])
                    except Exception as e: print(company,type(e).__name__,flush=True)
                print(company,len(links),'posting links',flush=True)
            except Exception as e: print(company,type(e).__name__,flush=True)
    elif name=='Remote feeds': rows=p.remote_feeds(s)+p.extra_sources(s)+p.more_feeds(s)
    elif name=='Optional APIs': p.QUERIES=tuple(queries(a)); rows=p.optional_search(s)
    return rows,'partial' if any(x['Status'] in ('failed','partial') for x in p.HEALTH) else 'ok' if rows else 'empty'

def queries(a):
    base=['Linux Systems Engineer','DevOps Engineer','QA Engineer','Technical Support Engineer','Application Support Engineer','IT Manager'] if a.quick else p.QUERIES
    return [q for q in base if p.role_family(p.make_record(title=q)) in a.categories]

def store(run,rows):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for r in rows:
            if not r['url'] or not r['title']: continue
            k=p.identity(r); old=c.execute('SELECT payload FROM jobs WHERE run=? AND id=?',(run,k)).fetchone()
            if old:
                previous=json.loads(old[0]); merged=p.merge_records([previous,r]); r=next(iter(merged.values())); r['sources']=', '.join(sorted(set(filter(None,(previous.get('sources','')+', '+r.get('sources','')).split(', ')))))
            else:r['sources']=r['site']
            c.execute('INSERT OR REPLACE INTO jobs VALUES(?,?,?)',(run,k,json.dumps(r)))

def worker(a):
    start=time.monotonic(); status='failed'; detail=''
    try: rows,status=task_worker(a,a.worker); store(a.run,rows)
    except Exception as e: detail=str(e); print(a.worker,detail,flush=True)
    with db() as c:c.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?)',(a.run,a.worker,status,time.monotonic()-start,detail))

def report(a,final=False):
    with db() as c:
        records=c.execute('SELECT id,payload FROM jobs WHERE run=?',(a.run,)).fetchall(); seen={x[0] for x in c.execute('SELECT id FROM seen')}; decisions=dict(c.execute('SELECT id,status FROM decisions')); tasks=c.execute('SELECT name,status,seconds,detail FROM tasks WHERE run=?',(a.run,)).fetchall()
    rawrows=[(k,json.loads(raw)) for k,raw in records]; p.build_recovery_index(r for k,r in rawrows)
    for k,r in rawrows:
        if len(r['description'])<300:
            candidates=[x for x in p.RECOVERY.get((p.norm_title(r['company']),p.norm_title(r['title'])),[]) if x['site']!=r['site'] and x['location'] and p.norm_title(x['location'])==p.norm_title(r['location'])]
            if len(candidates)==1:r['description']=candidates[0]['description']
    rows=[]; allrows=[]; method='Résumé evidence (local; no AI model)'; resume_text=''; resume_label='Not loaded'; print('PHASE: Screening employment and eligibility',flush=True)
    eligible=[]
    for k,r in rawrows:
        rs=location(r); es=p.employment_status(r); ds=p.date_status(r); reason=p.reject(r) or ('location excluded' if rs=='excluded' else 'employment excluded' if es=='excluded' else 'old' if ds=='old' else 'category' if p.role_family(r) not in a.categories else '')
        gate, _ = m.gates(r['description'],r['title'])
        reason=reason or gate
        if not reason: eligible.append((k,r,rs,es,ds))
        allrows.append(dict(ID=k,Title=r['title'],Company=r['company'],Location=r['location'],Source=r.get('sources',r['site']),Reason=reason,URL=r['url']))
    try:
        path,pages,resume_text=m.load(a.resume_file or '')
        resume_label=f'{path.name} | {len(pages)} pages | {len(resume_text)} characters | SHA256 {hashlib.sha256(path.read_bytes()).hexdigest()[:12]}'
        print('RESUME LOADED: '+resume_label,flush=True)
    except Exception as exc:
        raise RuntimeError(f'Résumé matching cannot proceed: {exc}. Select a readable PDF.') from exc
    print(f'PHASE: Matching {len(eligible)} jobs against your résumé',flush=True)
    for i,(k,r,rs,es,ds) in enumerate(eligible,1):
        if i==1 or i%100==0 or i==len(eligible):print(f'MATCH: {i}/{len(eligible)}',flush=True)
        score,hits,gaps=m.assess(resume_text,r['description'],r['title']); _,mandatory=m.gates(r['description'],r['title']); flags='; '.join(filter(None,[p.review_flags(r),*mandatory,*gaps])); incomplete=len(r['description'])<300
        group='Incomplete' if incomplete else 'Near' if score<a.min_score else 'Recommended' if score>=85 and rs=='confirmed' and es in ('likely permanent','confirmed permanent') and ds=='verified' and not mandatory and not any(x.startswith('Required skills') for x in gaps) and not re.search('Degree requirement|Check state eligibility',flags) else 'Review'
        if not a.all and k in seen and k not in decisions: continue
        rows.append(dict(ID=k,Group=group,Score='' if incomplete else score,Category=p.role_family(r),Company=r['company'],Title=r['title'],Location=r['location'],Salary=r['salary'] or ' - '.join(filter(None,[r['salary_min'],r['salary_max']])),Remote=rs,Employment=es,Date=r['date_posted'],Date_status=ds,Skills=', '.join(hits),Flags=flags,Source=r.get('sources',r['site']),URL=r['url'],Description=r['description'],Decision=decisions.get(k,''),Method=method))
    rows.sort(key=lambda x:({'Recommended':0,'Review':1,'Incomplete':2,'Near':3}[x['Group']],-float(x['Score'] or 0)))
    folder=REPORTS/(a.run+("-rematch-"+uuid.uuid4().hex[:6] if a.rescore else "")); folder.mkdir(parents=True,exist_ok=True)
    def writecsv(name,data,fields):
        with (folder/name).open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for k,v in row.items()} for row in data)
    fields=list(rows[0]) if rows else ['ID','Group','Score','Category','Company','Title','Location','Salary','Remote','Employment','Date','Date_status','Skills','Flags','Source','URL','Description','Decision','Method']; writecsv('Jobs.csv',[r for r in rows if r['Group'] in ('Recommended','Review')],fields); writecsv('All_Candidates.csv',rows,fields); writecsv('Diagnostics.csv',allrows,['ID','Title','Company','Location','Source','Reason','URL']); writecsv('Provider_Health.csv',[dict(zip(['Provider','Status','Seconds','Detail'],t)) for t in tasks],['Provider','Status','Seconds','Detail'])
    e=lambda x:html.escape(str(x),quote=True); cards=[]
    for r in rows:
        url=r['URL']; link=f'<a href="{e(url)}" target="_blank" rel="noopener">Open posting</a>' if url.startswith(('https://','http://')) else ''
        cards.append(f'<article data-id="{e(r["ID"])}" data-group="{e(r["Group"])}" data-category="{e(r["Category"])}"><h2>{e(r["Title"])}</h2><b>{e(r["Company"])}</b> · {e(r["Location"])}<p>{e(r["Group"])} · Score {e(r["Score"] or "unscored")} · {e(r["Category"])} · {e(r["Salary"] or "Salary unknown")}</p><p>Remote: {e(r["Remote"])} | Employment: {e(r["Employment"])} | Date: {e(r["Date"] or "unknown")}</p><p>Skills: {e(r["Skills"])}<br>Review: {e(r["Flags"])}</p>{link}{tracking.controls(r["ID"])}<details><summary>Job description</summary><div class="job-description">{format_description(r["Description"])}</div></details></article>')
    qualified_count=sum(r['Group'] in ('Recommended','Review') for r in rows)
    page='''<!doctype html><meta charset="utf-8"><title>Job Search Manager Public Edition</title><style>body{font:16px system-ui;max-width:1000px;margin:35px auto;padding:0 20px;background:#f4f6f8;color:#182330}article{background:white;padding:18px;margin:12px 0;border:1px solid #d6dce2;border-radius:10px}h2{font-size:20px;margin:0 0 8px}input,select{padding:10px;margin:6px}details{margin-top:16px}summary{cursor:pointer;font-weight:600;color:#175c9b;padding:8px 0}.job-description{max-width:78ch;line-height:1.65;font-size:16px;overflow-wrap:anywhere;border-top:1px solid #d6dce2;padding:12px 4px}.job-description h3{font-size:17px;margin:22px 0 8px;color:#182330}.job-description p{margin:0 0 14px}.job-description ul{padding-left:25px;margin:8px 0 18px}.job-description li{margin:6px 0}a{color:#175c9b}</style>'''+f'<h1>Job Search Manager Public Edition — {"Final" if final else "Live snapshot"}</h1><p>{qualified_count} qualified for review · {len(rows)} total candidates · {len(records)} unique discoveries · {e(method)} scoring. Résumé: {e(resume_label)}. Eligibility is not independently verified.</p><input id="q" placeholder="Search jobs" oninput="filter()"><select id="g" onchange="filter()"><option value="Qualified" selected>Recommended + Review</option><option>Recommended</option><option>Review</option><option value="">All groups</option><option>Incomplete</option><option>Near</option></select><select id="c" onchange="filter()"><option value="">All categories</option>'+''.join(f'<option>{e(x)}</option>' for x in CATEGORIES)+'</select>'+tracking.toolbar()+''.join(cards)+tracking.script()
    (folder/'Results.html').write_text(page,encoding='utf-8'); print(f'Report: {folder} ({len(rows)} matches)',flush=True)
    if final and not a.quick and not a.rescore and not any(t[1] in ('failed','partial','unavailable') for t in tasks):
        with db() as c:c.executemany('INSERT OR IGNORE INTO seen VALUES(?)',[(r['ID'],) for r in rows if r['Group'] in ('Recommended','Review')])
    return folder/'Results.html'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--quick',action='store_true'); ap.add_argument('--full',action='store_true'); ap.add_argument('--all',action='store_true'); ap.add_argument('--no-ai',action='store_true'); ap.add_argument('--days',type=int,default=7); ap.add_argument('--results',type=int,default=100); ap.add_argument('--min-salary',type=int,default=0); ap.add_argument('--min-score',type=int,default=80); ap.add_argument('--resume-file'); ap.add_argument('--rescore',action='store_true'); ap.add_argument('--sites',nargs='+',choices=SITES,default=DEFAULT_SITES); ap.add_argument('--categories',nargs='+',choices=CATEGORIES,default=CATEGORIES); ap.add_argument('--only-ats',action='store_true'); ap.add_argument('--no-linkedin',action='store_true'); ap.add_argument('--no-open',action='store_true'); ap.add_argument('--resume',action='store_true'); ap.add_argument('--snapshot',action='store_true'); ap.add_argument('--run'); ap.add_argument('--worker'); ap.add_argument('--self-test',action='store_true'); a=ap.parse_args(); configure(a)
    if a.self_test:
        p.self_test(); assert location(p.make_record(location='Israel',remote_flag='true'))=='excluded'; assert location(p.make_record(location='Mexico City',remote_flag='true'))=='excluded'; assert location(p.make_record(location='Remote - United States'))=='confirmed'; print('Public edition location fixtures passed'); return
    if a.worker: worker(a); return
    if a.days<1 or a.results<1 or not 0<=a.min_score<=100: ap.error('Invalid search limits')
    if a.quick: a.all=True
    if a.only_ats:a.sites=['ATS']
    if a.no_linkedin:a.sites=[s for s in a.sites if s!='linkedin']
    if a.resume or a.snapshot or a.rescore:
        with db() as c:
            if a.run:
                old=c.execute('SELECT id,settings FROM runs WHERE id=?',(a.run,)).fetchone()
            else:
                old=c.execute('SELECT id,settings FROM runs ORDER BY started DESC LIMIT 1').fetchone()
        if not old: ap.error('No saved run')
        a.run=old[0]; settings=json.loads(old[1]); selected=a.resume_file; threshold=a.min_score; vars(a).update(settings); a.resume_file=selected or getattr(a,'resume_file',None); a.min_score=threshold if a.rescore else max(80,a.min_score)
        if a.rescore:a.all=True
    else:
        a.run=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]; settings={k:getattr(a,k) for k in ('quick','all','no_ai','days','results','min_salary','min_score','sites','categories','resume_file')};
        with db() as c:c.execute('INSERT INTO runs VALUES(?,?,?,NULL)',(a.run,json.dumps(settings),datetime.now(timezone.utc).isoformat()))
    configure(a)
    if a.snapshot: report(a); return
    if a.rescore:
        print('Run ID:',a.run,flush=True); path=report(a,True)
        if not a.no_open:tracking.open_report(path)
        return
    rp,pg,txt=m.load(a.resume_file or ''); print(f'RESUME LOADED: {rp.name} | {len(pg)} pages | {len(txt)} characters',flush=True)
    tasks=['site:'+s for s in a.sites if s in SITES[:5]]
    if 'ATS' in a.sites:
        tasks += [f'board:{kind}:{b["company"]}:{b["slug"]}' for kind,bs in p.boards_config().items() for b in bs]
    tasks += [s for s in ('ATS extended','Career sites','Remote feeds','Optional APIs') if s in a.sites]
    with db() as c: done={x[0] for x in c.execute("SELECT name FROM tasks WHERE run=? AND status IN ('ok','empty')",(a.run,))}
    args=['--run',a.run,'--days',str(a.days),'--results',str(a.results),'--min-salary',str(a.min_salary),'--categories',*a.categories]+(['--quick'] if a.quick else [])
    def launch(name):
        start=time.monotonic(); print('START',name,flush=True)
        try:
            result=subprocess.run([sys.executable,str(Path(__file__).resolve()),*args,'--worker',name],timeout=900 if name.startswith('site:') else 300,check=False)
            if result.returncode: raise RuntimeError(f'exit {result.returncode}')
        except Exception as e:
            with db() as c:c.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?)',(a.run,name,'failed',time.monotonic()-start,str(e)))
        print('DONE',name,flush=True)
    print('Run ID:',a.run,flush=True)
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        futures=[pool.submit(launch,n) for n in tasks if n not in done]
        last=0
        for f in cf.as_completed(futures):
            f.result()
            if time.monotonic()-last>60: report(a); last=time.monotonic()
    path=report(a,True)
    with db() as c:
        failed=c.execute("SELECT count(*) FROM tasks WHERE run=? AND status IN ('failed','partial','unavailable')",(a.run,)).fetchone()[0]
        if not failed:c.execute('UPDATE runs SET finished=? WHERE id=?',(datetime.now(timezone.utc).isoformat(),a.run))
    if failed: print(f'{failed} provider tasks incomplete; Resume Search retries them.',flush=True)
    if not a.no_open:tracking.open_report(path)
if __name__=='__main__':main()
