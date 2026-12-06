"""RTL MCP owner dashboard and stateless Streamable HTTP MCP endpoint."""
import asyncio, copy, csv, hashlib, hmac, io, json, math, os, re, secrets, shutil, time
from pathlib import Path
from aiohttp import web, WSMsgType
from auth import Auth, digest, token
from engine import Radio, DEFAULT, MODES, utc, filter_edges, upgrade_settings
from scout import Scout
from ai_advisor import AIAdvisor

os.umask(0o077)
ROOT=Path(__file__).parent
SCHEMA={'type':'object','properties':{},'additionalProperties':False}
def schema(properties=None,required=None):return {'type':'object','properties':properties or {},'required':required or [],'additionalProperties':False}
def num(description):return {'type':'number','description':description}
def string(description):return {'type':'string','description':description}
def boolean(description):return {'type':'boolean','description':description}
TOOLS=[]
def tool(name,description,properties=None,required=None,read=False,destructive=False):
 TOOLS.append({'name':name,'description':description,'inputSchema':schema(properties,required),'annotations':{'readOnlyHint':read,'destructiveHint':destructive,'idempotentHint':read or name in ['radio_configure','radio_tune','radio_stop'],'openWorldHint':False}})
tool('radio_status','Read the actual shared radio state, VFOs, meters, recordings, storage and capabilities. Frequency Hz, sample rate samples/sec, levels relative dBFS.',read=True)
tool('radio_start','Start the shared RTL receiver used by the open dashboard. SDR++ must release its exclusive source first.')
tool('radio_stop','Stop reception and finalize active recordings.')
tool('radio_tune','Tune the shared main VFO and hardware. The open dashboard updates and plays this same channel.',{'frequency':num('Frequency in Hz'),'mode':{'type':'string','enum':MODES},'bandwidth':num('Filter bandwidth in Hz')},['frequency'])
tool('radio_configure','Apply validated hardware or DSP settings. Use radio_status to discover settings: center_frequency, sample_rate, gain, tuner_agc, rtl_agc, ppm, bias_tee, direct_sampling, offset_tuning, dc_block, iq_balance, fft_size, fft_average. channel object updates a VFO by id; channels replaces all VFOs.',{'settings':{'type':'object','additionalProperties':True}},['settings'])
tool('vfo_add','Add a simultaneously demodulated VFO within the sampled bandwidth.',{'frequency':num('Hz'),'mode':{'type':'string','enum':MODES},'bandwidth':num('Hz'),'name':string('Label')},['frequency','mode'])
tool('vfo_remove','Remove an additional VFO. Keep the main VFO.',{'id':string('VFO id')},['id'],destructive=True)
tool('spectrum_get','Get the latest actual FFT spectrum, center frequency, span and signal meters. Start radio first.',read=True)
tool('spectrum_peaks','Find peaks above a relative dBFS threshold in the sampled spectrum.',{'threshold':num('dBFS, default -65')},read=True)
tool('scan_start','Scan a list of frequencies, or start/end/step Hz. Changes the same radio heard in the dashboard; requires captures stopped.',{'frequencies':{'type':'array','items':{'type':'number'}},'start':num('Hz'),'end':num('Hz'),'step':num('Hz'),'dwell':num('Seconds per frequency, .2–60'),'threshold':num('dBFS hit threshold')})
tool('scan_stop','Stop the active scan and keep current tuning.')
tool('scan_status','Read scan progress and detected frequencies.',read=True)
tool('recording_start','Record server-side audio WAV (mono PCM 48 kHz) or full source baseband IQ cu8 plus SigMF metadata. duration=0 continues until stopped. Continues when browser closes.',{'kind':{'type':'string','enum':['audio','iq']},'duration':num('Seconds, 0 means until stopped'),'channel_id':string('Audio VFO id, default vfo1')},['kind'])
tool('recording_stop','Finalize a recording and return its download links.',{'id':string('Recording id')},['id'])
tool('recordings_list','List server recordings with metadata and protected time-limited download links.',read=True)
tool('recording_delete','Permanently delete a completed recording and its metadata.',{'id':string('Recording id')},['id'],destructive=True)
tool('recording_metadata','Get capture settings, duration, size, status and download link.',{'id':string('Recording id')},['id'],read=True)
tool('playback_start','Replay a saved baseband IQ capture through the same spectrum, VFOs and live audio. The physical receiver is released.',{'id':string('Finalized IQ recording id'),'seconds':num('Start offset seconds, default 0'),'loop':boolean('Repeat the file')},['id'])
tool('playback_seek','Seek within the current IQ replay.',{'seconds':num('Position in seconds')},['seconds'])
tool('playback_stop','Close IQ replay and restore the previous live receiver settings.')
tool('frequency_manager_get','Read saved SDR++ style frequency groups and bookmarks.',read=True)
tool('frequency_save','Save a complete receiver preset: hardware, all VFOs/DSP, filter edges and display settings. Omitting frequency saves actual current tuning.',{'name':string('Bookmark name'),'group':string('Group name'),'frequency':num('Hz'),'mode':{'type':'string','enum':MODES},'bandwidth':num('Hz'),'id':string('Existing bookmark id to update'),'settings':{'type':'object','additionalProperties':True},'save_current':boolean('Capture current complete setup; default true for new presets')},['name'])
tool('frequency_recall','Recall a bookmark into the shared live radio.',{'id':string('Bookmark id'),'start':boolean('Also start reception, default true')},['id'])
tool('frequency_delete','Delete a saved bookmark.',{'id':string('Bookmark id')},['id'],destructive=True)
tool('frequency_group_save','Create a group or rename an existing group.',{'name':string('New group name'),'previous_name':string('Old name when renaming')},['name'])
tool('frequency_group_delete','Delete a group and its bookmarks.',{'name':string('Group name')},['name'],destructive=True)
tool('frequency_import','Merge a frequency manager export or SDR++ frequency manager JSON. Existing bookmarks are preserved.',{'data':{'type':'object','additionalProperties':True}},['data'])
tool('frequency_export','Export frequency groups and bookmarks in our format and compatible SDR++ JSON.',read=True)
tool('system_status','Read CM4 CPU load, available RAM, temperature and disk space.',read=True)
tool('activity_get','Read recent actions and their origin (dashboard/MCP/timer/system).',read=True)
tool('capabilities_get','List implemented controls and hardware limits; do not invent unsupported decoders or successful reception.',read=True)

tool('profile_get','Read the connected user identity and effective role.',read=True)
tool('scout_get','Read actionable receiver advice, predicted satellite passes and scheduled broadcasts. Status labels distinguish predictions/catalog/signal detection.',read=True)
tool('scout_refresh','Refresh approved orbital/transmitter/broadcast sources and recalculate station recommendations.')
tool('station_get','Read saved receiver-site and antenna settings. This is the antenna location, not a remote browser location.',read=True)
tool('station_save','Set or clear the receiver site explicitly.',{'settings':{'type':'object','additionalProperties':True}},['settings'])
tool('scout_alert_save','Create or remove an alert for a satellite pass or frequency. Does not retune the receiver automatically.',{'alert':{'type':'object','additionalProperties':True}},['alert'])
tool('scout_alerts','Read alerts and notifications.',read=True)
tool('scout_schedule_recording','Schedule a future receiver capture with explicit tune and duration. It will use the shared radio.',{'job':{'type':'object','additionalProperties':True}},['job'])
tool('scout_ai_status','Read OpenAI advisor configuration status without exposing its credential.',read=True)
tool('scout_ai_analyze','Return ready-to-use reception opportunities, validated tune/listen/record plans and concise analysis from the configured OpenAI model. Sends receiver state and public opportunities, not exact coordinates or credentials. Does not execute its proposed radio actions.',{'question':string('Question about listening or setup'),'language':{'type':'string','enum':['ar','en']}})
next(x for x in TOOLS if x['name']=='scout_ai_analyze')['annotations']['openWorldHint']=True
VIEWER_TOOLS={'radio_status','spectrum_get','spectrum_peaks','capabilities_get','profile_get'}

class Service:
 def __init__(self,data,origin,development=False,bootstrap=False,offline=None):
  self.data=Path(data);self.data.mkdir(parents=True,exist_ok=True);self.origin=origin;self.demo=False;self.auth=Auth(self.data,origin,development,bootstrap=bootstrap);self.subscribers=set();self.sockets={};self.radio=Radio(self.data,self.publish);self.scout=Scout(self.data,self.radio,self.publish,offline=development if offline is None else offline,origin=origin);self.scout.user_provider=self.auth.user;self.ai=AIAdvisor(self.data)
  self.manager_path=self.data/'frequencies.json';self.manager=json.loads(self.manager_path.read_text()) if self.manager_path.exists() else {'groups':['Favorites'],'bookmarks':[]}
 def save_manager(self):
  tmp=self.manager_path.with_suffix('.tmp');tmp.write_text(json.dumps(self.manager,ensure_ascii=False));tmp.replace(self.manager_path)
 async def publish(self,value):
  if isinstance(value,dict)and value.get('type')=='state':value={**value,'state':{**value['state'],'demo':self.demo,'showcase':getattr(self,'showcase',False)}}
  for q in list(self.subscribers):
   if q.full():
    try:q.get_nowait()
    except asyncio.QueueEmpty:pass
   q.put_nowait(value)
 def download_link(self,m,metadata=False,user_id='owner'):
  expiry=int(time.time())+900;name=m['filename']+('.sigmf-meta' if metadata else '');user=self.auth.user(user_id);message=f'{name}|{expiry}|{user_id}|{user["version"]}';signature=hmac.new(self.auth.state['password_hash'].encode(),message.encode(),hashlib.sha256).hexdigest()
  from urllib.parse import quote
  return self.origin+'/files/'+quote(name)+'?uid='+user_id+'&expires='+str(expiry)+'&signature='+signature
 def records(self,user_id='owner'):
  result=self.radio.list_recordings()
  for m in result:
   if m['status']!='recording':
    m['download_url']=self.download_link(m,user_id=user_id)
    if m['kind']=='iq':m['sigmf_url']=self.download_link(m,True,user_id)
  return result
 def export(self,group=None):
  lists={}
  for group in self.manager['groups']:
   lists[group]={'showOnWaterfall':True,'bookmarks':{b['name']:{'frequency':b['frequency'],'bandwidth':b['bandwidth'],'mode':{'NFM':0,'WFM':1,'AM':2,'DSB':3,'USB':4,'CW':5,'LSB':6,'RAW':7}.get(b['mode'],0)} for b in self.manager['bookmarks'] if b['group']==group}}
  flat={}
  for g,collection in lists.items():
   for label,b in collection['bookmarks'].items():flat[label if label not in flat else g+' / '+label]=b
  return {'format':'rtlmcp-frequency-manager','version':1,**copy.deepcopy(self.manager),'sdrpp':{'lists':lists,'selectedList':self.manager['groups'][0] if self.manager['groups']else '', 'bookmarkDisplayMode':1},'sdrpp_bookmarks':{'bookmarks':flat}}
 def authorize_tool(self,name,identity):
  if identity and identity.get('role')=='viewer'and name not in VIEWER_TOOLS:raise web.HTTPForbidden(text='viewer_read_only')
 def view_status(self,identity):
  value={**self.radio.status(),'demo':self.demo,'showcase':getattr(self,'showcase',False)}
  if identity and identity.get('role')=='viewer':value.update(recordings=[],storage={},scan=None)
  return value
 async def command(self,name,a,actor,identity=None):
  self.authorize_tool(name,identity)
  uid=identity.get('user_id','owner')if identity else 'owner'
  r=self.radio
  if name=='profile_get':
   u=self.auth.user(uid);return {'id':uid,'username':u['username'],'role':identity.get('role',u['role'])if identity else u['role']}
  if name=='scout_ai_status':return self.ai.status()
  if name=='scout_ai_analyze':
   report=await self.scout.ready_report()
   if self.demo:
    context=AIAdvisor.context(r,report,a.get('question',''));return {'summary':'Demo scenario only: generated RF and fictional pass times. No OpenAI API request was made. Add your own account and key in normal mode to use the AI advisor.','opportunities':AIAdvisor.opportunities(context,r),'window':context['prediction'],'recommendations':[],'at':time.time(),'model':'Local demo · no API request','usage':{},'actions_executed':False,'precise_coordinates_sent':False}
   return await self.ai.advise(r,report,a.get('question',''),a.get('language','en'),self.validate_tool)
  if name=='station_get':return self.scout.settings
  if name=='station_save':return await self.scout.configure(a['settings'])
  if name=='scout_get':return await self.scout.report()
  if name=='scout_refresh':return await self.scout.refresh()
  if name=='scout_alerts':return self.scout.alert_state()
  if name=='scout_alert_save':return await self.scout.save_alert({**a['alert'],'user_id':uid})
  if name=='scout_schedule_recording':return await self.scout.save_job({**a['job'],'user_id':uid})
  if name=='radio_status':return self.view_status(identity)
  if name=='radio_start':return await r.start(actor)
  if name=='radio_stop':return await r.stop(actor)
  if name=='radio_tune':return await r.tune(a['frequency'],a.get('mode'),a.get('bandwidth'),actor)
  if name=='radio_configure':return await r.configure(a['settings'],actor)
  if name=='vfo_add':
   channels=copy.deepcopy(r.state['channels']);c=copy.deepcopy(DEFAULT['channels'][0]);c.update(id=token()[:10],name=a.get('name','VFO '+str(len(channels)+1)),frequency=a['frequency'],mode=a['mode'],bandwidth=a.get('bandwidth',12500));c['filter_low'],c['filter_high']=filter_edges(c['mode'],c['bandwidth']);channels.append(c);return await r.configure({'channels':channels},actor)
  if name=='vfo_remove':
   if a['id']=='vfo1':raise ValueError('The main VFO cannot be removed')
   if any(x['meta']['channel_id']==a['id'] for x in r.recordings.values()):raise ValueError('Stop VFO recording first')
   return await r.configure({'channels':[c for c in r.state['channels'] if c['id']!=a['id']]},actor)
  if name=='spectrum_get':
   if r.last_fft is None:raise ValueError('No spectrum yet; start reception')
   return {k:v for k,v in r.last_fft.items()if not(identity and identity['role']=='viewer'and k=='captures')}
  if name=='spectrum_peaks':
   if r.last_fft is None:raise ValueError('No spectrum yet')
   s=r.last_fft;v=s['bins'];n=len(v);threshold=a.get('threshold',-65)
   peaks=[{'frequency':s['center_frequency']+(i/n-.5)*s['sample_rate'],'level':v[i]} for i in range(1,n-1) if v[i]>=threshold and v[i]>v[i-1] and v[i]>v[i+1]]
   return {'peaks':sorted(peaks,key=lambda x:x['level'],reverse=True),'unit':'dBFS'}
  if name=='scan_start':
   f=a.get('frequencies')
   if f is None:
    start,end,step=a['start'],a['end'],a['step']
    if step<1 or end<start:raise ValueError('Invalid scan range; step is positive Hz')
    f=range(round(start),round(end)+1,round(step))
   return await r.scan(f,a.get('dwell',1),a.get('threshold',-60),actor)
  if name=='scan_stop':
   if r.scan_task:r.scan_task.cancel();r.scan_task=None
   if r.scan_state:r.scan_state['running']=False
   await r.notify(actor,'scan_stopped');return r.scan_state
  if name=='scan_status':return r.scan_state or {'running':False}
  if name=='recording_start':return await r.record(a['kind'],a.get('duration',0),a.get('channel_id','vfo1'),actor)
  if name=='recording_stop':
   m=await r.stop_recording(a['id'],actor);return next(x for x in self.records(uid) if x['id']==m['id'])
  if name=='recordings_list':return self.records(uid)
  if name=='playback_start':
   m=next((x for x in self.records() if x['id']==a['id']),None)
   if not m:raise ValueError('Recording not found')
   return await r.start_playback(m,a.get('seconds',0),a.get('loop',False),actor)
  if name=='playback_seek':return await r.seek_playback(a['seconds'],actor)
  if name=='playback_stop':return await r.end_playback(actor)
  if name in ['recording_delete','recording_metadata']:
   m=next((x for x in self.records() if x['id']==a['id']),None)
   if not m:raise ValueError('Recording not found')
   if name=='recording_metadata':return m
   if r.playback and r.playback['recording_id']==m['id']:raise ValueError('Close IQ replay before deleting its source')
   if m['id']in r.recordings:raise ValueError('Stop recording first')
   for filename in [m['filename'],m['filename']+'.sigmf-meta',m['id']+'.json']:(r.record_dir/filename).unlink(missing_ok=True)
   await r.notify(actor,'recording_deleted');return {'deleted':a['id']}
  if name in ['frequency_manager_get','frequency_export']:return self.export()
  if name=='frequency_save':
   c=r.state['channels'][0];name=a['name'].strip();group=a.get('group','Favorites').strip()
   if not name or len(name)>120 or not group or len(group)>120:raise ValueError('Invalid bookmark/group name')
   previous=next((x for x in self.manager['bookmarks']if x['id']==a.get('id')),None)
   base=a.get('settings')or (previous.get('profile')if previous and not a.get('save_current',False)else None)or r.state
   profile=upgrade_settings(base);channel=profile['channels'][0];frequency=a.get('frequency',channel['frequency']);delta=frequency-channel['frequency']
   profile['center_frequency']+=delta
   for x in profile['channels']:x['frequency']+=delta
   if a.get('mode',channel['mode'])!=channel['mode']or a.get('bandwidth',channel['bandwidth'])!=channel['bandwidth']:
    channel.update(mode=a.get('mode',channel['mode']),bandwidth=a.get('bandwidth',channel['bandwidth']));channel['filter_low'],channel['filter_high']=filter_edges(channel['mode'],channel['bandwidth'])
   Radio.validate(profile)
   b={'id':a.get('id')or token()[:16],'name':name,'group':group,'frequency':frequency,'mode':channel['mode'],'bandwidth':channel['bandwidth'],'profile':profile,'preset_version':2,'settings':{k:profile[k]for k in ['gain','ppm','tuner_agc','rtl_agc']}}
   self.manager['bookmarks']=[x for x in self.manager['bookmarks'] if x['id']!=b['id']];self.manager['bookmarks'].append(b)
   if group not in self.manager['groups']:self.manager['groups'].append(group)
   self.save_manager();await r.notify(actor,'frequency_saved');return b
  if name=='frequency_recall':
   b=next((x for x in self.manager['bookmarks'] if x['id']==a['id']),None)
   if not b:raise ValueError('Bookmark not found')
   if b.get('profile'):await r.configure(upgrade_settings(b['profile']),actor)
   else:
    await r.tune(b['frequency'],b['mode'],b['bandwidth'],actor)
    if b.get('settings'):await r.configure(b['settings'],actor)
   if a.get('start',True):await r.start(actor)
   return r.status()
  if name=='frequency_delete':self.manager['bookmarks']=[x for x in self.manager['bookmarks'] if x['id']!=a['id']]
  elif name=='frequency_group_save':
   name=a['name'].strip()
   if not name or len(name)>120:raise ValueError('Invalid group name')
   old=a.get('previous_name')
   if old:
    self.manager['groups']=[x for x in self.manager['groups'] if x!=old]
    for b in self.manager['bookmarks']:
     if b['group']==old:b['group']=name
   if name not in self.manager['groups']:self.manager['groups'].append(name)
  elif name=='frequency_group_delete':self.manager['groups']=[g for g in self.manager['groups'] if g!=a['name']];self.manager['bookmarks']=[b for b in self.manager['bookmarks'] if b['group']!=a['name']]
  elif name=='frequency_import':
   data=a['data'];items=[]
   if isinstance(data.get('bookmarks'),list):items=data['bookmarks']
   else:
    data=data.get('sdrpp',data)
    if isinstance(data.get('bookmarks'),dict):data={'lists':{'Imported':data}}
    for group,collection in data.get('lists',{}).items():
     for label,b in collection.get('bookmarks',collection).items():items.append({'name':label,'group':group,'frequency':b.get('frequency'),'bandwidth':b.get('bandwidth',12500),'mode':{0:'NFM',1:'WFM',2:'AM',3:'DSB',4:'USB',5:'CW',6:'LSB',7:'RAW'}.get(b.get('mode'),'NFM')})
   # Validate everything before saving any changes.
   if not items:raise ValueError('No supported frequency bookmarks in file')
   for b in items:
    if not isinstance(b.get('name'),str)or not b['name'].strip()or len(b['name'])>120 or not isinstance(b.get('group','Imported'),str)or not b.get('group','Imported').strip()or len(b.get('group','Imported'))>120 or not isinstance(b.get('frequency'),(int,float)) or not math.isfinite(b['frequency']) or not 500000<=b['frequency']<=1766000000 or b.get('mode','NFM')not in MODES or not 100<=b.get('bandwidth',12500)<=300000:raise ValueError('Invalid imported bookmark')
    if b.get('profile'):Radio.validate(upgrade_settings(b['profile']))
   for b in items:
    args={k:v for k,v in b.items()if k in ['name','group','frequency','mode','bandwidth']}
    if b.get('profile'):args['settings']=upgrade_settings(b['profile']);Radio.validate(args['settings'])
    await self.command('frequency_save',args,actor,identity)
   return {'imported':len(items),'manager':self.export()}
  elif name=='system_status':
   mem={}
   try:
    for line in Path('/proc/meminfo').read_text().splitlines():
     k,rest=line.split(':');mem[k]=int(rest.split()[0])*1024
   except OSError:pass
   try:temperature=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
   except OSError:temperature=None
   load=os.getloadavg()if callable(getattr(os,'getloadavg',None))else None
   return {'cpu_cores':os.cpu_count(),'load_average':load,'memory_total':mem.get('MemTotal'),'memory_available':mem.get('MemAvailable'),'swap_used':mem.get('SwapTotal',0)-mem.get('SwapFree',0),'temperature_c':temperature,'storage':r.status()['storage'],'cpu_memory_limits':'none configured by WavePilot AI'}
  elif name=='activity_get':return r.events
  elif name=='capabilities_get':return {'radio':r.status()['capabilities'],'role':identity.get('role','full')if identity else 'full','tools':[x for x in TOOLS if not identity or identity['role']=='full'or x['name']in VIEWER_TOOLS],'notes':['WFM is mono; stereo/RDS and external digital decoders are not yet implemented.','RTL-SDR is a receiver; RF transmission is not supported by the hardware.','Gain and meter readings cannot prove successful reception of a requested station.','RTL-TCP source is exclusive: release SDR++ before starting the dashboard receiver.']}
  else:raise ValueError('Unknown tool')
  self.save_manager();await r.notify(actor,name);return self.export()
 async def api(self,request):
  route=request.match_info['route']
  if route=='setup'and request.method=='POST':return await self.auth.setup(request)
  if route=='demo/session'and self.demo and request.method=='POST':
   if not self.auth.origin_ok(request):raise web.HTTPForbidden()
   key=token();u=self.auth.user('owner');s={'csrf':token(),'user_id':'owner','version':u['version'],'until':time.time()+86400};self.auth.sessions[digest(key)]=s;self.auth.state['sessions']=self.auth.sessions;self.auth.save();response=web.json_response(self.auth.describe(s));response.set_cookie('rtl_session',key,httponly=True,samesite='Lax',path='/');return response
  if route=='login' and request.method=='POST':return await self.auth.login(request)
  if route=='session':
   try:s=self.auth.session(request);return web.json_response(self.auth.describe(s))
   except web.HTTPUnauthorized:return web.json_response({'authenticated':False,'setup_required':self.auth.setup_required,'demo':self.demo})
  identity=self.auth.session(request,request.method!='GET')
  if route=='source':
   if identity['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
   if request.method=='GET':return web.json_response({'demo':self.demo,'host':getattr(self.radio,'source_host',os.getenv('RTL_HOST','127.0.0.1')),'port':getattr(self.radio,'source_port',int(os.getenv('RTL_PORT','1234'))),'origin':self.origin})
   if self.demo:raise web.HTTPForbidden(text='Demo mode cannot connect to physical receivers.')
   if self.radio.running:raise web.HTTPConflict(text='Stop reception before changing the source.')
   b=await request.json();host=b.get('host','');port=b.get('port')
   if not isinstance(host,str)or not re.fullmatch(r'[A-Za-z0-9.:_-]{1,253}',host)or not isinstance(port,int)or isinstance(port,bool)or not 1<=port<=65535:raise web.HTTPBadRequest(text='Enter a valid receiver hostname and port.')
   self.radio.source_host=host;self.radio.source_port=port;p=self.data/'source.json';p.write_text(json.dumps({'host':host,'port':port}));p.chmod(0o600);return web.json_response({'ok':True})
  if route.startswith('ai/'):
   if self.demo and request.method!='GET':raise web.HTTPForbidden(text='Demo mode keeps OpenAI disconnected. Start normal mode to add your own key.')
   if identity['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
   if route=='ai/settings'and request.method=='GET':return web.json_response(self.ai.status())
   if route=='ai/settings'and request.method=='POST':return web.json_response(self.ai.configure(await request.json()))
   if route=='ai/models'and request.method=='GET':return web.json_response(await self.ai.models())
  if route=='users':
   value=await self.auth.manage_users(request)
   if request.method!='GET':await self.publish({'type':'identity_changed'})
   return value
  if route=='logout' and request.method=='POST':
   self.auth.sessions.pop(digest(request.cookies.get('rtl_session','')),None);self.auth.state['sessions']=self.auth.sessions;self.auth.save();result=web.json_response({'ok':True});result.del_cookie('rtl_session');return result
  if route=='account'and request.method=='POST':
   value=await self.auth.change(request);await self.publish({'type':'identity_changed'});return value
  if route=='connections' and request.method=='GET':return web.json_response([{'id':family,'client':next((self.auth.state['clients'].get(x['client_id'],{}).get('client_name','MCP') for x in grants),''),'created':min(x['created'] for x in grants)} for family,grants in self.families(identity['user_id']).items()])
  if route=='connections/revoke' and request.method=='POST':
   b=await request.json();self.auth.state['grants']={k:v for k,v in self.auth.state['grants'].items()if v['family']!=b['id']or v.get('user_id','owner')!=identity['user_id']};self.auth.save();return web.json_response({'ok':True})
  if route.startswith('push/'):
   if identity['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
   if route=='push/public-key'and request.method=='GET':return web.json_response({'public_key':self.scout.push_key()})
   if route=='push/subscribe'and request.method=='POST':return web.json_response(self.scout.subscribe(await request.json(),identity['user_id']))
  if route=='notifications/read'and request.method=='POST':
   if identity['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
   for n in self.scout.state['notifications']:n['read']=True
   self.scout.save();return web.json_response({'ok':True})
  if route=='state' and request.method=='GET':return web.json_response(self.view_status(identity))
  if route=='command' and request.method=='POST':
   b=await request.json();name=b.get('name');args=b.get('arguments',{});self.validate_tool(name,args);return web.json_response(await self.command(name,args,'dashboard',identity))
  raise web.HTTPNotFound()
 def families(self,user_id='owner'):
  result={}
  for v in self.auth.state['grants'].values():
   if v.get('user_id','owner')==user_id and v['until']>time.time()and self.auth.user(user_id)and v['version']==self.auth.user(user_id)['version']:result.setdefault(v['family'],[]).append(v)
  return result
 def validate_tool(self,name,a):
  t=next((x for x in TOOLS if x['name']==name),None)
  if t is None:raise ValueError('Unknown tool')
  s=t['inputSchema']
  if not isinstance(a,dict) or set(a)-s['properties'].keys() or set(s['required'])-a.keys():raise ValueError('Invalid tool arguments')
  for k,v in a.items():
   prop=s['properties'][k];kind=prop['type'];valid={'object':isinstance(v,dict),'array':isinstance(v,list),'string':isinstance(v,str),'number':isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v),'boolean':isinstance(v,bool)}.get(kind,False)
   if not valid or 'enum'in prop and v not in prop['enum']:raise ValueError('Invalid '+k)
 async def mcp(self,request):
  identity=self.auth.require_mcp(request)
  if request.method=='GET':raise web.HTTPMethodNotAllowed('GET',['POST','DELETE'])
  if request.method=='DELETE':return web.Response(status=204)
  if request.content_type!='application/json':raise web.HTTPUnsupportedMediaType()
  b=await request.json()
  if not isinstance(b,dict) or b.get('jsonrpc')!='2.0':return web.json_response({'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Invalid request'}})
  if 'id'not in b:return web.Response(status=202)
  method=b.get('method');p=b.get('params',{});result={};error=None
  try:
   if method=='initialize':result={'protocolVersion':p.get('protocolVersion') if p.get('protocolVersion')in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25','2026-07-28'] else '2025-06-18','capabilities':{'tools':{'listChanged':False},'resources':{'listChanged':False}},'serverInfo':{'name':'2G WavePilot AI','version':'0.1.0'},'instructions':'Owner SDR workstation. All tools operate on the same live receiver as the dashboard. Frequencies are Hz. Read radio_status and capabilities_get before configuring. Do not claim decoders, WFM stereo or RF transmission are available. Return actual download_url links for recordings. Recording persists when browser closes.'}
   elif method=='ping':result={}
   elif method=='tools/list':result={'tools':[t for t in TOOLS if identity['role']=='full'or t['name']in VIEWER_TOOLS]}
   elif method=='tools/call':
    name=p.get('name');a=p.get('arguments',{});self.validate_tool(name,a)
    try:
     value=await self.command(name,a,'mcp',identity);wrapped=value if isinstance(value,dict) else {'result':value};result={'content':[{'type':'text','text':json.dumps(value,ensure_ascii=False)}],'structuredContent':wrapped,'isError':False}
    except (ValueError,KeyError,TypeError) as e:result={'content':[{'type':'text','text':str(e)}],'isError':True}
   elif method=='resources/list':result={'resources':[{'uri':'rtlmcp://state','name':'Live receiver state','mimeType':'application/json'},{'uri':'rtlmcp://frequencies','name':'Frequency manager','mimeType':'application/json'},{'uri':'rtlmcp://recordings','name':'Recordings','mimeType':'application/json'}]}
   elif method=='resources/read':
    values={'rtlmcp://state':lambda:self.view_status(identity),'rtlmcp://frequencies':self.export,'rtlmcp://recordings':lambda:self.records(identity['user_id'])};uri=p['uri']
    if uri not in values:raise ValueError('Unknown resource')
    if identity['role']=='viewer'and uri!='rtlmcp://state':raise web.HTTPForbidden(text='viewer_read_only')
    result={'contents':[{'uri':uri,'mimeType':'application/json','text':json.dumps(values[uri](),ensure_ascii=False)}]}
   else:error={'code':-32601,'message':'Method not found'}
  except (ValueError,KeyError,TypeError) as e:error={'code':-32602,'message':str(e)}
  if method=='resources/list'and identity['role']=='viewer':result['resources']=[x for x in result['resources']if x['uri']=='rtlmcp://state']
  return web.json_response({'jsonrpc':'2.0','id':b['id'],**({'error':error} if error else {'result':result})},headers={'Cache-Control':'no-store'})
 async def websocket(self,request):
  self.auth.session(request);ws=web.WebSocketResponse(heartbeat=25,max_msg_size=8192);await ws.prepare(request);q=asyncio.Queue(maxsize=12);self.subscribers.add(q)
  await ws.send_json({'type':'state','state':self.view_status(self.auth.session(request))})
  async def send():
   while not ws.closed:
    value=await q.get()
    # A password change or revoked dashboard session must stop live media too.
    try:self.auth.session(request)
    except web.HTTPException:await ws.close(code=1008);return
    if isinstance(value,bytes):await ws.send_bytes(value)
    elif self.auth.session(request)['role']=='full'or value.get('type')in ['state','spectrum','identity_changed']:
     if self.auth.session(request)['role']=='viewer':
      if value.get('type')=='state':value={**value,'state':self.view_status(self.auth.session(request))}
      elif value.get('type')=='spectrum':value={k:v for k,v in value.items()if k!='captures'}
     await ws.send_json(value)
  worker=asyncio.create_task(send())
  try:
   async for msg in ws:
    if msg.type==WSMsgType.ERROR:break
  finally:worker.cancel();self.subscribers.discard(q)
  return ws
 async def file(self,request):
  name=request.match_info['name']
  if '/'in name or '\\'in name or name.startswith('.')or not re.fullmatch(r'[A-Za-z0-9._-]+',name):raise web.HTTPNotFound()
  authorized=False
  try:
   identity=self.auth.session(request)
   if identity['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
   authorized=True
  except web.HTTPUnauthorized:pass
  if not authorized:
   expires=request.query.get('expires','0');signature=request.query.get('signature','');uid=request.query.get('uid','owner');u=self.auth.user(uid)
   if not u or u['role']!='full':raise web.HTTPUnauthorized()
   message=f'{name}|{expires}|{uid}|{u["version"]}';expected=hmac.new(self.auth.state['password_hash'].encode(),message.encode(),hashlib.sha256).hexdigest()
   if not expires.isdigit() or not time.time()<int(expires)<=time.time()+901 or not hmac.compare_digest(signature,expected):raise web.HTTPUnauthorized()
  p=self.radio.record_dir/name
  if not p.is_file() or not any(x['filename']==name or x['filename']+'.sigmf-meta'==name for x in self.records()):raise web.HTTPNotFound()
  return web.FileResponse(p,headers={'Content-Disposition':'inline; filename="'+name+'"','Cache-Control':'private, no-store','Content-Type':'audio/wav' if name.endswith('.wav') else 'application/octet-stream'})
 def app(self):
  @web.middleware
  async def errors(request,handler):
   try:response=await handler(request)
   except web.HTTPException as e:response=e
   except (ValueError,KeyError,TypeError,json.JSONDecodeError) as e:response=web.json_response({'error':str(e)},status=400)
   except Exception:
    import traceback;traceback.print_exc();response=web.json_response({'error':'Internal error; check service log'},status=500)
   response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; media-src 'self' blob:; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
   if request.path.startswith(('/api/','/oauth/','/.well-known/')):response.headers['Cache-Control']='no-store'
   return response
  app=web.Application(middlewares=[errors],client_max_size=2*1024*1024)
  async def index(r):return web.FileResponse(ROOT/'web/index.html')
  async def health(r):return web.json_response({'ok':True,'service':'wavepilot-ai','running':self.radio.running})
  async def sw(r):return web.FileResponse(ROOT/'web/sw.js',headers={'Service-Worker-Allowed':'/','Cache-Control':'no-cache'})
  app.router.add_get('/sw.js',sw)
  app.router.add_get('/',index);app.router.add_get('/healthz',health)
  app.router.add_get('/about',lambda r:web.HTTPFound('/docs/'))
  app.router.add_get('/docs/',lambda r:web.FileResponse(ROOT/'site/index.html'))
  app.router.add_static('/docs/',ROOT/'site',show_index=False)
  app.router.add_route('*','/api/{route:.*}',self.api);app.router.add_route('*','/mcp',self.mcp)
  app.router.add_route('*','/oauth/{route:.*}',self.auth.handle);app.router.add_get('/.well-known/{route:.*}',self.auth.handle)
  app.router.add_get('/ws',self.websocket);app.router.add_get('/files/{name}',self.file)
  app.router.add_static('/static',ROOT/'web',show_index=False)
  async def startup(_):
   await self.scout.start()
   resume=self.data/'resume-receiver-once'
   if resume.exists():
    resume.unlink()
    try:await self.radio.start('system')
    except ValueError:pass
  app.on_startup.append(startup)
  async def cleanup(_):
   await self.scout.stop();await self.radio.stop('system')
  app.on_cleanup.append(cleanup);return app

if __name__=='__main__':
 from wavepilot import main
 main()
