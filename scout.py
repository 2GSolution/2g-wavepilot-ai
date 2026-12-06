"""Evidence-labelled radio opportunities, orbital prediction and owner alerts."""
import asyncio,base64,csv,datetime,io,json,math,re,time,uuid
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from aiohttp import ClientSession,ClientTimeout

UTC=datetime.timezone.utc
SOURCES={'orbits':'https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json','transmitters':'https://db.satnogs.org/api/transmitters/?alive=true&format=json'}
def now_iso():return datetime.datetime.now(UTC).isoformat()
def epoch(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def distance(a,b,c,d):
 r=math.pi/180;v=math.sin((c-a)*r/2)**2+math.cos(a*r)*math.cos(c*r)*math.sin((d-b)*r/2)**2
 return 6371*2*math.asin(min(1,math.sqrt(v)))

class Scout:
 def __init__(self,data,radio,publish,offline=False,origin='https://radio.example.com'):
  self.data=Path(data);self.radio=radio;self.publish=publish;self.offline=offline;self.origin=origin;self.user_provider=lambda _:None
  self.path=self.data/'scout.json';self.state=json.loads(self.path.read_text())if self.path.exists()else {'settings':{'latitude':None,'longitude':None,'altitude':0,'antenna':'','timezone':'UTC','minimum_elevation':10,'lead_minutes':10,'quiet_start':23,'quiet_end':7},'alerts':[],'jobs':[],'notifications':[],'stations':[],'subscriptions':[],'sources':{}}
  self.schedule_changed=asyncio.Event()
  self.settings=self.state['settings'];self.settings.setdefault('antenna_min_mhz',None);self.settings.setdefault('antenna_max_mhz',None);self.forecast=[];self.catalog=[];self.busy=False;self.task=None;self.refresh_task=None;self.error=None;self.updated=None;self.predict_generation=0;self.refresh_again=False;self.stopping=False
 def save(self):
  tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(self.state,ensure_ascii=False));tmp.chmod(0o600);tmp.replace(self.path)
 async def start(self):
  self.task=asyncio.create_task(self.worker())
  if not self.offline:await self.refresh()
 async def stop(self):
  self.stopping=True
  for task in [self.task,self.refresh_task]:
   if task:task.cancel()
  for task in [self.task,self.refresh_task]:
   if task:
    try:await task
    except asyncio.CancelledError:pass
 def has_location(self):return self.settings.get('latitude')is not None and self.settings.get('longitude')is not None
 async def configure(self,patch):
  allowed={'latitude','longitude','altitude','antenna','antenna_min_mhz','antenna_max_mhz','timezone','minimum_elevation','lead_minutes','quiet_start','quiet_end','clear_location'}
  if set(patch)-allowed:raise ValueError('unknown_station_setting')
  s={**self.settings,**{k:v for k,v in patch.items()if k!='clear_location'}}
  if patch.get('clear_location'):s.update(latitude=None,longitude=None,altitude=0)
  if (s['latitude']is None)!=(s['longitude']is None):raise ValueError('both_coordinates_required')
  lo,hi=s.get('antenna_min_mhz'),s.get('antenna_max_mhz')
  if (lo is None)!=(hi is None)or lo is not None and (not isinstance(lo,(int,float))or not isinstance(hi,(int,float))or not 0<lo<hi<=10000):raise ValueError('invalid_antenna_range')
  if s['latitude']is not None and (not isinstance(s['latitude'],(int,float))or not math.isfinite(s['latitude'])or not -90<=s['latitude']<=90 or not isinstance(s['longitude'],(int,float))or not math.isfinite(s['longitude'])or not -180<=s['longitude']<=180):raise ValueError('invalid_coordinates')
  if not isinstance(s['antenna'],str)or len(s['antenna'])>200 or not -500<=s['altitude']<=10000 or not 0<=s['minimum_elevation']<=85 or not 0<=s['lead_minutes']<=1440 or any(not isinstance(s[k],int)or not 0<=s[k]<=23 for k in ['quiet_start','quiet_end']):raise ValueError('invalid_station_settings')
  try:ZoneInfo(s['timezone'])
  except Exception:raise ValueError('invalid_timezone')
  self.settings=s;self.state['settings']=s;self.predict_generation+=1;self.forecast=[]
  if patch.get('clear_location'):
   for item in self.state['alerts']+self.state['jobs']:
    if item.get('requires_location')and item.get('status')=='pending':item['status']='site_removed'
  self.save()
  if not self.offline:await self.refresh()
  await self.publish({'type':'scout_changed'});return s
 async def fetch(self,key,url):
  path=self.data/('scout-'+key+'.json');source=self.state['sources'].get(key,{})
  if path.exists()and source.get('status')=='current'and source.get('url')==url and time.time()-source.get('fetched_epoch',0)<21600:
   try:return json.loads(path.read_text())
   except ValueError:pass
  try:
   async with ClientSession(timeout=ClientTimeout(total=30))as client:
    async with client.get(url,allow_redirects=False)as response:
     if response.status!=200:raise ValueError('http_'+str(response.status))
     chunks=[];size=0
     async for chunk in response.content.iter_chunked(65536):
      size+=len(chunk)
      if size>20*1024*1024:raise ValueError('source_too_large')
      chunks.append(chunk)
     raw=b''.join(chunks)
   if key in ['broadcasts','sites']:
    try:value=raw.decode('utf-8-sig')
    except UnicodeDecodeError:value=raw.decode('latin-1')
   else:value=json.loads(raw)
   path.write_text(json.dumps(value));self.state['sources'][key]={'url':url,'fetched_at':now_iso(),'fetched_epoch':time.time(),'status':'current','attribution':'SatNOGS DB · CC BY-SA'if key in ['transmitters','orbital_backup']else 'CelesTrak GP'if key=='orbits'else 'EiBi schedules'};self.save();return value
  except Exception as e:
   self.state['sources'][key]={**source,'url':url,'status':'stale'if path.exists()else 'unavailable','error':str(e)if isinstance(e,ValueError)else type(e).__name__};self.save()
   if path.exists():return json.loads(path.read_text())
   return ''if key in ['broadcasts','sites']else []
 async def refresh(self):
  if self.stopping:return {'refreshing':False}
  if self.busy:self.refresh_again=True;return {'refreshing':True}
  if self.offline:return {'refreshing':False,'offline':True}
  self.busy=True;self.error=None
  self.refresh_task=asyncio.create_task(self._refresh());return {'refreshing':True}
 async def ready_report(self):
  # An empty list during a site refresh is not a completed prediction.
  if self.has_location() and not self.offline:
   if not self.updated and not self.busy:await self.refresh()
   for _ in range(3):
    task=self.refresh_task
    if not task or not self.busy:break
    try:await asyncio.wait_for(asyncio.shield(task),timeout=120)
    except asyncio.TimeoutError:raise ValueError('satellite_predictions_still_calculating')
   if self.busy:raise ValueError('satellite_predictions_still_calculating')
   if self.error:raise ValueError('satellite_prediction_failed')
  return await self.report()
 async def _refresh(self):
  generation=self.predict_generation
  try:
   date=datetime.datetime.now(UTC);season=('a'if 4<=date.month<=9 else 'b')+str(date.year%100).zfill(2)
   if date.month<4:season='b'+str((date.year-1)%100).zfill(2)
   orbits,transmitters,sked,sites=await asyncio.gather(self.fetch('orbits',SOURCES['orbits']),self.fetch('transmitters',SOURCES['transmitters']),self.fetch('broadcasts','http://www.eibispace.de/dx/sked-'+season+'.csv'),self.fetch('sites','http://www.eibispace.de/dx/README.TXT'))
   if not orbits or self.state['sources'].get('orbits',{}).get('status')!='current':
    backup=await self.fetch('orbital_backup','https://db.satnogs.org/api/tle/?format=json')
    if backup:orbits=backup
   self.catalog=self.parse_broadcasts(sked);locations=self.parse_sites(sites)
   for station in self.catalog:
    country=station['country'];site=station['site_code']
    if site.startswith('/'):
     parts=site[1:].split('-',1);country=parts[0];site=parts[1]if len(parts)>1 else ''
    location=locations.get((country,site))
    if location:station.update(location)
   if self.has_location():
    forecast=await asyncio.to_thread(self.predict,orbits,transmitters,dict(self.settings))
    if generation==self.predict_generation:self.forecast=forecast
   self.updated=now_iso()
  except asyncio.CancelledError:raise
  except Exception as e:self.error=type(e).__name__+': '+str(e)[:160]
  finally:
   self.busy=False;await self.publish({'type':'scout_changed'})
   if self.refresh_again and not self.stopping:self.refresh_again=False;await self.refresh()
 @staticmethod
 def parse_broadcasts(text):
  rows=[]
  for row in csv.reader(io.StringIO(text),delimiter=';'):
   try:
    frequency=round(float(row[0])*1000);period=row[1]
    if not 500000<=frequency<=1766000000 or not re.fullmatch(r'\d{4}-\d{4}',period):continue
    mode={'-CW':'CW','-USB':'USB','-LSB':'LSB'}.get(row[5],'RAW'if row[5].startswith('-')else 'AM')
    rows.append({'id':'eibi-'+str(len(rows)),'name':row[4],'frequency':frequency,'mode':mode,'bandwidth':700 if mode=='CW'else 3000 if mode in ['USB','LSB']else 48000 if mode=='RAW'else 10000,'site_code':row[7],'start_utc':period[:4],'end_utc':period[5:],'days':row[2],'country':row[3],'language':row[5],'target':row[6],'source':'EiBi','status':'scheduled','requires_location':False})
   except (ValueError,IndexError):pass
  return rows
 @staticmethod
 def parse_sites(text):
  if 'IV) Transmitter site codes.'not in text:return {}
  text=text.split('IV) Transmitter site codes.',1)[1];locations={};country=None
  pattern=re.compile(r'(\d{1,2})([NS])(\d{2})(?:[\x27](\d{2})(?:[\x22])?)?\s*[-/]\s*(\d{1,3})([EW])(\d{2})(?:[\x27](\d{2})(?:[\x22])?)?')
  for line in text.splitlines():
   header=re.match(r'^\s{2,4}([A-Z0-9]{1,4}):\s*(.*)',line)
   if header:country=header[1];body=header[2]
   elif country and line.startswith('        '):body=line.strip()
   else:continue
   match=pattern.search(body)
   if not match:continue
   lat=int(match[1])+int(match[3])/60+int(match[4]or 0)/3600;lon=int(match[5])+int(match[7])/60+int(match[8]or 0)/3600
   if match[2]=='S':lat=-lat
   if match[6]=='W':lon=-lon
   code=re.match(r'^([A-Za-z0-9]{1,4})-',body);site=code[1]if code else ''
   if abs(lat)<=90 and abs(lon)<=180:locations[(country,site)]={'latitude':lat,'longitude':lon,'transmitter_site':body[:match.start()].strip()}
  return locations
 @staticmethod
 def predict(orbits,transmitters,site,start=None):
  from skyfield.api import EarthSatellite,load,wgs84
  ts=load.timescale(builtin=True);date=start or datetime.datetime.now(UTC);t0=ts.from_datetime(date);t1=ts.from_datetime(date+datetime.timedelta(hours=24));observer=wgs84.latlon(site['latitude'],site['longitude'],elevation_m=site['altitude'])
  by_id={}
  for tx in transmitters:
   f=tx.get('downlink_low')or tx.get('downlink_drifted');norad=tx.get('norad_cat_id')
   if norad and f and 500000<=f<=1766000000 and tx.get('alive')and tx.get('status')=='active':by_id.setdefault(int(norad),[]).append(tx)
  passes=[]
  for row in orbits:
   try:
    norad=int(row.get('NORAD_CAT_ID',row.get('norad_cat_id')))
    if norad not in by_id:continue
    if 'tle1'in row:
     sat=EarthSatellite(row['tle1'],row['tle2'],row.get('tle0','').removeprefix('0 '),ts);orbital_epoch=sat.epoch.utc_datetime().isoformat();name=sat.name;source='SatNOGS DB TLE + transmitters'
    else:
     sat=EarthSatellite.from_omm(ts,row);orbital_epoch=row['EPOCH'];name=row.get('OBJECT_NAME',str(norad));source='CelesTrak + SatNOGS DB'
    age=abs((date-datetime.datetime.fromisoformat(orbital_epoch.rstrip('Z')).replace(tzinfo=UTC)).total_seconds())/86400
    if age>14:continue
    times,events=sat.find_events(observer,t0,t1,altitude_degrees=site['minimum_elevation']);aos=t0 if (sat-observer).at(t0).altaz()[0].degrees>=site['minimum_elevation']else None;peak=None
    for t,event in zip(times,events):
     if event==0:aos=t;peak=None
     elif event==1:
      if aos is None:aos=t0
      peak=t
     elif event==2 and aos is not None:
      best=peak if peak is not None else aos;alt,az,_=(sat-observer).at(best).altaz();_,az0,_=(sat-observer).at(aos).altaz();_,az1,_=(sat-observer).at(t).altaz()
      for tx in by_id[norad]:
       f=tx.get('downlink_low')or tx.get('downlink_drifted');mode={'FM':'NFM','FMN':'NFM','NFM':'NFM','WFM':'WFM','AM':'AM','USB':'USB','LSB':'LSB','CW':'CW'}.get(tx.get('mode'),'RAW');width={'RAW':min(300000,max(48000,int((tx.get('baud')or 12000)*4))),'WFM':180000,'NFM':12500,'AM':10000,'USB':3000,'LSB':3000,'CW':700}[mode]
       passes.append({'id':f'sat-{norad}-{round(aos.utc_datetime().timestamp()/300)}-{tx["uuid"]}','kind':'satellite','name':name,'norad':norad,'description':tx.get('description',''),'frequency':f,'mode':mode,'bandwidth':width,'transmitter_mode':tx.get('mode'),'requires_decoder':mode=='RAW','ongoing_at_calculation':aos is t0,'peak_is_window_boundary':best is t0,'starts_at':aos.utc_datetime().isoformat(),'peaks_at':best.utc_datetime().isoformat(),'ends_at':t.utc_datetime().isoformat(),'max_elevation':round(alt.degrees,1),'azimuth_start':round(az0.degrees,1),'azimuth_end':round(az1.degrees,1),'orbital_epoch':orbital_epoch,'orbital_age_days':round(age,2),'transmitter_updated':tx.get('updated'),'source':source,'status':'predicted','requires_location':True})
      aos=None;peak=None
   except (ValueError,KeyError,TypeError):continue
  return sorted(passes,key=lambda p:(p['starts_at'],-p['max_elevation']))
 def scheduled_now(self,record,date):
  minute=date.hour*60+date.minute
  try:
   begin=int(record['start_utc'][:2])*60+int(record['start_utc'][2:]);end=int(record['end_utc'][:2])*60+int(record['end_utc'][2:]);days=record.get('days','')
   if days and re.fullmatch('[1-7]+',days)and str(date.isoweekday())not in days:return False
   if days and not re.fullmatch('[1-7]+',days):return False
   return begin<=minute<end if end>begin else minute>=begin or minute<end
  except (ValueError,KeyError):return False
 async def report(self):
  r=self.radio;s=r.state;vfo=s['channels'][0];advice=[];now=datetime.datetime.now(UTC)
  if not self.has_location():advice.append({'code':'set_station','severity':'info','action':'station','evidence':'configuration'})
  if self.has_location()and not self.settings.get('antenna'):advice.append({'code':'set_antenna','severity':'info','action':'station','evidence':'configuration'})
  if self.settings.get('antenna')and self.settings.get('antenna_min_mhz')is None:advice.append({'code':'set_antenna_range','severity':'info','action':'station','evidence':'configuration'})
  level=r.levels.get(vfo['id'])
  if r.running and vfo.get('squelch_enabled',True)and level is not None and level<vfo['squelch']:advice.append({'code':'squelch_closed','severity':'info','action':'lower_squelch','level':round(level,1),'threshold':vfo['squelch'],'evidence':'measured'})
  if r.source=='recording':advice.append({'code':'file_source','severity':'info','action':'live','evidence':'receiver_state'})
  if r.running and r.source=='rtl_tcp'and getattr(r,'clipping_fraction',0)>.01:advice.append({'code':'clipping','severity':'warning','action':'lower_gain','fraction':round(r.clipping_fraction*100,1),'evidence':'measured_samples'})
  free=r.status()['storage']['free'];advice.append({'code':'iq_storage','severity':'info','minutes_available':round(free/(s['sample_rate']*2*60),1),'rate_mb_min':round(s['sample_rate']*2*60/1e6,1),'evidence':'calculated'})
  detected=[]
  if r.running and r.source=='rtl_tcp'and r.last_fft:
   values=r.last_fft['bins'];floor=sorted(values)[len(values)//2]
   for i in range(1,len(values)-1):
    if values[i]>floor+12 and values[i]>values[i-1]and values[i]>values[i+1]:detected.append({'frequency':round(r.last_fft['center_frequency']+(i/len(values)-.5)*r.last_fft['sample_rate']),'level':values[i],'above_floor':round(values[i]-floor,1),'status':'detected_energy','source':'receiver FFT','measured_at':now_iso()})
   detected=sorted(detected,key=lambda p:p['level'],reverse=True)[:12]
  broadcasts=[dict(b)for b in self.catalog if self.scheduled_now(b,now)]
  if self.has_location():
   for b in broadcasts:
    if b.get('latitude')is not None:b['distance_km']=round(distance(self.settings['latitude'],self.settings['longitude'],b['latitude'],b['longitude']),1)
   broadcasts.sort(key=lambda b:b.get('distance_km',1e10))
  custom=[]
  for b in self.state.get('stations',[]):
   item={**b,'status':'catalogued','source':'owner catalogue'}
   if self.has_location()and b.get('latitude')is not None:item['distance_km']=round(distance(self.settings['latitude'],self.settings['longitude'],b['latitude'],b['longitude']),1)
   custom.append(item)
  passes=[dict(p)for p in self.forecast if epoch(p['ends_at'])>time.time()]
  for p in passes:
   lo,hi=self.settings.get('antenna_min_mhz'),self.settings.get('antenna_max_mhz');p['antenna_match']='unknown'if lo is None else 'inside'if lo<=p['frequency']/1e6<=hi else 'outside'
  if self.settings.get('antenna_min_mhz')is not None:passes.sort(key=lambda p:(p['antenna_match']!='inside',p['starts_at']))
  return {'settings':self.settings,'location_set':self.has_location(),'refreshing':self.busy,'updated_at':self.updated,'error':self.error,'sources':self.state['sources'],'advice':advice,'passes':passes,'broadcasts':broadcasts[:40],'broadcast_count':len(broadcasts),'detected':detected,'nearby':sorted(custom+[b for b in broadcasts if 'distance_km'in b],key=lambda p:p.get('distance_km',1e10))[:12],'alerts':self.alert_state(),'provenance_notice':'predicted/scheduled/catalogued are not verified RF reception'}
 def assessed_job(self,job):
  result=dict(job)
  if job.get('status')in ['started','completed']and job.get('recording_id'):
   capture=self.radio.capture_metadata(job['recording_id'])
   if capture and capture.get('status')!='recording':
    result['status']=capture['status']
    for key in ['error','sample_duration_seconds','coverage_percent','duration_requested']:
     if key in capture:result[key]=capture[key]
  return result
 def alert_state(self):return {'alerts':self.state['alerts'],'jobs':[self.assessed_job(j)for j in self.state['jobs']],'notifications':self.state['notifications']}

 async def save_alert(self,a):
  if a.get('delete'):
   self.state['alerts']=[x for x in self.state['alerts']if x['id']!=a.get('id')];self.save();return self.alert_state()
  kind=a.get('kind','time')
  if kind not in ['time','signal']:raise ValueError('invalid_alert_kind')
  if kind=='time':
   at=a.get('at');due=epoch(at)
   if due<time.time()-60:raise ValueError('alert_time_in_past')
  else:
   if not 500000<=a.get('frequency',0)<=1766000000 or not -150<=a.get('threshold',-50)<=0:raise ValueError('invalid_signal_alert')
  item={**a,'id':a.get('id')or uuid.uuid4().hex,'kind':kind,'status':'pending','created':now_iso()};self.state['alerts']=[x for x in self.state['alerts']if x['id']!=item['id']];self.state['alerts'].append(item);self.save();await self.publish({'type':'scout_changed'});return item
 async def save_job(self,j):
  if j.get('delete'):
   self.state['jobs']=[x for x in self.state['jobs']if x['id']!=j.get('id')];self.save();return self.alert_state()
  if epoch(j['at'])<time.time()or not 500000<=j['frequency']<=1766000000 or j.get('kind')not in ['audio','iq']or not isinstance(j['duration'],(int,float))or not math.isfinite(j['duration'])or j['duration']<=0 or j.get('mode','NFM')not in ['NFM','WFM','AM','DSB','USB','LSB','CW','RAW']:raise ValueError('invalid_recording_job')
  item={**j,'id':j.get('id')or uuid.uuid4().hex,'status':'pending'};self.state['jobs']=[x for x in self.state['jobs']if x['id']!=item['id']];self.state['jobs'].append(item);self.save();self.schedule_changed.set();return item
 async def notify(self,title,body,tag):
  note={'id':uuid.uuid4().hex,'title':title,'body':body,'tag':tag,'at':now_iso(),'read':False,'silent':self.is_quiet()};self.state['notifications'].append(note);self.state['notifications']=self.state['notifications'][-100:];self.save();await self.publish({'type':'notification','notification':note})
  if self.is_quiet():return
  for entry in list(self.state['subscriptions']):
   user=self.user_provider(entry['user_id'])
   if not user or user['role']!='full':continue
   try:await asyncio.to_thread(self.send_push,entry['subscription'],note)
   except Exception:pass
 def is_quiet(self):
  hour=datetime.datetime.now(ZoneInfo(self.settings['timezone'])).hour;a=self.settings['quiet_start'];b=self.settings['quiet_end']
  return a<=hour<b if a<b else hour>=a or hour<b if a!=b else False
 def push_key(self):
  from cryptography.hazmat.primitives.asymmetric import ec
  from cryptography.hazmat.primitives import serialization
  path=self.data/'push-vapid.pem'
  if not path.exists():
   key=ec.generate_private_key(ec.SECP256R1());path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));path.chmod(0o600)
  key=serialization.load_pem_private_key(path.read_bytes(),password=None);raw=key.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
  return base64.urlsafe_b64encode(raw).decode().rstrip('=')
 def subscribe(self,subscription,uid):
  u=urlsplit(subscription.get('endpoint',''));host=u.hostname or ''
  if u.scheme!='https'or u.port not in [None,443]or u.username or not (host=='fcm.googleapis.com'or host.endswith('.push.services.mozilla.com')or host=='web.push.apple.com'or host.endswith('.notify.windows.com')):raise ValueError('unsupported_push_endpoint')
  if not all(isinstance(subscription.get('keys',{}).get(k),str)for k in ['p256dh','auth']):raise ValueError('invalid_push_keys')
  self.state['subscriptions']=[x for x in self.state['subscriptions']if x['subscription']['endpoint']!=subscription['endpoint']];self.state['subscriptions'].append({'user_id':uid,'subscription':subscription});self.save();return {'subscribed':True}
 def send_push(self,subscription,note):
  from pywebpush import webpush
  webpush(subscription_info=subscription,data=json.dumps(note),vapid_private_key=str(self.data/'push-vapid.pem'),vapid_claims={'sub':self.origin+'/'},timeout=10)
 async def worker(self):
  while True:
   try:
    if not self.offline:
     interval=600 if any(s.get('status')!='current'for s in self.state['sources'].values())else 21600
     if not self.busy and (not self.updated or time.time()-epoch(self.updated)>interval):await self.refresh()
    await self.tick()
   except asyncio.CancelledError:raise
   except Exception as e:self.error=type(e).__name__
   self.schedule_changed.clear();now=time.time()
   due=[epoch(j['at'])for j in self.state['jobs']if j.get('status')=='pending'and epoch(j['at'])>now]
   delay=min(10,max(.02,min(due)-now))if due else 10
   try:await asyncio.wait_for(self.schedule_changed.wait(),delay)
   except asyncio.TimeoutError:pass
 async def tick(self):
  changed=False;now=time.time()
  for a in self.state['alerts']:
   if a['status']!='pending':continue
   if a.get('requires_location')and not self.has_location():continue
   due=a['kind']=='time'and epoch(a['at'])<=now
   if a['kind']=='signal'and self.radio.running and self.radio.source=='rtl_tcp'and self.radio.last_fft:
    f=self.radio.last_fft;i=round(((a['frequency']-f['center_frequency'])/f['sample_rate']+.5)*len(f['bins']))
    due=0<=i<len(f['bins'])and f['bins'][i]>=a.get('threshold',-50)
   if due:
    a['status']='notified';changed=True;await self.notify('Radio Scout',a.get('label','Receiver opportunity'),a['id'])
  for j in self.state['jobs']:
   if j['status']in ['started','completed']and j.get('recording_id'):
    assessed=self.assessed_job(j)
    if assessed!=j:j.update(assessed);changed=True
   if j['status']!='pending'or epoch(j['at'])>now:continue
   user=self.user_provider(j.get('user_id','owner'))
   if not user or user['role']!='full':j.update(status='blocked',error='permission_revoked');changed=True;continue
   if now-epoch(j['at'])>300:j.update(status='missed');changed=True;continue
   if j.get('requires_location')and not self.has_location():continue
   if self.radio.recordings or self.radio.source!='rtl_tcp':j.update(status='blocked',error='receiver_busy');changed=True;continue
   try:
    await self.radio.tune(j['frequency'],j.get('mode','NFM'),j.get('bandwidth'),'schedule');await self.radio.start('schedule');capture=await self.radio.record(j['kind'],j['duration'],actor='schedule',schedule=j);j.update(status='started',recording_id=capture['id']);await self.notify('Radio Scout','Scheduled capture started',j['id'])
   except Exception as e:j.update(status='failed',error=str(e))
   changed=True
  if changed:self.save();await self.publish({'type':'scout_changed'})
