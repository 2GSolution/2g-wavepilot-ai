import asyncio,json,sys,tempfile,unittest
from urllib.parse import urlsplit
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import aiohttp
from aiohttp.test_utils import TestServer
from showcase import Showcase

class ShowcaseIsolation(unittest.IsolatedAsyncioTestCase):
 async def test_visitors_are_isolated_and_reset_discards_session_files(self):
  gateway=Showcase('http://localhost:8895',ttl=60,max_sessions=3);server=TestServer(gateway.app());await server.start_server();origin=str(server.make_url('')).rstrip('/')
  async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))as a,aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))as b:
   try:
    async def get(client,path):
     async with client.get(origin+path)as r:self.assertEqual(r.status,200);return await r.json()
    first=await get(a,'/api/session');second=await get(b,'/api/session');self.assertNotEqual(first['csrf'],second['csrf']);self.assertEqual(len(gateway.sessions),2)
    paths=[Path(s['folder'].name)for s in gateway.sessions.values()]
    headers={'X-CSRF-Token':first['csrf']}
    async with a.post(origin+'/api/command',json={'name':'radio_tune','arguments':{'frequency':101100000,'mode':'NFM'}},headers=headers)as r:self.assertEqual(r.status,200)
    self.assertEqual((await get(a,'/api/state'))['settings']['channels'][0]['frequency'],101100000);self.assertEqual((await get(b,'/api/state'))['settings']['channels'][0]['frequency'],100100000)
    async with a.post(origin+'/api/command',json={'name':'recording_start','arguments':{'kind':'audio','duration':.15}},headers=headers)as r:self.assertEqual(r.status,200)
    await asyncio.sleep(.45)
    async with a.post(origin+'/api/command',json={'name':'recordings_list','arguments':{}},headers=headers)as r:record=(await r.json())[0]
    link=urlsplit(record['download_url'])
    async with a.get(origin+link.path+'?'+link.query,headers={'Range':'bytes=0-43'})as r:
     self.assertEqual(r.status,206);self.assertEqual(r.headers['Content-Length'],'44');self.assertEqual((await r.read())[:4],b'RIFF')
    async with a.post(origin+'/api/command',json={'name':'frequency_import','arguments':{'data':{}}},headers=headers)as r:self.assertEqual(r.status,403)
    async with a.post(origin+'/api/ai/settings',json={'enabled':True},headers=headers)as r:self.assertEqual(r.status,403)
    async with a.post(origin+'/api/anything',data=b'uploaded',headers={'Content-Type':'multipart/form-data; boundary=example'})as r:self.assertEqual(r.status,415)
    async with a.post(origin+'/mcp',json={})as r:self.assertEqual(r.status,403)
    async with a.post(origin+'/api/showcase/reset',json={})as r:self.assertEqual(r.status,200)
    self.assertEqual(len(gateway.sessions),1);self.assertEqual(sum(p.exists()for p in paths),1)
    self.assertTrue((await get(b,'/api/state'))['showcase'])
   finally:await server.close()

 async def test_expiry_removes_folder_and_new_visitor_starts_fresh(self):
  import time
  gateway=Showcase('http://localhost:8895',ttl=60,max_sessions=1);server=TestServer(gateway.app());await server.start_server();origin=str(server.make_url('')).rstrip('/')
  try:
   async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))as first,aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))as other:
    async with first.get(origin+'/api/session')as response:self.assertEqual(response.status,200);initial=await response.json()
    token,session=next(iter(gateway.sessions.items()));folder=Path(session['folder'].name)
    async with other.get(origin+'/api/session')as response:self.assertEqual(response.status,503)
    session['last_seen']=time.monotonic()-61;await gateway.expire_sessions()
    self.assertFalse(folder.exists());self.assertFalse(gateway.sessions)
    async with first.get(origin+'/api/session')as response:fresh=await response.json();self.assertNotEqual(fresh['csrf'],initial['csrf'])
    self.assertNotIn(token,gateway.sessions)
  finally:await server.close()

 async def test_stale_requests_after_reset_do_not_allocate_or_rewrite_session_cookie(self):
  gateway=Showcase('http://localhost:8895',ttl=60,max_sessions=2);server=TestServer(gateway.app());await server.start_server();origin=str(server.make_url('')).rstrip('/')
  try:
   async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))as client:
    async with client.get(origin+'/api/session')as response:initial=await response.json();self.assertIn('wavepilot_showcase',response.cookies)
    old_token=next(iter(gateway.sessions))
    async with client.get(origin+'/api/state')as response:self.assertNotIn('wavepilot_showcase',response.cookies)
    ws=await client.ws_connect(origin+'/ws');await ws.receive_json()
    async with client.post(origin+'/api/showcase/reset',json={})as response:self.assertEqual(response.status,200)
    await ws.close();self.assertEqual(len(gateway.sessions),0)
    for path in ['/api/state','/ws','/favicon.ico']:
     async with client.get(origin+path,headers={'Cookie':'wavepilot_showcase='+old_token})as response:self.assertEqual(response.status,404 if path=='/favicon.ico'else 409);self.assertNotIn('wavepilot_showcase',response.cookies)
    self.assertEqual(len(gateway.sessions),0)
    async with client.head(origin+'/')as response:self.assertEqual(response.status,200)
    self.assertEqual(len(gateway.sessions),0)
    async with client.get(origin+'/api/session')as response:fresh=await response.json()
    self.assertNotEqual(initial['csrf'],fresh['csrf']);self.assertEqual(len(gateway.sessions),1)
  finally:await server.close()

if __name__=='__main__':unittest.main()
