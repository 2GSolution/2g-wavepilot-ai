import asyncio,json,tempfile,unittest,wave,io,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace
from aiohttp.test_utils import TestClient,TestServer
from server import Service
from wavepilot import create

class PublicEdition(unittest.IsolatedAsyncioTestCase):
 async def test_redirect_policy_supports_clients_without_allowing_unsafe_schemes(self):
  from auth import allowed_redirect
  for uri in ['https://claude.ai/api/mcp/auth_callback','https://client.example/callback','http://localhost:7777/oauth/callback','http://127.0.0.1:8888/callback','http://[::1]:7777/callback']:self.assertTrue(allowed_redirect(uri),uri)
  for uri in ['http://client.example/callback','javascript:alert(1)','file:///callback','https://user:password@client.example/callback','https://client.example/callback#fragment','https://client.example:invalid/callback',None]:self.assertFalse(allowed_redirect(uri),uri)
 async def test_unavailable_host_load_is_not_reported_as_zero(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'http://localhost:8895',True,bootstrap=True)
   with patch('server.os.getloadavg',None):result=await service.command('system_status',{},'test')
   self.assertIsNone(result['load_average']);self.assertIn('storage',result)
 async def test_first_run_setup_is_private_single_use_and_allows_own_source(self):
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'http://localhost:8895',True);client=TestClient(TestServer(service.app()));await client.start_server()
   try:
    self.assertFalse((Path(folder)/'initial-access.txt').exists());self.assertEqual(service.auth.state['users'],{})
    status=await (await client.get('/api/session')).json();self.assertTrue(status['setup_required'])
    body={'setup_code':'incorrect','username':'test-operator','password':'Test-only-account-2026!'}
    self.assertEqual((await client.post('/api/setup',json=body)).status,403)
    body['setup_code']=service.auth.state['setup_code']
    self.assertEqual((await client.post('/api/setup',json=body,headers={'Origin':'https://unrelated.example'})).status,403)
    self.assertEqual((await client.post('/api/setup',json=body)).status,200)
    self.assertEqual((await client.post('/api/setup',json=body)).status,409);self.assertNotIn('setup_code',service.auth.state)
    login=await (await client.post('/api/login',json={'username':body['username'],'password':body['password']})).json();headers={'X-CSRF-Token':login['csrf']}
    self.assertEqual((await client.get('/api/source')).status,200)
    self.assertEqual((await client.post('/api/source',json={'host':'receiver.local','port':1234},headers=headers)).status,200)
    self.assertEqual(json.loads((Path(folder)/'source.json').read_text()),{'host':'receiver.local','port':1234})
    self.assertEqual((await client.post('/api/source',json={'host':'bad/host','port':1234},headers=headers)).status,400)
    self.assertEqual((await client.post('/api/demo/session',json={},headers=headers)).status,404)
    self.assertEqual((await client.get('/api/ai/settings')).status,200);self.assertFalse((await (await client.get('/api/ai/settings')).json())['configured'])
   finally:await client.close()

 async def test_demo_is_isolated_no_paid_ai_and_produces_real_wav(self):
  with tempfile.TemporaryDirectory()as folder:
   args=SimpleNamespace(demo=True,origin='http://localhost:8895',port=8895,data_dir=folder)
   app=create(args);client=TestClient(TestServer(app));await client.start_server()
   try:
    login=await (await client.post('/api/demo/session',json={})).json();headers={'X-CSRF-Token':login['csrf']}
    self.assertTrue((await (await client.get('/api/state')).json())['demo'])
    self.assertEqual((await client.post('/api/source',json={'host':'receiver.local','port':1234},headers=headers)).status,403)
    self.assertEqual((await client.post('/api/ai/settings',json={'enabled':True},headers=headers)).status,403)
    async def command(name,arguments={}):
     response=await client.post('/api/command',json={'name':name,'arguments':arguments},headers=headers);self.assertEqual(response.status,200,await response.text());return await response.json()
    result=await command('scout_ai_analyze',{'question':'audio in 3 hours','language':'en'});self.assertEqual(result['model'],'Local demo · no API request');self.assertTrue(result['opportunities'])
    await command('recording_start',{'kind':'audio','duration':.15});await asyncio.sleep(.45);record=(await command('recordings_list'))[0]
    self.assertEqual(record['status'],'completed');self.assertGreater(record['bytes'],1000)
    data=(Path(folder)/'recordings'/record['filename']).read_bytes()
    with wave.open(io.BytesIO(data))as wav:self.assertEqual(wav.getframerate(),48000);self.assertGreater(wav.getnframes(),1000)
    self.assertFalse((await (await client.get('/api/ai/settings')).json())['configured'])
   finally:await client.close()
   args.demo=False
   with self.assertRaises(SystemExit):create(args)

if __name__=='__main__':unittest.main()
