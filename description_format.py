"""Presentation-only formatting for flattened provider descriptions."""
import html
import re

HEAD = r'(?:about (?:us|the company|the role|the job|the position|the team)|job (?:description|summary|overview|requirements|responsibilities)|position (?:summary|overview)|role (?:overview|summary)|(?:key |essential |primary |job )?(?:duties and responsibilities|responsibilities|duties)|(?:minimum |required |preferred |basic |desired |additional )?(?:qualifications|requirements|skills|experience)|what (?:you[’\']ll do|you will do|you bring|we offer|we[’\']re looking for)|who (?:we are|you are)|education(?: and experience)?|benefits(?: and compensation)?|compensation(?: and benefits)?|salary(?: range)?|work location|how to apply|equal opportunity(?: employer)?)'

def format_description(value):
    s=str(value or '').replace('\r\n','\n').replace('\r','\n')
    if not s.strip(): return '<p>No description available.</p>'
    # Recognize explicit Markdown headings and common labelled sections.
    s=re.sub(r'(?<!\S)#{1,6}\s+([^\n]+?)(?=\s+\*\*|\s+[-*•]\s|\n|$)',r'\n\1\n',s)
    s=re.sub(r'(?i)(?<!\w)(?:\*\*)?('+HEAD+r')\s*:(?:\*\*)?',r'\n@@HEAD@@\1:\n',s)
    s=re.sub(r'(?i)\*\*('+HEAD+r')\*\*',r'\n@@HEAD@@\1\n',s)
    s=re.sub(r'(?<!\S)([•▪●]|[-*](?![*])|\d+[.)])\s+',r'\n@@ITEM@@\1 ',s)
    out=[]; items=[]
    def inline(t):
        return re.sub(r'\*\*([^*\n]+)\*\*',r'<strong>\1</strong>',html.escape(t,quote=True))
    def flush():
        if items: out.append('<ul>'+''.join('<li>'+inline(x)+'</li>' for x in items)+'</ul>'); items.clear()
    for line in s.splitlines():
        line=line.strip()
        if not line: flush(); continue
        if line.startswith('@@ITEM@@'):
            items.append(re.sub(r'^@@ITEM@@(?:[•▪●*-]|\d+[.)])\s+','',line)); continue
        flush()
        if line.startswith('@@HEAD@@') or re.fullmatch(HEAD+r':?',line,re.I):
            out.append('<h3>'+inline(line.removeprefix('@@HEAD@@'))+'</h3>'); continue
        # Break long flattened prose into readable groups, without summarizing.
        sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',line)
        for i in range(0,len(sentences),3): out.append('<p>'+inline(' '.join(sentences[i:i+3]))+'</p>')
    flush(); return ''.join(out)
