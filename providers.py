#!/usr/bin/env python3
"""Job Search Manager provider adapters and classification helpers."""
import argparse
import hashlib
import html
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

import pandas as pd
import requests



ROOT = Path(__file__).resolve().parent
BOARDS = ROOT / 'job_boards.json'
MAX_AGE_HOURS = 168
MIN_SALARY = 0
SITES = ('indeed', 'glassdoor', 'zip_recruiter', 'google')  # Unsupported providers fail gracefully
QUERIES = (
    'Linux Systems Engineer', 'Infrastructure Engineer', 'Platform Engineer',
    'DevOps Engineer', 'Site Reliability Engineer', 'Cloud Infrastructure Engineer',
    'Linux Administrator', 'Cloud Operations Engineer', 'AI Infrastructure Engineer',
    'MLOps Engineer',
    'Systems Administrator', 'IT Infrastructure Engineer', 'Build Release Engineer',
    'QA Engineer', 'QA Analyst', 'Software Tester', 'Software QA Engineer',
    'QA Lead', 'QA Manager', 'Test Engineer', 'Release QA Engineer',
    'Technical Support Engineer', 'Senior Technical Support Engineer',
    'Tier 3 Support', 'Enterprise Support Engineer', 'Product Support Engineer',
    'Application Support Engineer', 'Production Support Engineer', 'SaaS Support Engineer',
    'Application Support Analyst', 'Technical Operations Engineer',
    'IT Manager', 'Technical Support Manager', 'Infrastructure Manager',
    'Development Operations Manager', 'Support Escalation Engineer',
)

PROFILE = 'Infrastructure, software operations, automation and reliability engineering.'
SKILLS = {
    'Linux': (r'\blinux\b|\bubuntu\b|\brhel\b|\brocky\b', 5),
    'Ansible': (r'\bansible\b', 4),
    'Azure/AKS': (r'\bazure\b|\baks\b', 4),
    'Kubernetes': (r'\bkubernetes\b|\bk8s\b', 4),
    'Terraform': (r'\bterraform\b', 3),
    'Monitoring': (r'\bmonitoring\b|\bobservability\b|\bzabbix\b|\bdatadog\b', 3),
    'Production/Incidents': (r'\bproduction\b|\bincident\b|\btroubleshoot\w*\b', 3),
    'Docker': (r'\bdocker\b|\bcontainer\w*\b', 2),
    'Helm/GitOps': (r'\bhelm\b|\bargocd\b|\bgitops\b', 3),
    'CI/CD': (r'\bci/cd\b|\bpipeline\w*\b|\bgithub actions\b', 2),
    'Databases': (r'\bmysql\b|\bpostgres\w*\b|\bredis\b', 2),
    'Networking': (r'\bdns\b|\bnetworking\b|\bhaproxy\b|\btcp/ip\b', 2),
    'Scripting': (r'\bbash\b|\bshell script\w*\b|\bpython\b', 2),
}
GOOD_TITLE = re.compile(r'\b(linux|unix|sysadmin|systems? admin(?:istrator)?|systems? engineer|infrastructure|platform|devops|site reliability|sre|production engineer|cloud operations|cloud engineer|operations engineer|reliability engineer|systems? operations|automation engineer|mlops|machine learning platform|ai infrastructure|qa|quality assurance|software test\w*|test engineer|technical support|enterprise support|product support|application support|production support|saas support|support escalation|tier [23] support|technical operations|it manager|build release|release engineer)\b', re.I)
BAD_TITLE = re.compile(r'\b(intern|internship|junior|entry.level|graduate|director|vice president|chief|help.?desk|desktop support|field technician|data engineer|software developer|frontend|front.end|full.stack|sales)\b', re.I)
NOT_REMOTE = re.compile(r'\b(hybrid|on.site|onsite|in.office|office.based|not (?:a )?remote (?:role|position)|remote not available)\b', re.I)
REMOTE = re.compile(r'\b(remote|work.from.home|telecommut\w*|distributed team|anywhere in (?:the )?(?:us|u\.s\.|united states))\b', re.I)
US_ONLY_EXCLUSION = re.compile(r'\b(remote\s+(?:only|within|in|from)|must (?:reside|live|be located) in)\s+(?:california|new york|texas|washington|colorado|florida|oregon|massachusetts|virginia|maryland)\b', re.I)
DEGREE = re.compile(r"(?:bachelor(?:'s)?|b\.s\.|b\.a\.|four.year degree).{0,65}(?:required|mandatory|must have)|(?:required|must have).{0,45}(?:bachelor(?:'s)?|four.year degree)", re.I)
DEGREE_EQUIV = re.compile(r'equivalent (?:experience|work experience)|(?:degree|education) or equivalent|experience in lieu of', re.I)
CLEARANCE = re.compile(r'(?:active|current|existing)\s+(?:secret|top secret|ts/sci|security clearance)|(?:secret|top secret|ts/sci) clearance required', re.I)
AWS_REQUIRED = re.compile(r'(?:must have|required|expertise in|deep experience (?:in|with)|strong experience (?:in|with)).{0,65}\b(?:aws|amazon web services|gcp|google cloud)\b|\b(?:aws|amazon web services|gcp|google cloud)\b.{0,65}(?:required|mandatory|must have)', re.I)
# Strong location signals must come from the job's location or structured ATS fields,
# not a passing reference to remote work in a benefits paragraph.
NON_US = re.compile(r'\b(canada|united kingdom|uk only|europe|emea|apac|india|germany|france|australia|poland|ireland)\b', re.I)
US_REMOTE = re.compile(r'\b(us|usa|u\.s\.|united states|north america|anywhere|worldwide|global)\b', re.I)
HEADERS = {'User-Agent': 'JobSearchManager/1.0 (public listings)', 'Accept': 'application/json'}



QA_SKILLS = {
    'QA/testing': (r'\b(?:qa|quality assurance|testing|test cases?)\b', 5),
    'Regression/release': (r'\b(?:regression|release|validation|acceptance testing)\b', 4),
    'Defects/Jira': (r'\b(?:defects?|bugs?|jira|bug tracking)\b', 3),
    'SQL/API': (r'\b(?:sql|mysql|api|rest)\b', 3),
    'Agile': (r'\b(?:agile|scrum|sdlc)\b', 2),
}
SUPPORT_SKILLS = {
    'Troubleshooting': (r'\b(?:troubleshoot\w*|root cause|diagnos\w*)\b', 5),
    'Customer/escalations': (r'\b(?:customer support|technical support|escalation\w*|enterprise customers)\b', 4),
    'Tickets': (r'\b(?:ticket\w*|jira|servicenow|sla)\b', 3),
    'Applications': (r'\b(?:saas|application\w*|software|api)\b', 3),
    'Documentation': (r'\b(?:documentation|knowledge base|training)\b', 2),
}
def role_family(r):
    t = r['title'].lower()
    if re.search(r'\b(?:manager|management)\b', t): return 'Management'
    if re.search(r'\b(?:qa|quality assurance|test\w*)\b', t): return 'QA'
    if re.search(r'\b(?:application|production|saas) support\b', t): return 'Application Support'
    if 'support' in t: return 'Technical Support'
    return 'Infrastructure'



def clean(value):
    if value is None:
        return ''
    try:
        if pd.isna(value):
            return ''
    except (ValueError, TypeError):
        pass
    return str(value).strip()


def plain(value):
    value = html.unescape(clean(value))
    value = re.sub(r'<[^>]*>', ' ', value)
    return re.sub(r'\s+', ' ', html.unescape(value)).strip()


def normalize(record):
    return {key: clean(record.get(key)) for key in (
        'title', 'company', 'location', 'description', 'site', 'url', 'date_posted', 'date_quality',
        'remote_flag', 'salary', 'salary_min', 'salary_max', 'salary_interval')}


def make_record(**kwargs):
    return normalize(kwargs)


def boards_config():
    if not BOARDS.exists():
        BOARDS.write_text(json.dumps({'greenhouse': [], 'lever': [], 'ashby': []}, indent=2) + '\n')
    data = json.loads(BOARDS.read_text())
    return {key: data.get(key, []) for key in ('greenhouse', 'lever', 'ashby')}


def fetch_json(session, url):
    r = session.get(url, timeout=20, headers=HEADERS)
    r.raise_for_status()
    return r.json()


def company_boards(session):
    result = []
    config = boards_config()
    for kind, boards in config.items():
        for board in boards:
            name, slug = board.get('company', ''), board.get('slug', '')
            if not name or not re.fullmatch(r'[A-Za-z0-9_-]+', slug):
                print(f'  SKIP malformed {kind} entry: {board}')
                continue
            try:
                if kind == 'greenhouse':
                    data = fetch_json(session, f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true')
                    jobs = data.get('jobs', [])
                    for j in jobs:
                        if j.get('internal_job_id', 'not_prospect') is None:
                            continue
                        result.append(make_record(
                            title=j.get('title'), company=name, site='Greenhouse',
                            location=(j.get('location') or {}).get('name'),
                            description=plain(j.get('content')),
                            url=j.get('absolute_url'), date_posted=j.get('first_published') or '', date_quality='published'))
                elif kind == 'lever':
                    jobs = fetch_json(session, f'https://api.lever.co/v0/postings/{slug}?mode=json')
                    if not isinstance(jobs, list):
                        raise ValueError('Unexpected Lever response')
                    for j in jobs:
                        cats = j.get('categories') or {}
                        desc = ' '.join([plain(j.get('descriptionPlain') or j.get('description')),
                                         plain(j.get('additionalPlain') or j.get('additional')),
                                         ' '.join(plain(x.get('text')) for x in j.get('lists', []))])
                        result.append(make_record(
                            title=j.get('text'), company=name, site='Lever',
                            location=cats.get('location') or ', '.join(cats.get('allLocations') or []),
                            description=desc, url=j.get('hostedUrl') or j.get('applyUrl'),
                            remote_flag='true' if str(j.get('workplaceType', '')).lower() == 'remote' else '',
                            date_posted=datetime.fromtimestamp(j['createdAt']/1000, timezone.utc).isoformat() if j.get('createdAt') else ''))
                else:
                    data = fetch_json(session, f'https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true')
                    jobs = data.get('jobs', [])
                    for j in jobs:
                        compensation = j.get('compensation') or {}
                        result.append(make_record(
                            title=j.get('title'), company=name, site='Ashby',
                            location=j.get('location'),
                            description=plain(j.get('descriptionPlain') or j.get('descriptionHtml')),
                            url=j.get('jobUrl') or j.get('applyUrl'),
                            remote_flag='true' if j.get('isRemote') is True else '',
                            date_posted=j.get('publishedAt') or j.get('createdAt') or '', date_quality='published' if j.get('publishedAt') else 'created',
                            salary=compensation.get('compensationTierSummary') or compensation.get('scrapeableCompensationSalarySummary') or ''))
                print(f'  {kind}: {name} — {len(jobs)} jobs'); health(kind,name,len(jobs),'ok' if jobs else 'empty')
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                print(f'  {kind}: {name} FAILED ({exc})'); health(kind,name,0,'failed',str(exc))
            time.sleep(0.35)
    return result




def remote_feeds(session):
    """Free public feeds; their dates must pass the same strict window check."""
    result = []
    for name, url in [('RemoteOK', 'https://remoteok.com/api'),
                      ('Remotive', 'https://remotive.com/api/remote-jobs')]:
        try:
            data = fetch_json(session, url)
            jobs = data if isinstance(data, list) else data.get('jobs', [])
            count = 0
            for j in jobs:
                if not isinstance(j, dict) or not (j.get('position') or j.get('title')):
                    continue
                loc = j.get('location') or j.get('candidate_required_location') or ''
                tags = j.get('tags') or []
                if not isinstance(tags, list):
                    tags = []
                result.append(make_record(
                    title=j.get('position') or j.get('title'),
                    company=j.get('company'), location=loc or 'Remote (eligibility unverified)',
                    description=plain(j.get('description')) + ' ' + ' '.join(map(str, tags)),
                    site=name, url=j.get('url'),
                    date_posted=j.get('date') or j.get('publication_date'),
                    date_quality='provider', remote_flag='true',
                    salary=j.get('salary') or ''))
                count += 1
            print(f'  {name}: {count} listings')
        except (requests.RequestException, ValueError, TypeError) as exc:
            print(f'  {name}: FAILED ({exc})')
    return result



def extra_sources(session):
    import os
    result = []
    try:
        data = fetch_json(session, 'https://www.arbeitnow.com/api/job-board-api')
        for j in data.get('data', []):
            if j.get('remote'):
                result.append(make_record(title=j.get('title'), company=j.get('company_name'), location=j.get('location'), description=plain(j.get('description')), site='Arbeitnow', url=j.get('url'), date_posted=j.get('created_at'), remote_flag='true'))
    except Exception as exc:
        print(f'  Arbeitnow FAILED: {exc}')
    app, key = os.getenv('ADZUNA_APP_ID'), os.getenv('ADZUNA_APP_KEY')
    if app and key:
        for q in QUERIES:
            try:
                for page in range(1, 3):
                    response = session.get(f'https://api.adzuna.com/v1/api/jobs/us/search/{page}', params={'app_id':app,'app_key':key,'what':q+' remote','results_per_page':50,'max_days_old':max(1,MAX_AGE_HOURS//24)}, timeout=20)
                    response.raise_for_status()
                    jobs = response.json().get('results', [])
                    for j in jobs:
                        result.append(make_record(title=j.get('title'), company=(j.get('company') or {}).get('display_name'), location=(j.get('location') or {}).get('display_name'), description=plain(j.get('description')), site='Adzuna', url=j.get('redirect_url'), date_posted=j.get('created'), salary_min=j.get('salary_min'), salary_max=j.get('salary_max'), salary_interval='year'))
                    if not jobs: break
                time.sleep(1)
            except Exception as exc:
                print(f'  Adzuna {q} FAILED: {exc}')
                if getattr(getattr(exc,'response',None),'status_code',None) in (401,403,429): break
    else:
        print('  Adzuna skipped: set ADZUNA_APP_ID and ADZUNA_APP_KEY')
    return result


def canonical_job_key(r):
    """Cross-provider duplicate key (not used for distinct requisitions in same feed)."""
    title = re.sub(r'[^a-z0-9]+', '', r['title'].lower())
    company = re.sub(r'[^a-z0-9]+', '', r['company'].lower())
    return hashlib.sha256((company + '|' + title).encode()).hexdigest()[:20]


def review_flags(r):
    desc = r['description']
    flags = []
    if DEGREE.search(desc) and not DEGREE_EQUIV.search(desc):
        flags.append('Degree requirement: verify experience equivalency')
    if len(desc) < 180:
        flags.append('Missing or short description')
    if re.search(r'\b(?:contract|part.time|temporary)\b', desc[:1000], re.I):
        flags.append('Verify full-time W-2 employment')
    if not r['salary'] and not r['salary_min'] and not r['salary_max']:
        flags.append('Salary not disclosed')
    if re.search(r'\b(?:must (?:reside|live|be located) in|only (?:in|from))\s+(?!the united states|us\b)', desc[:1800], re.I):
        flags.append('Check state eligibility')
    return '; '.join(flags)


def annual_salary_upper(r):
    # Conservative: do not guess from arbitrary prose salary ranges.
    try:
        value = float(r['salary_max'] or r['salary_min'])
    except (TypeError, ValueError):
        return None
    interval = r['salary_interval'].lower()
    if 'hour' in interval:
        return value * 2080
    if 'month' in interval:
        return value * 12
    if 'week' in interval:
        return value * 52
    return value if not interval or 'year' in interval or 'annual' in interval else None


def remote_status(r):
    """confirmed, review, or excluded; unknown LinkedIn metadata is not onsite proof."""
    loc = r['location'].lower()
    desc = r['description']
    flag = r['remote_flag'].lower()
    if NOT_REMOTE.search(loc) or US_ONLY_EXCLUSION.search(loc + ' ' + desc[:1200]):
        return 'excluded'
    if flag in ('false', '0', 'no'):
        return 'excluded' if NOT_REMOTE.search(desc[:700]) else 'review'
    if NON_US.search(loc) and not US_REMOTE.search(loc):
        return 'excluded'
    if REMOTE.search(loc) or flag in ('true', '1', 'yes'):
        return 'confirmed'
    if re.search(r'\b(?:this (?:role|position|job) is|work arrangement:|location:)\s*(?:fully |100% )?remote\b', desc[:700], re.I):
        return 'confirmed'
    if REMOTE.search(desc[:1200]):
        return 'review'
    return 'review'




def posting_datetime(value):
    """Return UTC datetime when source supplies a usable publication timestamp."""
    value = clean(value)
    if not value:
        return None
    try:
        if re.fullmatch(r'\d{13}', value):
            return datetime.fromtimestamp(int(value) / 1000, timezone.utc)
        if re.fullmatch(r'\d{10}', value):
            return datetime.fromtimestamp(int(value), timezone.utc)
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            # A date-only value cannot establish that a post is under window old.
            if len(value) <= 10:
                return None
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def date_status(r, now=None):
    """verified: precise timestamp within window; review: date-only today/yesterday or missing."""
    now = now or datetime.now(timezone.utc)
    raw = r['date_posted']
    published = posting_datetime(raw)
    if published is not None:
        if now - timedelta(hours=MAX_AGE_HOURS) <= published <= now + timedelta(minutes=5):
            return 'verified'
        return 'old'
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
        try:
            day = datetime.strptime(raw, '%Y-%m-%d').date()
            # Source gives calendar day only; exact window cannot be established.
            if (now - timedelta(hours=MAX_AGE_HOURS)).date() <= day <= now.date():
                return 'review'
            return 'old'
        except ValueError:
            pass
    return 'unknown'




def reject(r):
    title, desc = r['title'], r['description']
    if not GOOD_TITLE.search(title) or BAD_TITLE.search(title):
        return 'title'
    if re.search(r'\b(?:1099 only|c2c only|corp.to.corp only|independent contractor only)\b', desc, re.I):
        return 'non-W2 only'
    cap = annual_salary_upper(r)
    if cap is not None and cap < MIN_SALARY:
        return 'salary below target'
    return ''


def identity(r):
    # Include stable URL path so distinct requisitions with the same title stay separate.
    parsed = urlparse(r['url'])
    url_key = parsed.netloc.lower() + parsed.path.rstrip('/').lower()
    ids = [(k,v) for k,v in parse_qsl(parsed.query) if k.lower() in ('jk','jobid','job_id','gh_jid','id','currentjobid','vjk')]
    if ids: url_key += '?' + urlencode(sorted(ids))
    raw = '|'.join([r['company'].lower(), r['title'].lower(), url_key or r['location'].lower()])
    return hashlib.sha256(raw.encode()).hexdigest()[:20]







# Provider extensions
import os
import logging
from urllib.parse import urljoin
from defusedxml import ElementTree as ET
QUERIES += tuple('Manual QA Tester|Quality Assurance Analyst|Software Quality Engineer|QA Test Lead|Software Test Manager|Release Manager|Release Engineer|Technical Support Specialist|Level 2 Technical Support|Level 3 Technical Support|Customer Support Engineer|Technical Services Engineer|Software Support Engineer|Technical Application Specialist|Implementation Engineer|Implementation Specialist|Technical Account Manager|Customer Reliability Engineer|IT Operations Manager|Production Operations Manager|Service Delivery Manager|Incident Manager|Problem Manager|Support Engineer|Support Engineering Manager|Network Administrator'.split('|'))
GOOD_TITLE = re.compile(GOOD_TITLE.pattern + r'|\b(?:support engineer|support engineering|software support|customer reliability|technical services|technical application|implementation (?:engineer|specialist)|technical account manager|release manager|quality engineer|qa tester|it operations|production operations|service delivery|incident manager|problem manager|network administrator|level [23] support)\b', re.I)
PROFILES = {'QA':'Software quality assurance regression testing test coordination defect tracking Jira QA team management release validation agile scrum SQL automated testing environments', 'Technical Support':'Enterprise software technical support escalation troubleshooting Linux networking incident response customer support ticketing documentation root cause analysis', 'Application Support':'Production application support SQL MySQL Linux SaaS incident troubleshooting monitoring release support customer escalation', 'Management':'IT management development operations support manager QA team coordination release management incident response infrastructure operations security PCI agile scrum', 'Infrastructure':'Linux Unix Windows Server Active Directory DNS DHCP VMware KVM networking infrastructure systems administration monitoring scripting Ansible', 'DevOps / SRE':PROFILE}
_old_family=role_family
def role_family(r):
    f=_old_family(r)
    if f=='Infrastructure' and re.search(r'devops|site reliability|\bsre\b|platform|release engineer|mlops',r['title'],re.I): return 'DevOps / SRE'
    return f
_old_normalize=normalize
def normalize(record):
    return {**_old_normalize(record), **{k:clean(record.get(k)) for k in ('employment','direct_url','source_url','sources')}}
HEALTH=[]
def health(source, query, count, status, detail=''):
    HEALTH.append(dict(Source=source,Query=query,Count=count,Status=status,Detail=detail))
    print(f'  {source} / {query}: {count} [{status}]',flush=True)
class Capture(logging.Handler):
    def __init__(self): super().__init__(); self.messages=[]
    def emit(self,record):
        if record.levelno>=logging.WARNING: self.messages.append(record.getMessage())

def additional_boards(session):
    rows=[]; config=json.loads(BOARDS.read_text()) if BOARDS.exists() else {}
    for kind in ('smartrecruiters','workday','workable'):
        for b in config.get(kind,[]):
            name=b.get('company',''); slug=b.get('slug',''); start=len(rows)
            try:
                if kind=='smartrecruiters':
                    for offset in range(0,1000,100):
                        jobs=fetch_json(session,f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={offset}').get('content',[])
                        for j in jobs:
                            loc=j.get('location') or {}; rows.append(make_record(title=j.get('name'),company=name,location=' '.join(str(loc.get(k) or '') for k in ('city','region','country')),remote_flag=loc.get('remote'),url=j.get('ref'),date_posted=j.get('releasedDate'),site=kind,employment=(j.get('typeOfEmployment') or {}).get('label')))
                        if len(jobs)<100: break
                elif kind=='workday':
                    endpoint=b['endpoint']; base=b['career_url'].rstrip('/')
                    for offset in range(0,1000,20):
                        response=session.post(endpoint,json={'appliedFacets':{},'limit':20,'offset':offset,'searchText':''},timeout=25); response.raise_for_status(); jobs=response.json().get('jobPostings',[])
                        for j in jobs: rows.append(make_record(title=j.get('title'),company=name,location=j.get('locationsText'),url=base+j.get('externalPath',''),site=kind))
                        if len(jobs)<20: break
                else:
                    jobs=fetch_json(session,f'https://www.workable.com/api/accounts/{slug}?details=true').get('jobs',[])
                    for j in jobs: rows.append(make_record(title=j.get('title'),company=name,location=j.get('location'),url=j.get('url'),description=plain(j.get('description')),site=kind))
                health(kind,name,len(rows)-start,'ok')
            except Exception as e: health(kind,name,len(rows)-start,'failed',type(e).__name__)
    return rows

def more_feeds(session):
    rows=[]
    for category in ('remote-devops-sysadmin-jobs','remote-customer-support-jobs','remote-programming-jobs','remote-management-and-finance-jobs'):
        try:
            r=session.get('https://weworkremotely.com/categories/'+category+'.rss',timeout=20); r.raise_for_status(); items=ET.fromstring(r.content).findall('.//item')
            from email.utils import parsedate_to_datetime
            for j in items:
                title=j.findtext('title',''); company,sep,title2=title.partition(': '); date=j.findtext('pubDate',''); rows.append(make_record(title=title2 if sep else title,company=company if sep else '',description=plain(j.findtext('description')),url=j.findtext('link'),date_posted=parsedate_to_datetime(date).isoformat() if date else '',site='WWR',remote_flag='true',location=j.findtext('region','')))
            health('WWR',category,len(items),'ok')
        except Exception as e: health('WWR',category,0,'failed',type(e).__name__)
    try:
        for offset in range(0,200,20):
            jobs=fetch_json(session,f'https://himalayas.app/jobs/api?limit=20&offset={offset}').get('jobs',[])
            for j in jobs: rows.append(make_record(title=j.get('title'),company=j.get('companyName'),description=plain(j.get('description')),location=', '.join(j.get('locationRestrictions') or []),remote_flag='true',url=j.get('applicationLink'),date_posted=j.get('pubDate'),employment=j.get('employmentType'),site='Himalayas'))
            health('Himalayas',str(offset),len(jobs),'ok')
            if len(jobs)<20: break
    except Exception as e: health('Himalayas','feed',0,'failed',type(e).__name__)
    return rows

def optional_search(session):
    rows=[]
    for provider,key in [('SerpAPI',os.getenv('SERPAPI_KEY')),('JSearch',os.getenv('RAPIDAPI_KEY'))]:
        if not key: health(provider,'configuration',0,'skipped','No API key'); continue
        for q in QUERIES:
            try:
                if provider=='SerpAPI':
                    res=session.get('https://serpapi.com/search.json',params={'engine':'google_jobs','q':q+' remote United States','api_key':key},timeout=25); res.raise_for_status(); jobs=res.json().get('jobs_results',[])
                    for j in jobs:
                        links=j.get('apply_options') or []; rows.append(make_record(title=j.get('title'),company=j.get('company_name'),location=j.get('location'),description=j.get('description'),url=links[0].get('link') if links else '',site=provider))
                else:
                    res=session.get('https://jsearch.p.rapidapi.com/search',headers={'X-RapidAPI-Key':key,'X-RapidAPI-Host':'jsearch.p.rapidapi.com'},params={'query':q+' remote USA','country':'us','work_from_home':'true','date_posted':'week'},timeout=25); res.raise_for_status(); jobs=res.json().get('data',[])
                    for j in jobs: rows.append(make_record(title=j.get('job_title'),company=j.get('employer_name'),location=j.get('job_location'),description=j.get('job_description'),url=j.get('job_apply_link'),date_posted=j.get('job_posted_at_datetime_utc'),remote_flag=j.get('job_is_remote'),employment=j.get('job_employment_type'),site=provider))
                health(provider,q,len(jobs),'ok'); time.sleep(1)
            except Exception as e: health(provider,q,0,'failed',type(e).__name__); break
    return rows

def enrich(session,r):
    from bs4 import BeautifulSoup
    url=r['direct_url'] or r['url']; host=urlparse(url).hostname or ''
    if not url.startswith('https://') or any(x in host for x in ('linkedin.com','indeed.com','glassdoor.com','ziprecruiter.com')): return False
    try:
        response=session.get(url,timeout=12); response.raise_for_status()
        if 'json' in response.headers.get('Content-Type',''):
            j=response.json(); desc=j.get('jobAd',{}); text=plain(' '.join(str(v.get('text','')) for v in desc.get('sections',{}).values() if isinstance(v,dict)))
            if len(text)>len(r['description']): r['description']=text; return True
        soup=BeautifulSoup(response.text,'html.parser')
        def walk(x):
            if isinstance(x,list):
                for y in x: yield from walk(y)
            elif isinstance(x,dict):
                if 'JobPosting' in x.get('@type',[]): yield x
                for y in x.values(): yield from walk(y)
        for tag in soup.select('script[type="application/ld+json"]'):
            try: jobs=list(walk(json.loads(tag.get_text())))
            except (ValueError,TypeError): continue
            for j in jobs:
                if re.sub(r'\W','',str(j.get('title','')).lower())!=re.sub(r'\W','',r['title'].lower()): continue
                desc=plain(j.get('description')); r['description']=max(r['description'],desc,key=len); r['date_posted']=r['date_posted'] or clean(j.get('datePosted')); r['employment']=r['employment'] or clean(j.get('employmentType'))
                if j.get('jobLocationType')=='TELECOMMUTE': r['remote_flag']='true'
                return len(r['description'])>=300
    except Exception: pass
    return False

_old_date=date_status
def date_status(r,now=None):
    now=now or datetime.now(timezone.utc); raw=r['date_posted']
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw):
        try:
            day=datetime.strptime(raw,'%Y-%m-%d').date(); cutoff=(now-timedelta(hours=MAX_AGE_HOURS)).date()
            return 'verified' if cutoff<day<=now.date() else 'review' if day==cutoff else 'old'
        except ValueError: return 'unknown'
    return _old_date(r,now)

def employment_status(r):
    t=r['employment'].lower(); d=r['description']
    if re.search(r'contract|part.?time|temporary|internship|1099|c2c',t) or re.search(r'\b(?:1099 only|c2c only|contract.to.hire|employment type:\s*(?:contract|part.time)|this is a (?:contract|part.time) (?:role|position))\b',d,re.I): return 'excluded'
    if re.search(r'full.?time|permanent',t) or re.search(r'\b(?:full.time (?:employee|position|role)|employment type:\s*full.time)\b',d,re.I): return 'full-time; W-2 unconfirmed' if not re.search(r'\bW-?2\b',d,re.I) else 'full-time W-2 indicated'
    return 'unknown'

def merge_records(records):
    groups={}
    for r in records:
        if not r['url'] or not r['title']: continue
        key=identity(r); old=groups.get(key)
        if old is None: groups[key]=r.copy(); groups[key]['sources']=r['site']; continue
        old['sources']=', '.join(sorted(set(old['sources'].split(', ')+[r['site']])))
        for k,v in r.items():
            if k=='description' and len(v)>len(old[k]): old[k]=v
            elif k!='sources' and not old.get(k): old[k]=v
    return groups



# Eligibility and recruitment adapters
QUICK=False
STATE_NAMES='alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana nebraska nevada new hampshire new jersey new mexico new york north carolina north dakota ohio oklahoma oregon pennsylvania rhode island south carolina south dakota tennessee texas utah vermont virginia washington west virginia wisconsin wyoming'.split(' ')
# Explicit multiword state names; do not interpret arbitrary two-letter words as states.
STATE_PATTERN=r'\b(?:'+ '|'.join(['south carolina','north carolina','new york','new jersey','new mexico','new hampshire','north dakota','south dakota','rhode island','west virginia']+[x for x in STATE_NAMES if x not in ('new','north','south','west','carolina','york','jersey','mexico','hampshire','dakota','rhode','island')])+r')\b'
_old_remote=remote_status
def remote_status(r):
    loc=r['location']; desc=r['description']; title=r['title']; text=loc+' '+title+' '+desc
    state = os.environ.get('JOBSEARCH_STATE','').strip().lower()
    if state and re.search(r'\b(?:not eligible|not available|cannot hire|excluding|except)\b[^.;\n]{0,100}\b'+re.escape(state)+r'\b',text,re.I): return 'excluded'
    for m in re.finditer(r'\b(?:must (?:currently )?(?:reside|live|be located|be based)|required to (?:reside|live|be based)|only (?:hire|consider) candidates|eligible states|approved states|residency requirement)\b[^.;\n]{0,180}',text,re.I):
        clause=m.group(); states=re.findall(STATE_PATTERN,clause,re.I)
        if states and state and state not in [x.lower() for x in states]: return 'excluded'
        if states and not state: return 'review'
        if re.search(r'greater chicago|bay area|pacific time|\b(?:PST|PDT)\b',clause,re.I): return 'review'
    if re.search(r'\b(?:hybrid|on.site|onsite)\b',loc,re.I): return 'excluded'
    if re.search(r'\b(?:remote|telecommute)\b',loc+' '+title,re.I):
        if re.search(r'greater chicago|\bPST\b|\bPDT\b|\b(?:CA|NY|IL|OR|WA|TX)\b',loc+' '+title): return 'review'
        if re.search(STATE_PATTERN,loc,re.I) and not (state and state in loc.lower()): return 'review'
    result=_old_remote(r)
    if result=='confirmed' and not re.search(r'\b(?:united states|usa|u\.s\.|us|worldwide|anywhere)\b',loc,re.I): return 'review'
    return result

def employment_status(r):
    t=r['employment']; d=r['description']
    if re.search(r'contract|part.?time|temporary|internship|1099|c2c|freelance',t,re.I) or re.search(r'\b(?:1099 only|c2c only|contract.to.hire|(?:\d+|six|twelve|three)\s*[- ]?months?\s+(?:contract|assignment)|(?:employment|job|position) type\s*:\s*(?:contract|temporary|part.time)|(?:this is|we offer) a (?:fixed.term|contract|temporary|part.time) (?:role|position|job)|full.time\s+w.?2\s+contract)\b',d,re.I): return 'excluded'
    if re.search(r'permanent',t+' '+d,re.I) and re.search(r'full.?time',t+' '+d,re.I): return 'confirmed permanent'
    if re.search(r'full.?time',t,re.I) or re.search(r'\bfull.time\s+(?:employee|position|role|employment|job)\b|(?:employment|job) type\s*:\s*full.time',d,re.I): return 'likely permanent'
    return 'unknown'

BASE_ENRICH=enrich
CACHE=ROOT/'descriptions.json'
def read_dict(path):
    try:
        data=json.loads(path.read_text()); return data if isinstance(data,dict) else {}
    except (OSError,ValueError): return {}
def atomic(path,data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data)); tmp.replace(path)
DESC_CACHE=None

def enrich(session,r):
    global DESC_CACHE
    if DESC_CACHE is None: DESC_CACHE=read_dict(CACHE)
    url=r['direct_url'] or r['url']; cached=DESC_CACHE.get(url,{})
    if cached.get('expires',0)>time.time() and cached.get('title')==r['title']:
        for k,v in cached.get('fields',{}).items():
            if v and (not r.get(k) or k=='description' and len(v)>len(r[k])): r[k]=v
        return len(r['description'])>=300
    ok=BASE_ENRICH(session,r)
    if not ok and url.startswith('https://') and not re.search(r'linkedin\.com|indeed\.com|glassdoor\.com|ziprecruiter\.com',urlparse(url).netloc):
        try:
            job=extract_page(session,url,r['company']);
            if job and norm_title(job['title'])==norm_title(r['title']):
                for k in ('description','location','employment','date_posted','remote_flag'):
                    if job[k] and (not r[k] or k=='description' and len(job[k])>len(r[k])): r[k]=job[k]
                ok=len(r['description'])>=300
        except Exception: pass
    if ok:
        DESC_CACHE[url]={'expires':time.time()+86400,'title':r['title'],'fields':{k:r[k] for k in ('description','location','employment','date_posted','remote_flag')}}; atomic(CACHE,DESC_CACHE)
    return ok

def norm_title(t): return re.sub(r'\bsr\b','senior',re.sub(r'[^a-z0-9]+',' ',t.lower())).strip()
def extract_page(session,url,company):
    from bs4 import BeautifulSoup
    res=session.get(url,timeout=10); res.raise_for_status(); soup=BeautifulSoup(res.text,'html.parser')
    def walk(x):
        if isinstance(x,dict):
            if 'JobPosting' in x.get('@type',[]): yield x
            for v in x.values(): yield from walk(v)
        elif isinstance(x,list):
            for v in x: yield from walk(v)
    for tag in soup.select('script[type="application/ld+json"]'):
        try: jobs=list(walk(json.loads(tag.string or tag.get_text())))
        except (ValueError,TypeError): continue
        for j in jobs:
            org=j.get('hiringOrganization') or {}; return make_record(title=j.get('title'),company=org.get('name',company) if isinstance(org,dict) else company,location=str(j.get('jobLocation') or '')+' '+str(j.get('applicantLocationRequirements') or ''),remote_flag='true' if j.get('jobLocationType')=='TELECOMMUTE' else '',description=plain(j.get('description')),url=url,site='Career HTML',employment=j.get('employmentType'),date_posted=j.get('datePosted'))
    h=soup.find('h1'); node=soup.select_one('.job-description,#job-description,.job__description,[itemprop="description"],.prose,#content')
    if h and node: return make_record(title=h.get_text(' ',strip=True),company=company,description=node.get_text(' ',strip=True),url=url,site='Career HTML')
    return None

SEEDS={}
BOARD_CACHE=ROOT/'employer_platforms.json'
def new_boards(session):
    from bs4 import BeautifulSoup
    rows=[]; cache=read_dict(BOARD_CACHE); config=read_dict(BOARDS)
    # Known tested public boards, supplemented by user configuration.
    for name,endpoint in [('NVIDIA','https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs'),('Adobe','https://adobe.wd5.myworkdayjobs.com/wday/cxs/adobe/external_experienced/jobs')]:
        start=len(rows); failures=0
        try:
            for offset in range(0,20 if QUICK else 1000,20):
                res=session.post(endpoint,json={'appliedFacets':{},'limit':20,'offset':offset,'searchText':''},timeout=12); res.raise_for_status(); jobs=res.json().get('jobPostings',[])
                for j in jobs:
                    title=clean(j.get('title')); path=j.get('externalPath',''); public=endpoint.split('/wday/cxs/')[0]+'/en-US/'+endpoint.split('/')[-2]+path; d={}
                    if GOOD_TITLE.search(title) and not BAD_TITLE.search(title) and path and failures<3:
                        try: d=fetch_json(session,endpoint.removesuffix('/jobs')+path).get('jobPostingInfo',{})
                        except Exception as e: failures+=1; health('Workday detail',name,0,'failed',type(e).__name__)
                    rows.append(make_record(title=title,company=name,site='Workday',location=j.get('locationsText'),description=plain(d.get('jobDescription')),url=d.get('externalUrl') or public,employment=d.get('timeType')))
                if len(jobs)<20: break
            health('Workday',name,len(rows)-start,'partial' if failures else 'ok')
        except Exception as e: health('Workday',name,len(rows)-start,'partial' if len(rows)>start else 'failed',type(e).__name__)
    for name,slug in [('Bosch','BoschGroup')]:
        start=len(rows)
        try:
            base=f'https://api.smartrecruiters.com/v1/companies/{slug}/postings'
            for offset in range(0,100 if QUICK else 1000,100):
                jobs=fetch_json(session,base+f'?limit=100&offset={offset}').get('content',[])
                for j in jobs:
                    loc=j.get('location') or {}; title=clean(j.get('name')); url=j.get('ref'); desc=''
                    if GOOD_TITLE.search(title) and not BAD_TITLE.search(title) and url:
                        try:
                            d=fetch_json(session,url); desc=' '.join(plain(v.get('text')) for v in d.get('jobAd',{}).get('sections',{}).values() if isinstance(v,dict)); url=d.get('postingUrl') or url
                        except Exception as e: health('SmartRecruiters detail',name,0,'failed',type(e).__name__)
                    rows.append(make_record(title=title,company=name,site='SmartRecruiters',location=' '.join(clean(loc.get(k)) for k in ('city','region','country')),remote_flag=loc.get('remote'),description=desc,url=url,date_posted=j.get('releasedDate'),employment=(j.get('typeOfEmployment') or {}).get('label')))
                if len(jobs)<100: break
            health('SmartRecruiters',name,len(rows)-start,'ok')
        except Exception as e: health('SmartRecruiters',name,len(rows)-start,'partial' if len(rows)>start else 'failed',type(e).__name__)
    try:
        jobs=fetch_json(session,'https://apply.workable.com/api/v1/widget/accounts/peoplecert').get('jobs',[])
        for j in jobs: rows.append(make_record(title=j.get('title'),company='PeopleCert',site='Workable',location=j.get('location'),url=j.get('url') or j.get('application_url'),description=plain(j.get('description'))))
        health('Workable','PeopleCert',len(jobs),'ok')
    except Exception as e: health('Workable','PeopleCert',0,'failed',type(e).__name__)
    seeds=config.get("career_sites", {})
    for company,seed in list(seeds.items())[:2] if QUICK else seeds.items():
        start=len(rows); seen=set(); queue=[seed]+[x for x in cache.get(company,[]) if x!=seed and allowed_career_link(seed,x,company)]; boards=[]; errors=0
        while queue and len(seen)<(5 if QUICK else 30):
            u=queue.pop(0)
            if u in seen: continue
            seen.add(u)
            try:
                if re.search(r'/jobs/\d+(?:[-/]|$)|/postings/[a-f0-9-]{20,}|/j/[A-Z0-9]+|/jobs/[a-f0-9-]{20,}',u,re.I):
                    job=extract_page(session,u,company)
                    if job: rows.append(job)
                    continue
                res=session.get(u,timeout=10); res.raise_for_status(); soup=BeautifulSoup(res.text,'html.parser')
                for tag in soup.select('a[href],iframe[src]'):
                    link=urljoin(res.url,tag.get('href') or tag.get('src')).split('#')[0]; label=tag.get_text(' ',strip=True)
                    if not allowed_career_link(seed,link,company) or re.search(r'\.(pdf|png|jpg|zip)(\?|$)|/apply/?$|/application|/hiring-process|/login|/cookie',link,re.I): continue
                    posting=re.search(r'/jobs/\d+(?:[-/]|$)|/postings/[a-f0-9-]{20,}|/j/[A-Z0-9]+|/jobs/[a-f0-9-]{20,}',link,re.I)
                    if posting and label and GOOD_TITLE.search(label) and not BAD_TITLE.search(label): queue.insert(0,link)
                    elif not posting and (re.search(r'/careers?/?$|/jobs/?$',link,re.I) or re.search(r'teamtailor\.com|pinpointhq\.com|greenhouse\.io|lever\.co|ashbyhq\.com|myworkdayjobs\.com|smartrecruiters\.com|workable\.com|icims\.com',urlparse(link).netloc,re.I) and urlparse(link).path in ('','/')):
                        if link not in boards: boards.append(link); queue.append(link)
            except Exception as e: errors+=1; health('Career discovery',company,0,'failed',type(e).__name__)
        cache[company]=list(dict.fromkeys(boards+cache.get(company,[])))[:20]; health('Career discovery',company,len(rows)-start,'partial' if errors else 'ok')
    atomic(BOARD_CACHE,cache); return rows

def self_test():
    for loc,desc,expected in [('Remote - United States','Must reside in California or Oregon','excluded'),('Remote - US','Must reside in the greater Chicago area within Illinois','excluded'),('Remote - United States','Full-time employee','confirmed'),('Hybrid - Ohio','','excluded'),('Remote - CA','','review')]:
        assert remote_status(make_record(location=loc,description=desc))==expected,(loc,desc,remote_status(make_record(location=loc,description=desc)))
    for t,d,e in [('fulltime','','likely permanent'),('contract','','excluded'),('','Full-time W-2 contract','excluded'),('','Full-time employee working with customer contracts','likely permanent')]: assert employment_status(make_record(employment=t,description=d))==e
    print('9 classification fixtures passed')



# Extended classification
EXTRA_TITLE = r'\b(?:software engineer in test|software quality engineer|quality assurance application tester|sdet|test analyst|qa analyst|network engineer|enterprise applications? engineer|systems analyst|itsm manager|service desk manager|manager[, ]+it|director[, ]+(?:of )?it operations|senior manager[, ]+networking|technical support specialist|customer support engineer|support analyst|application analyst|release coordinator|qa lead|test lead|quality assurance manager)\b'
GOOD_TITLE=re.compile(GOOD_TITLE.pattern+'|'+EXTRA_TITLE,re.I)
BAD_TITLE=re.compile(BAD_TITLE.pattern.replace('director|',''),re.I)
_prev_family=role_family
def role_family(r):
    t=r['title']
    if re.search(r'\b(manager|director|head of)\b',t,re.I): return 'Management'
    if re.search(r'\b(qa|quality assurance|software quality|quality engineer|sdet|test(?:ing|er)?|software engineer in test)\b',t,re.I): return 'QA'
    if re.search(r'application|atlassian|zendesk|production support',t,re.I): return 'Application Support'
    return _prev_family(r)

_prev_remote=remote_status
def remote_status(r):
    result=_prev_remote(r)
    if result=='excluded': return result
    d=r['description']; loc=r['location']
    if re.search(r'\b(?:remote within|remote only in|must reside in|must live in)\s+(?:the state of\s+)?'+STATE_PATTERN,d,re.I):
        # Existing classifier handles residency clauses; ambiguous scope stays review.
        if not os.environ.get('JOBSEARCH_STATE') or os.environ['JOBSEARCH_STATE'].lower() not in d.lower(): return 'review'
    if re.search(r'\b(?:fully remote|100% remote|work from home remotely|work remotely from anywhere)\b',d,re.I) and not re.search(r'\b(?:hybrid|onsite|on-site|primarily remote|remote within|remote only|must reside|must live|must be based)\b',d,re.I):
        if re.search(r'\b(?:usa|united states|u\.s\.)\b',loc+' '+d,re.I): return 'confirmed'
    return result

STARTER={
 'greenhouse': {'Cloudflare':'cloudflare','Datadog':'datadog','GitLab':'gitlab','Grafana Labs':'grafanalabs','Elastic':'elastic','Canonical':'canonical','MongoDB':'mongodb','HashiCorp':'hashicorp','Reddit':'reddit','Discord':'discord','Figma':'figma','Dropbox':'dropbox','Stripe':'stripe','Twilio':'twilio','Okta':'okta','Snyk':'snyk','DigitalOcean':'digitalocean','Cockroach Labs':'cockroachlabs','Confluent':'confluent','Databricks':'databricks','Braze':'braze','Squarespace':'squarespace','HubSpot':'hubspot','Asana':'asana','GitHub':'github','Robinhood':'robinhood','Coinbase':'coinbase','Affirm':'affirm','Airbnb':'airbnb','DoorDash':'doordash','Instacart':'instacart','Pinterest':'pinterest','Roblox':'roblox','Notion':'notion','Airtable':'airtable','Fastly':'fastly','Samsara':'samsara','Amplitude':'amplitude'},
 'lever': {'Spotify':'spotify','Palantir':'palantir','Delinea':'delinea','Veeva':'veeva','Rackspace':'rackspace','Kong':'kong','Highspot':'highspot','Lattice':'lattice','Wealthsimple':'wealthsimple','Clari':'clari','Netskope':'netskope','OpenTable':'opentable'},
 'ashby': {'Linear':'linear','Ramp':'ramp','Vanta':'vanta','Deel':'deel','Remote':'remote','Render':'render','Supabase':'supabase','PostHog':'posthog','Retool':'retool','OpenAI':'openai','Anthropic':'anthropic','ElevenLabs':'elevenlabs','Mercury':'mercury','Tailscale':'tailscale','Cribl':'cribl','ClickHouse':'clickhouse','Temporal':'temporal',' dbt Labs':'dbtlabs'} }

def boards_config():
    user=read_dict(BOARDS); result={}
    for kind, entries in STARTER.items():
        merged={slug:{'company':name.strip(),'slug':slug} for name,slug in entries.items()}
        for b in user.get(kind,[]):
            if isinstance(b,dict) and b.get('slug'): merged[b['slug']]=b
        result[kind]=list(merged.values())[:2] if QUICK else list(merged.values())
    return result

_old_identity63=identity
def identity(r):
    m=re.search(r'\bJR\d{5,}\b',r['url']+' '+r['description'],re.I)
    if m:
        return hashlib.sha256((re.sub(r'\W','',r['company'].lower())+'|'+m.group().lower()).encode()).hexdigest()[:20]
    return _old_identity63(r)

RECOVERY={}
def build_recovery_index(rows):
    RECOVERY.clear()
    for r in rows:
        if len(r['description'])>=300:
            RECOVERY.setdefault((norm_title(r['company']),norm_title(r['title'])),[]).append(r)

_prev_enrich63=enrich
def enrich(session,r):
    if _prev_enrich63(session,r): return True
    # Only reuse a description when company, title and location agree and match is unique.
    candidates=[x for x in RECOVERY.get((norm_title(r['company']),norm_title(r['title'])),[]) if x['location'] and norm_title(x['location'])==norm_title(r['location']) and x['site']!=r['site']]
    if len(candidates)==1:
        r['description']=candidates[0]['description']; return True
    return False

def allowed_career_link(seed,link,company):
    a=urlparse(seed); b=urlparse(link); host=b.hostname or ''; origin=a.hostname or ''
    if b.scheme!='https' or not host: return False
    if host==origin or host.removeprefix('www.')==origin.removeprefix('www.'): return True
    if host in ('www.teamtailor.com','teamtailor.com','career.teamtailor.com','support.teamtailor.com','docs.teamtailor.com','trust.teamtailor.com','www.pinpointhq.com','pinpointhq.com','workwithus.pinpointhq.com','trends.pinpointhq.com'): return False
    token=re.sub(r'[^a-z0-9]','',company.lower())
    return bool(token and token in re.sub(r'[^a-z0-9]','',host+b.path.lower()) and any(host.endswith('.'+x) for x in ('teamtailor.com','pinpointhq.com','greenhouse.io','lever.co','ashbyhq.com','myworkdayjobs.com','smartrecruiters.com','workable.com','icims.com')))

_prev_test63=self_test
def self_test():
    from unittest.mock import patch
    with patch.dict(os.environ, {'JOBSEARCH_STATE':'Ohio'}): _prev_test63()
    for t,f in [('Software Engineer in Test','QA'),('Senior Software Quality Engineer','QA'),('Director, IT Operations','Management'),('Network Engineer','Infrastructure'),('Enterprise Applications Engineer, Zendesk','Application Support')]:
        r=make_record(title=t); assert not reject(r),(t,reject(r)); assert role_family(r)==f,(t,role_family(r))
    r=make_record(title='Support Engineer',location='New York, NY, USA',description='Fully remote position.',remote_flag='False'); assert remote_status(r)=='confirmed'
    a=make_record(company='NVIDIA',title='Engineer',url='https://example.com/a',description='JR2030522'); b=make_record(company='NVIDIA',title='Engineer',url='https://example.com/b',description='JR2030522'); assert identity(a)==identity(b)
    assert not allowed_career_link('https://example.teamtailor.com/jobs','https://career.teamtailor.com/jobs','Example')
    print('8 additional classification fixtures passed')

