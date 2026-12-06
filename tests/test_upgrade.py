import asyncio,copy,datetime,json,sys,tempfile,unittest,wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import aiohttp
from aiohttp.test_utils import TestServer,TestClient
from server import Service,VIEWER_TOOLS
from auth import Auth,digest,password_hash,token
from engine import DEFAULT,Demod,Radio,upgrade_settings
from scout import Scout,UTC
import numpy as np

class Upgrade(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.temp=tempfile.TemporaryDirectory();self.s=Service(self.temp.name,'https://radio.example.com',True,bootstrap=True);self.server=TestServer(self.s.app());self.owner=TestClient(self.server);await self.owner.start_server();self.clients=[]
  password=next(x[10:]for x in (Path(self.temp.name)/'initial-access.txt').read_text().splitlines()if x.startswith('Password: '))
  r=await self.owner.post('/api/login',json={'username':'admin','password':password});self.identity=await r.json();self.h={'X-CSRF-Token':self.identity['csrf']}
 async def asyncTearDown(self):
  for c in self.clients:await c.close()
  await self.owner.close();self.temp.cleanup()
 async def command(self,name,a=None):
  r=await self.owner.post('/api/command',json={'name':name,'arguments':a or {}},headers=self.h);self.assertEqual(r.status,200,await r.text());return await r.json()
 async def add(self,name,role):
  r=await self.owner.post('/api/users',json={'username':name,'password':'test-viewer-password','role':role},headers=self.h);self.assertEqual(r.status,200,await r.text());u=await r.json();c=aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True));self.clients.append(c)
  r=await c.post(self.server.make_url('/api/login'),json={'username':name,'password':'test-viewer-password'});identity=await r.json();self.assertEqual(identity['role'],role);return u,c,{'X-CSRF-Token':identity['csrf']}
 async def oauth(self,c,h):
  import base64,hashlib
  from urllib.parse import urlsplit,parse_qs
  redirect='https://chatgpt.com/connector_platform_oauth_redirect';r=await c.post(self.server.make_url('/oauth/register'),json={'redirect_uris':[redirect]});cid=(await r.json())['client_id'];verifier=token();challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
  r=await c.get(self.server.make_url('/oauth/authorize'),params={'client_id':cid,'redirect_uri':redirect,'response_type':'code','scope':'sdr','resource':self.s.auth.resource,'state':'role-test','code_challenge_method':'S256','code_challenge':challenge},allow_redirects=False);self.assertEqual(r.status,302);nonce=parse_qs(urlsplit(r.headers['Location']).query)['connect'][0]
  r=await c.post(self.server.make_url('/oauth/approve'),json={'request':nonce,'allow':True},headers=h);self.assertEqual(r.status,200);code=parse_qs(urlsplit((await r.json())['redirect']).query)['code'][0]
  r=await c.post(self.server.make_url('/oauth/token'),data={'grant_type':'authorization_code','client_id':cid,'code':code,'code_verifier':verifier,'redirect_uri':redirect,'resource':self.s.auth.resource});self.assertEqual(r.status,200);return await r.json()
 async def test_viewer_api_mcp_files_and_live_stream_cannot_mutate(self):
  u,c,h=await self.add('listener','viewer');revision=self.s.radio.seq
  for name,args in [('radio_tune',{'frequency':100100000}),('radio_configure',{'settings':{'gain':0}}),('radio_start',{}),('radio_stop',{}),('frequency_save',{'name':'Forbidden'}),('station_save',{'settings':{'latitude':1,'longitude':1}}),('recording_start',{'kind':'iq'})]:
   r=await c.post(self.server.make_url('/api/command'),json={'name':name,'arguments':args},headers=h);self.assertEqual(r.status,403,name)
  for path in ['/api/users','/api/push/public-key']:
   r=await c.get(self.server.make_url(path));self.assertEqual(r.status,403)
  self.assertEqual(self.s.radio.seq,revision)
  grant=await self.oauth(c,h);self.assertEqual(grant['scope'],'sdr');self.assertEqual(self.s.auth.identity(grant['access_token'])['role'],'viewer');bearer={'Authorization':'Bearer '+grant['access_token']}
  r=await c.post(self.server.make_url('/mcp'),json={'jsonrpc':'2.0','id':1,'method':'tools/list'},headers=bearer);self.assertEqual({x['name']for x in (await r.json())['result']['tools']},VIEWER_TOOLS)
  r=await c.post(self.server.make_url('/mcp'),json={'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'radio_tune','arguments':{'frequency':100200000}}},headers=bearer);self.assertEqual(r.status,403)
  ws=await c.ws_connect(self.server.make_url('/ws'));self.assertEqual((await ws.receive_json())['type'],'state');await self.s.publish(b'\x00\x01'*100);self.assertEqual((await ws.receive()).type,aiohttp.WSMsgType.BINARY)
  directory=self.s.radio.record_dir
  with wave.open(str(directory/'test.wav'),'wb')as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000);f.writeframes(bytes(200))
  meta={'id':'capture','kind':'audio','filename':'test.wav','started':'2026-01-01T00:00:00+00:00','status':'completed','settings':self.s.radio.state,'bytes':244};(directory/'capture.json').write_text(json.dumps(meta));link=self.s.download_link(meta)
  from urllib.parse import urlsplit
  r=await c.get(self.server.make_url(urlsplit(link).path+'?'+urlsplit(link).query));self.assertEqual(r.status,403)
  await self.owner.post('/api/users',json={'id':u['id'],'username':'listener','role':'full','enabled':True},headers=self.h)
  self.assertEqual((await ws.receive(timeout=2)).type,aiohttp.WSMsgType.CLOSE);self.assertIsNone(self.s.auth.identity(grant['access_token']))
  r=await c.post(self.server.make_url('/oauth/token'),data={'grant_type':'refresh_token','client_id':self.s.auth.state['grants'].get('unused',''),'refresh_token':grant['refresh_token'],'resource':self.s.auth.resource});self.assertEqual(r.status,400)
 async def test_full_user_management_and_owner_protection(self):
  u,c,h=await self.add('operator','full');r=await c.get(self.server.make_url('/api/users'));self.assertEqual(r.status,200)
  r=await c.post(self.server.make_url('/api/users'),json={'username':'another-listener','password':'new-viewer-password','role':'viewer'},headers=h);self.assertEqual(r.status,200)
  r=await c.post(self.server.make_url('/api/users'),json={'action':'delete','id':'owner'},headers=h);self.assertEqual(r.status,400)
  r=await c.post(self.server.make_url('/api/users'),json={'id':'owner','username':'admin','role':'viewer','enabled':False},headers=h);self.assertEqual(r.status,400)
  r=await self.owner.post('/api/users',json={'id':u['id'],'username':'operator','role':'viewer','enabled':True},headers=self.h);self.assertEqual(r.status,200)
  r=await c.get(self.server.make_url('/api/session'));self.assertFalse((await r.json())['authenticated'])
  r=await self.owner.get('/api/session');self.assertTrue((await r.json())['authenticated'])
 async def test_complete_presets_roundtrip_including_asymmetric_filters_and_all_vfos(self):
  settings=copy.deepcopy(self.s.radio.state);settings.update(center_frequency=150000000,sample_rate=2400000,gain=40.2,ppm=12,bias_tee=True,dc_block=False,iq_balance=True)
  main=settings['channels'][0];main.update(frequency=150050000,mode='NFM',bandwidth=12500,filter_low=-3000,filter_high=9500,squelch_enabled=False,squelch=-33,volume=.35,noise_reduction=True)
  second=copy.deepcopy(main);second.update(id='second',name='SSB',frequency=150150000,mode='USB',bandwidth=3000,filter_low=0,filter_high=3000);settings['channels'].append(second);settings['display'].update(zoom=4,minimum=-90,maximum=-15,speed=4,palette='fire',step=12500)
  await self.command('radio_configure',{'settings':settings});saved=await self.command('frequency_save',{'name':'Complete','group':'Tests'});self.assertEqual(saved['profile'],settings)
  await self.command('radio_configure',{'settings':{'gain':0,'channel':{'id':'vfo1','bandwidth':10000,'squelch_enabled':True},'display':{'zoom':1}}});await self.command('frequency_recall',{'id':saved['id'],'start':False});self.assertEqual(self.s.radio.state,settings)
  exported=await self.command('frequency_export');await self.command('frequency_import',{'data':exported});self.assertEqual(self.s.manager['bookmarks'][-1]['profile'],settings)
  bad=copy.deepcopy(exported);bad['bookmarks'].append({'name':'Bad','frequency':100000000,'mode':'NFM','bandwidth':12500,'profile':{'channels':[]}});before=copy.deepcopy(self.s.manager)
  r=await self.owner.post('/api/command',json={'name':'frequency_import','arguments':{'data':bad}},headers=self.h);self.assertEqual(r.status,400);self.assertEqual(self.s.manager,before)
 async def test_location_save_clear_and_alert_once(self):
  # Synthetic coordinates exist only in this temporary test data directory.
  await self.command('station_save',{'settings':{'latitude':10,'longitude':20,'antenna':'Test','timezone':'UTC'}});self.assertTrue((await self.command('scout_get'))['location_set'])
  alert=await self.command('scout_alert_save',{'alert':{'kind':'time','at':(datetime.datetime.now(UTC)+datetime.timedelta(seconds=1)).isoformat(),'requires_location':True}});await self.command('station_save',{'settings':{'clear_location':True}})
  self.assertFalse((await self.command('scout_get'))['location_set']);self.assertEqual(self.s.scout.state['alerts'][0]['status'],'site_removed')
  await self.s.scout.save_alert({'kind':'time','at':(datetime.datetime.now(UTC)-datetime.timedelta(seconds=1)).isoformat(),'label':'Test once'});await self.s.scout.tick();await self.s.scout.tick();self.assertEqual(len(self.s.scout.state['notifications']),1)
  with self.assertRaises(ValueError):self.s.scout.subscribe({'endpoint':'http://127.0.0.1/private','keys':{'auth':'a','p256dh':'b'}},'owner')

class MigrationAndFilters(unittest.TestCase):
 def test_orbit_prediction_uses_site_and_returns_ordered_pass_events(self):
  # Public documentation OMM example, evaluated at its epoch with a synthetic site.
  row={'OBJECT_NAME':'ISS example','OBJECT_ID':'1998-067A','EPOCH':'2024-05-06T19:53:04.999776','MEAN_MOTION':15.50957674,'ECCENTRICITY':.000358,'INCLINATION':51.6393,'RA_OF_ASC_NODE':160.4574,'ARG_OF_PERICENTER':140.6673,'MEAN_ANOMALY':205.725,'EPHEMERIS_TYPE':0,'CLASSIFICATION_TYPE':'U','NORAD_CAT_ID':25544,'ELEMENT_SET_NO':999,'REV_AT_EPOCH':45212,'BSTAR':.0002731,'MEAN_MOTION_DOT':.00015698,'MEAN_MOTION_DDOT':0}
  tx={'norad_cat_id':25544,'uuid':'test','downlink_low':145800000,'alive':True,'status':'active','mode':'FM','updated':'2024-05-06'}
  site={'latitude':40,'longitude':29,'altitude':0,'minimum_elevation':10}
  passes=Scout.predict([row],[tx],site,datetime.datetime(2024,5,6,20,tzinfo=UTC));self.assertTrue(passes)
  from skyfield.api import EarthSatellite,load
  from sgp4.exporter import export_tle
  line1,line2=export_tle(EarthSatellite.from_omm(load.timescale(builtin=True),row).model)
  fallback=Scout.predict([{'norad_cat_id':25544,'tle0':'0 ISS example','tle1':line1,'tle2':line2}],[tx],site,datetime.datetime(2024,5,6,20,tzinfo=UTC))
  self.assertTrue(fallback);self.assertEqual(fallback[0]['name'],'ISS example');self.assertIn('SatNOGS DB TLE',fallback[0]['source']);self.assertEqual(len(passes),len(fallback))
  for p in passes:
   self.assertLessEqual(p['starts_at'],p['peaks_at']);self.assertLessEqual(p['peaks_at'],p['ends_at']);self.assertGreaterEqual(p['max_elevation'],9.9);self.assertEqual(p['status'],'predicted');self.assertEqual(p['mode'],'NFM')
 def test_legacy_owner_sessions_and_grants_are_preserved(self):
  with tempfile.TemporaryDirectory()as folder:
   salt=token();version=token();session_token=token();access=token();state={'username':'existing-owner','salt':salt,'password_hash':password_hash('existing-password',salt),'version':version,'clients':{},'grants':{digest(access):{'kind':'access','until':9999999999,'version':version,'resource':'https://radio.example.com/mcp'}},'sessions':{digest(session_token):{'csrf':'csrf','version':version,'until':9999999999}}};Path(folder,'auth.json').write_text(json.dumps(state));auth=Auth(folder,'https://radio.example.com',True)
   self.assertEqual(auth.state['users']['owner']['password_hash'],state['password_hash']);self.assertEqual(auth.identity(access)['role'],'full')
   class Request: cookies={'rtl_session':session_token};headers={}
   self.assertEqual(auth.session(Request())['username'],'existing-owner')
 def test_filter_edges_change_actual_passband_and_squelch_off(self):
  rate=1536000;t=np.arange(131072)/rate;c=copy.deepcopy(DEFAULT['channels'][0]);c.update(mode='USB',bandwidth=3000,filter_low=0,filter_high=3000,frequency=100000000,volume=1,audio_agc=False,squelch_enabled=False,squelch=0)
  wanted=.4*np.exp(2j*np.pi*1000*t);rejected=.4*np.exp(-2j*np.pi*6000*t)
  a,_=Demod(c,rate).run(wanted,100000000);b,_=Demod(c,rate).run(rejected,100000000);self.assertGreater(np.std(a[500:]),np.std(b[500:])*20)
  c['squelch_enabled']=True;silent,_=Demod(c,rate).run(wanted,100000000);self.assertEqual(np.max(np.abs(silent)),0)

if __name__=='__main__':unittest.main()
