import unittest,tempfile,argparse
from pathlib import Path
from unittest.mock import patch
import matching as m, providers as p, search_jobs as e
from reportlab.pdfgen import canvas
class PublicTests(unittest.TestCase):
 def test_report(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(e,'DATA',Path(tmp)/'data'),patch.object(e,'REPORTS',Path(tmp)/'reports'):
   pdf=Path(tmp)/'fictional.pdf'; c=canvas.Canvas(str(pdf));c.drawString(40,700,'Example Candidate: Linux Python networking troubleshooting');c.showPage();c.drawString(40,700,'Automation and technical support');c.save()
   self.assertEqual(len(m.load(pdf)[1]),2)
   a=argparse.Namespace(run='fixture',resume_file=str(pdf),categories=e.CATEGORIES,min_score=75,all=True,quick=True,rescore=False)
   r=p.make_record(title='Linux Systems Engineer',company='Fixture',location='Remote - United States',description='Full-time employee. Linux Python networking troubleshooting. '*15,url='https://example.com/job',site='fixture',employment='fulltime');e.store(a.run,[r,r]);path=e.report(a,True);self.assertIn('fictional.pdf',path.read_text());self.assertTrue((path.parent/'All_Candidates.csv').exists())
   with e.db() as db:self.assertEqual(db.execute('select count(*) from jobs').fetchone()[0],1)
 def test_gaps(self):
  self.assertLessEqual(m.assess('Linux Python','Required qualifications: Linux Python AWS Selenium','QA Engineer')[0],74)
  self.assertTrue(m.gates('Requires an active DoD Secret clearance.')[1]);self.assertFalse(m.gates("Bachelor's degree or equivalent experience.")[1])
 def test_state(self):
  import os
  r=p.make_record(location='Remote - United States',description='Must reside in California or Oregon')
  with patch.dict(os.environ,{'JOBSEARCH_STATE':'Ohio'}):self.assertEqual(e.location(r),'excluded')
  with patch.dict(os.environ,{'JOBSEARCH_STATE':''}):self.assertEqual(e.location(r),'review')
 def test_html(self):
  from description_format import format_description
  out=format_description('Requirements: <script>alert(1)</script>');self.assertNotIn('<script>',out);self.assertIn('&lt;script&gt;',out)
