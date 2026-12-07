"""Local, deterministic resume evidence matching; no external AI required."""
import re, math
from pathlib import Path
from collections import Counter
from pypdf import PdfReader
SKILLS={
'Linux':r'linux|ubuntu|debian|red hat|rhel','Unix':r'unix|solaris','Windows Server':r'windows server','Active Directory':r'active directory','SharePoint':r'sharepoint','Virtualization':r'vmware|kvm|virtualization','Azure':r'azure|aks','Kubernetes':r'kubernetes|k8s|aks','Terraform':r'terraform','Helm':r'helm','GitOps':r'gitops|argocd|argo cd','Docker':r'docker','Ansible':r'ansible','Git':r'git|github','CI/CD':r'ci/cd|pipelines?|continuous integration','Bash':r'bash|shell scripting','Python':r'python','Perl':r'perl','MySQL':r'mysql','Redis':r'redis','Web servers':r'apache|nginx|haproxy','Monitoring':r'monitoring|observability|datadog|zabbix','Networking':r'networking|dns|dhcp|tcp/ip|vlan|vpn|load balancing','Incident response':r'incident response|production incidents|escalations?','Troubleshooting':r'troubleshoot\w*','QA':r'quality assurance|\bqa\b|software testing','Regression testing':r'regression testing','Release validation':r'release validation|release management|production readiness','Test automation':r'automated testing|test automation','Technical support':r'technical support|customer support','Application support':r'application support|production support|application infrastructure','Management':r'it management|operations management|team lead|leadership|managed|manager','Disaster recovery':r'disaster recovery|business continuity','Security':r'system hardening|security validation|patching','SaaS':r'saas','AWS':r'aws|amazon web services|eks','GCP':r'gcp|google cloud|gke','Selenium':r'selenium','Playwright':r'playwright','Cypress':r'cypress','Java':r'java','Go':r'golang|go programming','C#':r'c#|\.net','ServiceNow':r'servicenow','Salesforce':r'salesforce','PostgreSQL':r'postgresql|postgres','Jenkins':r'jenkins','OpenShift':r'openshift','Splunk':r'splunk','React':r'react','TypeScript':r'typescript'}
def skills(t):return {k for k,v in SKILLS.items() if re.search(r'(?<!\w)(?:'+v+r')(?!\w)',t,re.I)}
def tokens(t):return Counter(re.findall(r'[a-z][a-z0-9+#/-]{2,}',t.lower()))
def cosine(a,b):return sum(v*b.get(k,0) for k,v in a.items())/(math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values())) or 1)
def load(path):
    path=Path(path).expanduser().resolve(); pages=[p.extract_text() or '' for p in PdfReader(path).pages]
    if not pages or any(not x.strip() for x in pages):raise ValueError('Résumé has empty or unreadable pages')
    text='\n'.join(pages); return path,pages,text

def gates(d,title=''):
    d=re.sub(r'\s+',' ',d); flags=[]
    if re.search(r'\b(?:active|current|existing)\s+(?:dod\s+)?(?:secret|top secret|ts/sci|security clearance)|(?:secret|top secret|ts/sci) clearance (?:is )?required',d,re.I):flags.append('Verify active clearance requirement')
    if re.search(r'\b(?:bachelor[’\']?s?|master[’\']?s?|four.year)\s+(?:degree|in\b)',d,re.I) and not re.search(r'equivalent (?:professional |work |relevant |practical )?experience|experience (?:in lieu|may substitute)|degree or equivalent|combination of education and experience',d,re.I):flags.append('Verify degree requirement')
    if re.search(r'\b(?:manufacturing|supplier quality|mechanical|aerospace|civil|electrical) (?:quality |test )?engineer\b',title,re.I):return 'Non-IT engineering',[]
    if re.search(r'\b(?:[3-9]|\d{2,})\+?\s*years?\b[^.;]{0,100}\b(?:kubernetes|terraform|aks)\b',d,re.I):flags.append('Verify required years of cloud-native experience')
    return '',flags

def assess(text,d,title):
    have=skills(text); requested=skills(d+' '+title); hits=have&requested; missing=requested-have
    required=set(); preferred=set(); mode='unknown'
    for line in re.split(r'\n|(?<=[.;])\s+|(?=\*\s)',d):
        if re.search(r'preferred qualifications|nice to have|bonus points|desirable',line,re.I):mode='preferred'
        elif re.search(r'required qualifications|minimum qualifications|requirements|what you bring|must have',line,re.I):mode='required'
        elif re.search(r'benefits|equal opportunity|about us',line,re.I):mode='unknown'
        if mode=='required' or re.search(r'\brequired\b|\bmust have\b',line,re.I):required |= skills(line)
        elif mode=='preferred' or re.search(r'\bpreferred\b|nice to have',line,re.I):preferred |= skills(line)
    gap=required-have; coverage=len(hits)/max(1,len(requested)); req=len(required&have)/len(required) if required else coverage
    sim=min(1,cosine(tokens(text),tokens(d+' '+title)))
    score=round(100*(.40*coverage+.30*req+.25*sim+.05*(len(preferred&have)/len(preferred) if preferred else coverage)),1)
    flags=[]
    if gap:flags.append('Required skills not documented: '+', '.join(sorted(gap)))
    if missing:flags.append('Other skills not documented: '+', '.join(sorted(missing-gap))) if missing-gap else None
    if gap:score=min(score,74)
    if len(hits)<3:score=min(score,69)
    if not hits:score=0
    return score,sorted(hits),flags
