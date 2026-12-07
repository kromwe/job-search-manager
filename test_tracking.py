import unittest,tempfile,json,sqlite3,urllib.request,urllib.error
from pathlib import Path
import tracking
class TrackingTests(unittest.TestCase):
 def test_http_persistence(self):
  with tempfile.TemporaryDirectory() as tmp:
   data=Path(tmp); reports=data/'Reports'; folder=reports/'fixture';folder.mkdir(parents=True);(folder/'Results.html').write_text('fixture')
   with tracking.connect(data) as c:
    c.execute('CREATE TABLE jobs(run TEXT,id TEXT,payload TEXT)');c.execute('INSERT INTO jobs VALUES(?,?,?)',('run','job',json.dumps(dict(title='Engineer',company='Example',url='https://example.com'))))
   server,base=tracking.start(data,reports)
   origin=base.split('/',3)[:3];origin='/'.join(origin)
   def post(status,origin=origin):
    return json.load(urllib.request.urlopen(urllib.request.Request(base+'api/status',data=json.dumps(dict(id='job',status=status)).encode(),headers={'Content-Type':'application/json','Origin':origin})))
   try:
    self.assertEqual(post('Applied')['job']['status'],'Applied'); date=tracking.states(data)['job']['date'];self.assertTrue(date);self.assertEqual(post('Applied')['job']['date'],date)
    self.assertIn('Engineer',urllib.request.urlopen(base+'history').read().decode());self.assertEqual(urllib.request.urlopen(base+'report/fixture/Results.html').read(),b'fixture')
    with self.assertRaises(urllib.error.HTTPError):post('Rejected','https://example.com')
    self.assertEqual(post('Rejected')['job']['status'],'Rejected');self.assertEqual(post(''),{});post('Applied');(folder/'Results.html').unlink();self.assertEqual(tracking.states(data)['job']['status'],'Applied')
   finally:server.shutdown();server.server_close()
   server,base=tracking.start(data,reports)
   try:self.assertEqual(json.load(urllib.request.urlopen(base+'api/states'))['job']['status'],'Applied')
   finally:server.shutdown();server.server_close()
if __name__=='__main__':unittest.main()
