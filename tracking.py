"""Local-only application tracker; persistent SQLite decisions."""
import json, sqlite3, secrets, threading, html, re, os, webbrowser
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

@contextmanager
def connect(data):
    data.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(data/'jobs.sqlite3',timeout=30)
    c.execute('CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY,status TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS decision_details(id TEXT PRIMARY KEY,changed TEXT,title TEXT,company TEXT,url TEXT)')
    try:
        with c: yield c
    finally: c.close()

def save(data,k,status):
    if status not in ('','Applied','Rejected'):raise ValueError('Invalid status')
    with connect(data) as c:
        row=c.execute('SELECT payload FROM jobs WHERE id=? ORDER BY run DESC LIMIT 1',(k,)).fetchone()
        if not row:raise ValueError('Unknown job')
        r=json.loads(row[0]); old=c.execute('SELECT status FROM decisions WHERE id=?',(k,)).fetchone()
        if status:
            if old and old[0]==status:return
            c.execute('INSERT OR REPLACE INTO decisions VALUES(?,?)',(k,status))
            c.execute('INSERT OR REPLACE INTO decision_details VALUES(?,?,?,?,?)',(k,datetime.now(timezone.utc).isoformat(),r['title'],r['company'],r['url']))
        else:
            c.execute('DELETE FROM decisions WHERE id=?',(k,));c.execute('DELETE FROM decision_details WHERE id=?',(k,))

def states(data):
    with connect(data) as c:return {k:{'status':s,'date':d or ''} for k,s,d in c.execute('SELECT decisions.id,status,changed FROM decisions LEFT JOIN decision_details USING(id)')}

def start(data,reports):
    token=secrets.token_urlsafe(24)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,body,typ='text/html; charset=utf-8',code=200):
            if isinstance(body,str):body=body.encode()
            self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
        def route(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return None
            prefix='/'+token+'/'
            path=urlsplit(self.path).path
            return unquote(path[len(prefix):]) if path.startswith(prefix) else None
        def do_GET(self):
            route=self.route();e=lambda s:html.escape(str(s),quote=True)
            if route=='api/states':return self.send(json.dumps(states(data)),'application/json')
            if route=='history':
                with connect(data) as c: rows=c.execute('SELECT decisions.id,status,changed,title,company,url FROM decisions LEFT JOIN decision_details USING(id) ORDER BY changed DESC').fetchall()
                cards=[]
                for k,s,d,t,co,u in rows:
                    link=f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">Open posting</a>' if u and u.startswith(('https://','http://')) else ''
                    cards.append(f'<article data-id="{e(k)}" data-group="Recommended" data-category=""><h2>{e(t or k)}</h2><p>{e(co or "")} · {e(s)} · {e(d or "Date unavailable")}</p>{link}{controls(k)}</article>')
                return self.send('<meta charset="utf-8"><title>Application history</title><style>body{font:16px system-ui;max-width:1000px;margin:30px auto}article{padding:15px;border-bottom:1px solid #ccc}</style><h1>Application history</h1><p>Uncheck a status to undo it. Refresh to update the history list.</p>'+toolbar(history=True)+''.join(cards)+script(history=True))
            if route=='reports':
                links=''.join(f'<li><a href="report/{quote(x.parent.name)}/Results.html">{e(x.parent.name)}</a></li>' for x in sorted(reports.glob('*/Results.html'),key=lambda x:x.stat().st_mtime,reverse=True))
                return self.send('<meta charset="utf-8"><h1>Previous results</h1><a href="history">Application history</a><ul>'+links+'</ul>')
            if route and re.fullmatch(r'report/[A-Za-z0-9_-]+/Results\.html',route):
                path=reports/route.split('/')[1]/'Results.html'
                if path.is_file() and path.resolve().is_relative_to(reports.resolve()):return self.send(path.read_bytes())
            self.send('Not found',code=404)
        def do_POST(self):
            if self.route()!='api/status' or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}' or self.headers.get('Content-Type')!='application/json':return self.send('Forbidden',code=403)
            try:
                n=int(self.headers.get('Content-Length','0'));
                if not 0<n<8192: raise ValueError("Invalid request size")
                obj=json.loads(self.rfile.read(n));save(data,obj['id'],obj['status']);self.send(json.dumps(states(data)),'application/json')
            except Exception as exc:self.send("Invalid request",code=400)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,f'http://127.0.0.1:{server.server_port}/{token}/'

def open_report(path):
    base=os.environ.get('JOBSEARCH_TRACKER_URL')
    webbrowser.open(base+'report/'+quote(path.parent.name)+'/Results.html' if base else path.as_uri())

def controls(k):
    return '<div class="tracking"><label><input type="checkbox" data-status="Applied" disabled> Applied</label> <label><input type="checkbox" data-status="Rejected" disabled> Not interested</label> <span class="decision-date"></span></div>'

def toolbar(history=False):
    return '<p id="tracking-message">Connecting to local application tracker…</p><p id="tracking-count"></p>'+('' if history else '<label><input type="checkbox" id="hide-applied" checked> Hide applied</label> <label><input type="checkbox" id="hide-rejected" checked> Hide not interested</label> <a id="history-link">Application history</a>')

def script(history=False):
    return '<script>const historyMode='+str(history).lower()+''';let decisions={},ready=false;const cards=[...document.querySelectorAll('article[data-id]')];const base=location.protocol==='http:'?location.origin+'/'+location.pathname.split('/')[1]+'/':null;
function filter(){let q=(document.getElementById('q')?.value||'').toLowerCase(),g=document.getElementById('g')?.value||'',c=document.getElementById('c')?.value||'';let counts=[0,0,0];for(const a of cards){let d=decisions[a.dataset.id]||{},s=d.status||'';let eligible=(!g||a.dataset.group===g||(g==='Qualified'&&['Recommended','Review'].includes(a.dataset.group)))&&(!c||a.dataset.category===c)&&a.textContent.toLowerCase().includes(q);if(eligible)counts[s==='Applied'?1:s==='Rejected'?2:0]++;a.hidden=!eligible||(!historyMode&&((s==='Applied'&&document.getElementById('hide-applied').checked)||(s==='Rejected'&&document.getElementById('hide-rejected').checked)));for(const x of a.querySelectorAll('[data-status]')){x.checked=x.dataset.status===s;x.disabled=!ready;}a.querySelector('.decision-date').textContent=d.date?' · '+d.date.slice(0,10):'';}document.getElementById('tracking-count').textContent=`To review: ${counts[0]} · Applied: ${counts[1]} · Not interested: ${counts[2]}`;}
async function refresh(){if(!base){document.getElementById('tracking-message').textContent='Open this report through the Job Search Manager to enable tracking.';filter();return;}try{let r=await fetch(base+'api/states');if(!r.ok)throw Error();decisions=await r.json();ready=true;document.getElementById('tracking-message').textContent='Application tracking active — changes saved locally.';}catch(e){ready=false;document.getElementById('tracking-message').textContent='Tracker unavailable. Keep Job Search Manager open and reopen this report from the app.';}filter();}
for(const a of cards)for(const x of a.querySelectorAll('[data-status]'))x.addEventListener('change',async()=>{let status=x.checked?x.dataset.status:'';ready=false;filter();try{let r=await fetch(base+'api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:a.dataset.id,status})});if(!r.ok)throw Error();decisions=await r.json();ready=true;filter();}catch(e){await refresh();alert('Could not save status. Please try again.');}});for(const id of ['hide-applied','hide-rejected'])document.getElementById(id)?.addEventListener('change',filter);if(base&&document.getElementById('history-link'))document.getElementById('history-link').href=base+'history';filter();refresh();window.addEventListener('focus',refresh);</script>'''
