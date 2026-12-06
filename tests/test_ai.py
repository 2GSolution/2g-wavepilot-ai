import asyncio,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Service
from ai_advisor import AIAdvisor
from scout import Scout

class AIAndCatalogues(unittest.IsolatedAsyncioTestCase):
 async def test_ready_cards_group_channels_and_do_not_depend_on_ai_tool_selection(self):
  import datetime
  from scout import UTC
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'https://radio.example.com',True,bootstrap=True);report=await service.scout.report();date=datetime.datetime.now(UTC);report['location_set']=True
   base={'name':'METEOR test','norad':57166,'mode':'RAW','bandwidth':48000,'starts_at':(date+datetime.timedelta(minutes=20)).isoformat(),'ends_at':(date+datetime.timedelta(minutes=30)).isoformat(),'status':'predicted','source':'test','requires_decoder':True}
   report['passes']=[dict(base,id='one',frequency=137900000),dict(base,id='two',frequency=137100000),dict(base,id='dup',frequency=137100000),dict(base,id='voice',name='ISS voice',mode='NFM',frequency=145800000,norad=25544)]
   report['broadcasts']=[{'id':'ground','name':'Scheduled voice','frequency':6120000,'mode':'AM','bandwidth':10000,'start_utc':'0000','end_utc':'2400','status':'scheduled','source':'test'}]
   context=AIAdvisor.context(service.radio,report,'طقس او استماع صوت خلال 3 ساعات');cards=AIAdvisor.opportunities(context,service.radio)
   self.assertEqual(context['prediction']['window_hours'],3);self.assertEqual(len(cards),3);self.assertEqual(len(cards[0]['channels']),2);self.assertFalse(cards[0]['channels'][0]['audio']);self.assertTrue(cards[1]['channels'][0]['audio'])
   for card in cards:
    for channel in card['channels']:
     for step in channel['record_steps']:service.validate_tool(step['name'],step['arguments'])
   self.assertEqual(cards[0]['channels'][0]['record_steps'][-1]['arguments']['kind'],'iq');self.assertEqual(cards[1]['channels'][0]['record_steps'][-1]['arguments']['kind'],'audio');self.assertFalse(service.radio.running)
   service.ai.configure({'api_key':'sk-test-'+('a'*50),'model':'gpt-6.2-sol','enabled':True})
   async def provider(*args):return {'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps({'summary':'Ranked opportunities','priority_ids':[cards[1]['id'],'invented-id'],'recommendations':[]})}]}]}
   service.ai.provider=provider;result=await service.ai.advise(service.radio,report,'طقس او استماع صوت خلال 3 ساعات','ar',service.validate_tool)
   self.assertEqual(result['opportunities'][0]['name'],'ISS voice');self.assertEqual(len(result['opportunities']),3);self.assertFalse(service.radio.running)
 async def test_satellite_question_selects_weather_after_first_fifteen_and_requested_window(self):
  import datetime
  from scout import UTC
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'https://radio.example.com',True,bootstrap=True);report=await service.scout.report();report['location_set']=True;report['settings']['timezone']='Europe/Istanbul';date=datetime.datetime.now(UTC)
   def entry(name,minutes,freq=137900000):return {'id':name+str(minutes),'name':name,'norad':57166 if 'METEOR'in name else 1,'frequency':freq,'mode':'RAW','starts_at':(date+datetime.timedelta(minutes=minutes)).isoformat(),'ends_at':(date+datetime.timedelta(minutes=minutes+10)).isoformat(),'status':'predicted'}
   report['passes']=[entry('Other satellite '+str(i),i)for i in range(20)]+[entry('METEOR-M2 3',60),entry('METEOR-M2 3',60),entry('METEOR-M2 4',180),entry('METEOR-M2 3',-3,137100000)]
   context=AIAdvisor.context(service.radio,report,'بدي أقمار طقس رح تيجي ع منطقتي خلال الساعتين القادمات')
   self.assertEqual(context['prediction']['window_hours'],2);self.assertEqual(context['prediction']['selected_unique_channels'],2);self.assertEqual(len(context['passes']),2);self.assertTrue(all('METEOR'in p['name']for p in context['passes']));self.assertTrue(context['passes'][0]['starts_local'].endswith('+03:00'));self.assertNotIn('latitude',json.dumps(context))
 async def test_ai_report_waits_for_prediction_instead_of_reporting_empty(self):
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'https://radio.example.com',True,bootstrap=True);scout=service.scout;scout.offline=False;scout.settings.update(latitude=1,longitude=2);scout.busy=True
   async def complete():
    await asyncio.sleep(.02);scout.busy=False;scout.updated='2026-12-05T00:00:00+00:00'
   scout.refresh_task=asyncio.create_task(complete());report=await scout.ready_report();self.assertTrue(scout.refresh_task.done());self.assertFalse(report['refreshing'])
 async def test_source_download_handles_multiple_network_chunks(self):
  from aiohttp import web
  from aiohttp.test_utils import TestServer
  async def source(request):
   response=web.StreamResponse(headers={'Content-Type':'application/json'});await response.prepare(request);await response.write(b'[{"first":1},');await asyncio.sleep(.02);await response.write(b'{"second":2}]');await response.write_eof();return response
  app=web.Application();app.router.add_get('/source',source);server=TestServer(app);await server.start_server()
  try:
   with tempfile.TemporaryDirectory()as folder:
    service=Service(folder,'https://radio.example.com',True,bootstrap=True);value=await service.scout.fetch('test',str(server.make_url('/source')));self.assertEqual(value,[{'first':1},{'second':2}])
  finally:await server.close()
 async def test_key_is_server_only_and_analysis_does_not_execute_actions_or_send_coordinates(self):
  with tempfile.TemporaryDirectory()as folder:
   service=Service(folder,'https://radio.example.com',True,bootstrap=True);key='sk-test-'+('a'*50);public=service.ai.configure({'api_key':key,'model':'gpt-5-mini','enabled':True});self.assertNotIn(key,json.dumps(public));self.assertEqual((Path(folder)/'ai-private.json').stat().st_mode&0o777,0o600)
   await service.scout.configure({'latitude':1,'longitude':2,'antenna':'synthetic test antenna'})
   answer={'summary':'Useful next steps','recommendations':[{'title':'Tune','detail':'Try the supplied channel','evidence':'current settings','confidence':'medium','tool':'radio_tune','arguments_json':'{"frequency":100100000,"mode":"NFM"}'},{'title':'Invalid tool','detail':'Not allowed','evidence':'none','confidence':'low','tool':'execute_shell','arguments_json':'{}'}]}
   captured={}
   async def provider(path,provided_key,payload):
    captured.update(path=path,payload=payload);self.assertEqual(provided_key,key);return {'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(answer)}]}],'usage':{'input_tokens':40,'output_tokens':50}}
   service.ai.provider=provider;before=service.radio.seq
   advice=await service.ai.advise(service.radio,await service.scout.report(),'What now?','en',service.validate_tool)
   self.assertEqual(service.radio.seq,before);self.assertFalse(advice['actions_executed']);self.assertEqual(advice['recommendations'][1]['tool'],'none');self.assertNotIn('latitude',captured['payload']['input']);self.assertNotIn('longitude',captured['payload']['input']);self.assertNotIn(key,json.dumps(captured['payload']));self.assertFalse(captured['payload']['store']);self.assertEqual(captured['path'],'responses')
   service.ai.configure({'clear_key':True});self.assertFalse(service.ai.status()['configured'])
 async def test_catalogue_site_parser_maps_only_real_coordinates(self):
  text='IV) Transmitter site codes.\n   AFS: Meyerton 26S35-28E08 except:\n        ct-Cape Town 33S41-18E42\n   AFG: k-Kabul 34N32-69E20\n   XXX: Location unknown\n'
  sites=Scout.parse_sites(text);self.assertAlmostEqual(sites[('AFS','')]['latitude'],-26-35/60);self.assertAlmostEqual(sites[('AFG','k')]['longitude'],69+20/60);self.assertNotIn(('XXX',''),sites)
  rows=Scout.parse_broadcasts('10000;0000-2400;;AFG;Example;E;Eu;k;1;;\n')
  self.assertEqual(rows[0]['site_code'],'k');self.assertEqual(rows[0]['status'],'scheduled');self.assertEqual(rows[0]['frequency'],10000000)

if __name__=='__main__':unittest.main()
