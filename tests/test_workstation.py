import asyncio, base64, copy, hashlib, json, os, sys, tempfile, unittest, wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from aiohttp.test_utils import TestServer,TestClient
from aiohttp import WSMsgType
from server import Service,TOOLS
from engine import Demod,DEFAULT,Radio
from auth import token

class DSP(unittest.TestCase):
 def test_cw_beat_note_survives_narrow_channel_filter(self):
  from engine import filter_edges
  c=copy.deepcopy(DEFAULT['channels'][0]);c.update(frequency=400002500,mode='CW',bandwidth=700,cw_pitch=700,squelch_enabled=False,muted=False,audio_agc=False,volume=1);c['filter_low'],c['filter_high']=filter_edges('CW',700);demod=Demod(c,1536000)
  y=np.concatenate([demod.run(np.full(65536,.3+0j),400002500)[0]for _ in range(20)])[8000:]
  frequency=np.fft.rfftfreq(len(y),1/48000)[np.argmax(np.abs(np.fft.rfft(y)))];self.assertLess(abs(frequency-700),5);self.assertGreater(float(np.sqrt(np.mean(y*y))),.15)
 def test_demodulation_and_selectivity(self):
  rate=1536000;n=131072;t=np.arange(n)/rate;c=copy.deepcopy(DEFAULT['channels'][0]);c.update(mode='NFM',bandwidth=12500,frequency=100000000,squelch=-150,volume=1,audio_agc=False)
  iq=.5*np.exp(1j*3*np.sin(2*np.pi*1000*t))
  out,level=Demod(c,rate).run(iq,100000000)
  fft=np.abs(np.fft.rfft(out[500:]));freq=np.fft.rfftfreq(len(out[500:]),1/48000)[np.argmax(fft)]
  self.assertLess(abs(freq-1000),25);self.assertGreater(level,-10)
  for mode in ['WFM','AM','USB','LSB','CW','RAW']:
   c['mode']=mode;c['bandwidth']=180000 if mode=='WFM' else 5000
   x=.5*(1+.3*np.sin(2*np.pi*1000*t)) if mode=='AM' else .5*np.exp(2j*np.pi*(1000 if mode!='LSB' else -1000)*t)
   audio,_=Demod(c,rate).run(x.astype(complex),100000000)
   self.assertTrue(np.isfinite(audio).all(),mode);self.assertGreater(len(audio),1000)
 def test_invalid_state_is_rejected(self):
  s=copy.deepcopy(DEFAULT);s['channels'][0]['frequency']+=2000000
  with self.assertRaises(ValueError):Radio.validate(s)

class Workstation(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.temp=tempfile.TemporaryDirectory();self.service=Service(self.temp.name,'https://radio.example.com',True,bootstrap=True);self.server=TestServer(self.service.app());self.client=TestClient(self.server);await self.client.start_server()
  access=(Path(self.temp.name)/'initial-access.txt').read_text();self.password=next(x[10:] for x in access.splitlines() if x.startswith('Password: '))
  response=await self.client.post('/api/login',json={'username':'admin','password':self.password});self.assertEqual(response.status,200);self.csrf=(await response.json())['csrf'];self.headers={'X-CSRF-Token':self.csrf}
 async def asyncTearDown(self):await self.client.close();self.temp.cleanup()
 async def command(self,name,arguments=None):
  r=await self.client.post('/api/command',json={'name':name,'arguments':arguments or {}},headers=self.headers);self.assertEqual(r.status,200,await r.text());return await r.json()
 async def grant(self,redirect='https://chatgpt.com/connector_platform_oauth_redirect'):
  r=await self.client.post('/oauth/register',json={'redirect_uris':[redirect],'client_name':'SDK test','token_endpoint_auth_method':'none'});self.assertEqual(r.status,201);cid=(await r.json())['client_id'];verifier=token();challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
  q={'client_id':cid,'redirect_uri':redirect,'response_type':'code','state':'my-state','resource':self.service.auth.resource,'scope':'sdr','code_challenge':challenge,'code_challenge_method':'S256'}
  r=await self.client.get('/oauth/authorize',params=q,allow_redirects=False);self.assertEqual(r.status,302)
  from urllib.parse import urlsplit,parse_qs
  nonce=parse_qs(urlsplit(r.headers['Location']).query)['connect'][0]
  r=await self.client.post('/oauth/approve',json={'request':nonce,'allow':True},headers=self.headers);self.assertEqual(r.status,200)
  code=parse_qs(urlsplit((await r.json())['redirect']).query)['code'][0]
  form={'grant_type':'authorization_code','client_id':cid,'redirect_uri':redirect,'code':code,'code_verifier':verifier,'resource':self.service.auth.resource}
  wrong={**form,'code_verifier':'a'*43};r=await self.client.post('/oauth/token',data=wrong);self.assertEqual(r.status,400)
  r=await self.client.post('/oauth/token',data=form);self.assertEqual(r.status,200);tokens=await r.json()
  r=await self.client.post('/oauth/token',data=form);self.assertEqual(r.status,400)
  return cid,tokens
 async def test_registered_cloud_and_loopback_mcp_clients(self):
  for redirect in ['https://claude.ai/api/mcp/auth_callback','http://127.0.0.1:7777/oauth/callback']:
   cid,tokens=await self.grant(redirect)
   response=await self.client.post('/mcp',json={'jsonrpc':'2.0','id':7,'method':'tools/call','params':{'name':'profile_get','arguments':{}}},headers={'Authorization':'Bearer '+tokens['access_token']})
   self.assertEqual(response.status,200);result=await response.json();self.assertFalse(result['result']['isError']);self.assertEqual(result['result']['structuredContent']['role'],'full')
 async def test_shared_state_stream_recording_and_frequency_manager(self):
  # Deterministic RTL0 server with a 1 kHz NFM modulation. Never accesses hardware.
  async def source(reader,writer):
   try:
    writer.write(b'RTL0'+bytes(8));await writer.drain();n=0;rate=1536000
    while True:
     t=(np.arange(32768)+n)/rate;n+=32768;x=.4*np.exp(3j*np.sin(2*np.pi*1000*t));b=np.empty(65536,np.uint8);b[::2]=np.clip(x.real*127.5+127.5,0,255);b[1::2]=np.clip(x.imag*127.5+127.5,0,255);writer.write(b.tobytes());await writer.drain();await asyncio.sleep(32768/rate)
   except (ConnectionError,asyncio.CancelledError):pass
   finally:writer.close()
  receiver=await asyncio.start_server(source,'127.0.0.1',0);os.environ['RTL_PORT']=str(receiver.sockets[0].getsockname()[1])
  try:
   cid,tokens=await self.grant();ws=await self.client.ws_connect('/ws');await ws.receive_json()
   request={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'radio_tune','arguments':{'frequency':100000000,'mode':'NFM'}}}
   response=await self.client.post('/mcp',json=request,headers={'Authorization':'Bearer '+tokens['access_token']});result=await response.json();self.assertFalse(result['result']['isError']);self.assertEqual(self.service.radio.actor,'mcp')
   msg=await ws.receive_json();self.assertEqual(msg['state']['settings']['channels'][0]['mode'],'NFM');self.assertEqual(msg['state']['actor'],'mcp')
   await self.command('radio_start')
   two=await self.command('vfo_add',{'frequency':100020000,'mode':'NFM','name':'Second VFO'});self.assertEqual(len(two['settings']['channels']),2)
   await self.command('vfo_remove',{'id':two['settings']['channels'][1]['id']})
   audio=await self.command('recording_start',{'kind':'audio','duration':.3});iq=await self.command('recording_start',{'kind':'iq','duration':.3});heard=False
   for _ in range(40):
    msg=await ws.receive(timeout=3)
    if msg.type==WSMsgType.BINARY and np.max(np.abs(np.frombuffer(msg.data,'<i2')))>100:heard=True;break
   self.assertTrue(heard);await asyncio.sleep(.6);records=await self.command('recordings_list');self.assertEqual(len(records),2)
   for r in records:self.assertEqual(r['status'],'completed');self.assertGreater(r['bytes'],1000);self.assertIn('download_url',r)
   self.assertIn('peaks',await self.command('spectrum_peaks',{'threshold':-100}))
   await self.command('scan_start',{'frequencies':[100000000,100100000],'dwell':.2,'threshold':-150});await asyncio.sleep(.6)
   scanned=await self.command('scan_status');self.assertFalse(scanned['running']);self.assertEqual(len(scanned['hits']),2)
   await self.command('scan_stop')
   wav=next(r for r in records if r['kind']=='audio')
   with wave.open(str(self.service.radio.record_dir/wav['filename']))as f:self.assertEqual(f.getframerate(),48000);self.assertGreater(f.getnframes(),1000)
   await self.command('radio_stop');await ws.close()
   recorded=next(x for x in records if x['kind']=='iq')
   await self.command('playback_start',{'id':recorded['id'],'loop':True});await asyncio.sleep(.1)
   self.assertTrue(self.service.radio.running);self.assertEqual(self.service.radio.source,'recording')
   await self.command('playback_seek',{'seconds':.1});await self.command('playback_stop');self.assertEqual(self.service.radio.source,'rtl_tcp')
   bookmark=await self.command('frequency_save',{'name':'Test frequency','group':'Marine'});await self.command('frequency_group_save',{'name':'Boats','previous_name':'Marine'});manager=await self.command('frequency_export');self.assertIn('Boats',manager['groups']);self.assertEqual(manager['bookmarks'][0]['group'],'Boats')
   await self.command('frequency_import',{'data':manager['sdrpp']});self.assertEqual(len(self.service.manager['bookmarks']),2)
   await self.command('frequency_recall',{'id':bookmark['id'],'start':False});await self.command('frequency_delete',{'id':bookmark['id']});await self.command('frequency_group_delete',{'name':'Boats'});self.assertEqual(self.service.manager['bookmarks'],[])
   self.assertIn('cpu_cores',await self.command('system_status'));self.assertTrue(await self.command('activity_get'));self.assertEqual(len((await self.command('capabilities_get'))['tools']),len(TOOLS))
   meta=await self.command('recording_metadata',{'id':audio['id']});self.assertEqual(meta['kind'],'audio');await self.command('recording_delete',{'id':audio['id']});self.assertEqual(len(await self.command('recordings_list')),1)
  finally:receiver.close();await receiver.wait_closed();os.environ.pop('RTL_PORT',None)
 async def test_auth_oauth_independent_sdk_and_revocation(self):
  r=await self.client.get('/mcp');self.assertEqual(r.status,401);self.assertIn('resource_metadata',r.headers['WWW-Authenticate'])
  r=await self.client.post('/api/command',json={'name':'radio_stop'});self.assertEqual(r.status,403)
  r=await self.client.post('/oauth/register',json={'redirect_uris':['http://untrusted.example/callback']});self.assertEqual(r.status,400)
  cid,tokens=await self.grant()
  import httpx2
  from mcp.client import ClientSession
  from mcp.client.streamable_http import streamable_http_client
  async with httpx2.AsyncClient(headers={'Authorization':'Bearer '+tokens['access_token']}) as http:
   async with streamable_http_client(str(self.server.make_url('/mcp')),http_client=http) as streams:
    async with ClientSession(streams[0],streams[1]) as session:
     initialized=await session.initialize();tools=await session.list_tools();self.assertEqual(len(tools.tools),len(TOOLS));status=await session.call_tool('radio_status',{});self.assertFalse(status.is_error);self.assertIn('settings',status.structured_content)
  form={'grant_type':'refresh_token','client_id':cid,'refresh_token':tokens['refresh_token'],'resource':self.service.auth.resource}
  r=await self.client.post('/oauth/token',data=form);self.assertEqual(r.status,200);new=await r.json()
  r=await self.client.post('/oauth/token',data=form);self.assertEqual(r.status,400);self.assertIsNone(self.service.auth.identity(new['access_token']))
  await self.grant();r=await self.client.post('/api/account',json={'username':'new-owner','current_password':self.password,'password':'a-new-owner-password'},headers=self.headers);self.assertEqual(r.status,200);self.assertFalse(self.service.auth.state['grants'])
  r=await self.client.post('/api/login',json={'username':'new-owner','password':'a-new-owner-password'});self.assertEqual(r.status,200)
 async def test_transactional_frequency_import(self):
  bad={'bookmarks':[{'name':'Valid','frequency':100000000},{'name':'Invalid','frequency':-3}]}
  r=await self.client.post('/api/command',json={'name':'frequency_import','arguments':{'data':bad}},headers=self.headers);self.assertEqual(r.status,400);self.assertEqual(self.service.manager['bookmarks'],[])
 async def test_actual_sdrpp_export_shape_and_modes(self):
  exported={'bookmarks':{'CW beacon':{'frequency':14050000,'bandwidth':700,'mode':5},'LSB voice':{'frequency':7100000,'bandwidth':2700,'mode':6},'DSB':{'frequency':100000000,'bandwidth':10000,'mode':3}}}
  await self.command('frequency_import',{'data':exported});m=await self.command('frequency_export');self.assertEqual({b['name']:b['mode']for b in m['bookmarks']},{'CW beacon':'CW','LSB voice':'LSB','DSB':'DSB'});self.assertEqual(m['sdrpp_bookmarks'],exported)
 async def test_session_survives_restart_and_logout_stays_revoked(self):
  from auth import Auth
  self.service.auth=Auth(self.temp.name,'https://radio.example.com',True)
  r=await self.client.get('/api/session');self.assertTrue((await r.json())['authenticated'])
  r=await self.client.post('/api/logout',json={},headers=self.headers);self.assertEqual(r.status,200)
  self.service.auth=Auth(self.temp.name,'https://radio.example.com',True)
  r=await self.client.get('/api/session');self.assertFalse((await r.json())['authenticated'])
 async def test_direct_chatgpt_cimd_flow_with_actual_public_metadata_shape(self):
  # Same client identity/metadata shape as ChatGPT's production CIMD, no DCR.
  from unittest.mock import patch
  from urllib.parse import urlsplit,parse_qs
  document={'client_id':'https://chatgpt.com/oauth/client.json','client_uri':'https://chatgpt.com/','redirect_uris':['https://chatgpt.com/connector_platform_oauth_redirect'],'token_endpoint_auth_method':'private_key_jwt','token_endpoint_auth_methods_supported':['none','private_key_jwt'],'grant_types':['authorization_code','refresh_token','urn:ietf:params:oauth:grant-type:jwt-bearer'],'response_types':['code'],'client_name':'ChatGPT','jwks_uri':'https://chatgpt.com/oauth/jwks.json'}
  class Response:
   status=200;content_length=None
   def __init__(self):self.content=self
   async def __aenter__(self):return self
   async def __aexit__(self,*args):pass
   async def iter_chunked(self,n):
    raw=json.dumps(document).encode();yield raw[:70];yield raw[70:]
  class HTTPSClient:
   async def __aenter__(self):return self
   async def __aexit__(self,*args):pass
   def get(self,url,**kw):
    assert url==document['client_id'];assert kw.get('allow_redirects')is False
    return Response()
  verifier=token();challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
  q={'client_id':document['client_id'],'redirect_uri':document['redirect_uris'][0],'response_type':'code','state':'chatgpt-direct-state','resource':self.service.auth.resource,'code_challenge':challenge,'code_challenge_method':'S256'}
  with patch('auth.ClientSession',return_value=HTTPSClient()):
   r=await self.client.get('/oauth/authorize',params=q,allow_redirects=False)
  self.assertEqual(r.status,302);self.assertIn(document['client_id'],self.service.auth.state['clients']);nonce=parse_qs(urlsplit(r.headers['Location']).query)['connect'][0]
  approved=await self.client.post('/oauth/approve',json={'request':nonce,'allow':True},headers=self.headers);self.assertEqual(approved.status,200)
  callback=parse_qs(urlsplit((await approved.json())['redirect']).query);self.assertEqual(callback['state'],['chatgpt-direct-state']);self.assertEqual(callback['iss'],['https://radio.example.com'])
  r=await self.client.post('/oauth/token',data={'grant_type':'authorization_code','client_id':document['client_id'],'redirect_uri':document['redirect_uris'][0],'resource':self.service.auth.resource,'code':callback['code'][0],'code_verifier':verifier});self.assertEqual(r.status,200)
  bearer=(await r.json())['access_token'];r=await self.client.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'tools/list'},headers={'Authorization':'Bearer '+bearer});self.assertEqual(len((await r.json())['result']['tools']),len(TOOLS))
  # Empty optional scope has the same configured default; foreign resource still rejected.
  r=await self.client.get('/oauth/authorize',params={**q,'scope':''},allow_redirects=False);self.assertEqual(r.status,302)
  r=await self.client.get('/oauth/authorize',params={**q,'resource':'https://other.example/mcp'},allow_redirects=False);self.assertEqual(r.status,400)
 async def test_cimd_transport_failure_is_explicit_and_not_client_registration(self):
  from unittest.mock import patch
  class BrokenClient:
   async def __aenter__(self):raise OSError('TLS trust bundle absent')
   async def __aexit__(self,*args):pass
  with patch('auth.ClientSession',return_value=BrokenClient()):
   r=await self.client.get('/oauth/authorize',params={'client_id':'https://chatgpt.com/oauth/client.json'},allow_redirects=False)
  self.assertEqual(r.status,502);self.assertIn('chatgpt_client_metadata_unavailable',await r.text());self.assertNotIn('https://chatgpt.com/oauth/client.json',self.service.auth.state['clients'])

if __name__=='__main__':unittest.main()
