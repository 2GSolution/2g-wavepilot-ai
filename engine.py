"""Shared RTL-TCP source, streaming DSP, server-side capture and VFO state.

No radio sample/CPU/RAM caps. Subscriber queues bound stale network data only.
"""
import asyncio, copy, datetime, json, math, os, shutil, struct, time, uuid, wave
from pathlib import Path
import numpy as np
from scipy import signal

RATES=[250000,1024000,1536000,1792000,1920000,2048000,2400000,2560000,2880000,3200000]
GAINS=[0,0.9,1.4,2.7,3.7,7.7,8.7,12.5,14.4,15.7,16.6,19.7,20.7,22.9,25.4,28,29.7,32.8,33.8,36.4,37.2,38.6,40.2,42.1,43.4,43.9,44.5,48,49.6]
MODES=['NFM','WFM','AM','DSB','USB','LSB','CW','RAW']
DEFAULT={'center_frequency':100000000,'sample_rate':1536000,'gain':28.,'tuner_agc':False,'rtl_agc':False,'ppm':0,'bias_tee':False,'direct_sampling':0,'offset_tuning':False,'dc_block':True,'iq_balance':False,'fft_size':2048,'fft_average':0.3,'channels':[{'id':'vfo1','name':'Main','frequency':100000000,'mode':'WFM','bandwidth':180000,'squelch':-100.,'squelch_enabled':True,'volume':0.8,'muted':False,'audio_agc':True,'deemphasis':50,'noise_reduction':False,'noise_blanker':False,'cw_pitch':700,'filter_low':-90000,'filter_high':90000}]}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def filter_edges(mode,width):
 return (0,width)if mode=='USB'else (-width,0)if mode=='LSB'else (-width/2,width/2)
def upgrade_settings(s):
 s=copy.deepcopy(s)
 for c in s['channels']:
  c.setdefault('squelch_enabled',True)
  if 'filter_low'not in c or 'filter_high'not in c:c['filter_low'],c['filter_high']=filter_edges(c['mode'],c['bandwidth'])
 return s

class Demod:
 def __init__(self,c,rate):
  self.c=copy.deepcopy(c);self.rate=rate;self.n=0;self.last=1+0j;self.dc=0.;self.again=1.
  self.mid=(c['filter_low']+c['filter_high'])/2
  # Complex low-pass isolates the selected VFO before sample-rate reduction.
  cutoff=min(c['bandwidth']/2,rate*.45)
  self.sos=signal.butter(5,cutoff,fs=rate,output='sos');self.zi=np.zeros((len(self.sos),2),complex)
  self.arate=240000 if c['mode']=='WFM' else 48000
  self.down=max(1,int(rate//self.arate))
  # Preserve the rational rate exactly; truncating rate/down builds enormous FIRs.
  divisor=math.gcd(rate,48000*self.down);self.audio_up=48000*self.down//divisor;self.audio_down=rate//divisor
  self.offset_phase=0
  cutoff=15000 if c['mode']=='WFM'else min(c['cw_pitch']+max(500,c['bandwidth']/2),15000)if c['mode']=='CW'else min(c['bandwidth']/2,10000)
  self.audio_sos=signal.butter(4,cutoff,fs=48000,output='sos')
  self.azi=np.zeros((len(self.audio_sos),2));self.dez=np.zeros(1)
 def run(self,iq,center):
  c=self.c;count=len(iq);off=c['frequency']-center+self.mid
  block_start=self.n
  x=iq if off==0 else iq*np.exp(-2j*np.pi*(off/self.rate)*(np.arange(count)+self.n));self.n+=count
  if c['noise_blanker']:
   limit=max(float(np.median(np.abs(x)))*6,0.01);x=np.where(np.abs(x)>limit,0,x)
  x,self.zi=signal.sosfilt(self.sos,x,zi=self.zi)
  # Stateful decimation: keep absolute phase across TCP chunks.
  start=(-self.offset_phase)%self.down;self.offset_phase=(self.offset_phase+count)%self.down;x=x[start::self.down];sr=self.rate/self.down
  if self.mid:x*=np.exp(2j*np.pi*self.mid/self.rate*(np.arange(start,count,self.down)+block_start))
  power=10*math.log10(float(np.mean(np.abs(x)**2))+1e-15)
  # Select the carrier at RF first, then add the audible CW beat note.
  if c['mode']=='CW':x*=np.exp(2j*np.pi*c['cw_pitch']/self.rate*(np.arange(start,count,self.down)+block_start))
  if c['mode'] in ('NFM','WFM'):
   previous=np.concatenate(([self.last],x[:-1]));self.last=x[-1] if len(x) else self.last
   y=np.angle(x*np.conj(previous))*sr/(2*np.pi*(75000 if c['mode']=='WFM' else max(1500,c['bandwidth']/3)))
  elif c['mode']=='AM':
   y=np.abs(x);mean=float(np.mean(y));self.dc=.95*self.dc+.05*mean;y=y-self.dc
  elif c['mode'] in ('USB','LSB'):y=x.real*2
  else:y=x.real
  y=signal.resample_poly(y,self.audio_up,self.audio_down)
  y,self.azi=signal.sosfilt(self.audio_sos,y,zi=self.azi)
  if c['mode']=='WFM' and c['deemphasis']:
   a=math.exp(-1/(48000*c['deemphasis']*1e-6));y,self.dez=signal.lfilter([1-a],[1,-a],y,zi=self.dez)
  if c['noise_reduction'] and len(y):
   z=np.fft.rfft(y);mag=np.abs(z);floor=np.median(mag);z*=np.maximum(0,1-floor/(mag+1e-12));y=np.fft.irfft(z,n=len(y))
  if c['audio_agc']:
   rms=float(np.sqrt(np.mean(y*y)+1e-12));target=min(30.,.15/max(rms,.005));self.again=.85*self.again+.15*target;y*=self.again
  if c.get('squelch_enabled',True)and power<c['squelch'] or c['muted']:y*=0
  return np.clip(y*c['volume'],-1,1).astype(np.float32),power

class Radio:
 def __init__(self,data,publish):
  self.data=Path(data);self.record_dir=self.data/'recordings';self.record_dir.mkdir(parents=True,exist_ok=True)
  self.publish=publish;self.state=copy.deepcopy(DEFAULT);self.state['display']={'minimum':-110,'maximum':-10,'zoom':1,'peak_hold':False};self.running=False;self.error='';self.source='rtl_tcp';self.task=None;self.writer=None;self.reader=None
  self.lock=asyncio.Lock();self.recordings={};self.demods={};self.levels={};self.seq=0;self.actor='system';self.changed=utc();self.bytes=0;self.started=0.;self.scan_task=None;self.scan_state=None;self.last_fft=None;self.fft_time=0.;self.fft_smoothed=None
  self.spectra=[];self.events=[];self.last_audio=b'';self.playback=None;self.live_settings=None;self.connecting=False
  p=self.data/'radio.json'
  if p.exists():
   try:self.state.update(json.loads(p.read_text()))
   except (ValueError,OSError):pass
  self.state=upgrade_settings(self.state)
  self.state['display']={**{'minimum':-110,'maximum':-10,'zoom':1,'peak_hold':False,'speed':2,'palette':'ocean','frozen':False},**self.state.get('display',{})}
  # Finalize interrupted captures without pretending they completed normally.
  for p in self.record_dir.glob('*.json'):
   try:
    m=json.loads(p.read_text())
    if m.get('status')=='recording':m.update(status='interrupted',ended=utc());p.write_text(json.dumps(m))
   except (ValueError,OSError):pass
 def log(self,action,actor,details=None):
  self.events.append({'time':utc(),'action':action,'actor':actor,'details':details});self.events=self.events[-200:]
 def save(self):
  p=self.data/'radio.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(self.state));tmp.replace(p)
 def status(self):
  space=shutil.disk_usage(self.data)
  return {'settings':copy.deepcopy(self.state),'running':self.running,'source':self.source,'error':self.error,'revision':self.seq,'actor':self.actor,'changed':self.changed,'last_action':self.events[-1]['action'] if self.events else '', 'playback':{k:v for k,v in (self.playback or {}).items()if k!='file'},'levels':self.levels.copy(),'recordings':[self.public_record(x['meta']) for x in self.recordings.values()],'scan':self.scan_state,'storage':{'total':space.total,'free':space.free},'received_bytes':self.bytes,'uptime_seconds':round(time.monotonic()-self.started,1) if self.running else 0,'audio_sample_rate':48000,'capabilities':{'modes':MODES,'sample_rates':RATES,'gains':GAINS,'frequency_min':500000,'frequency_max':1766000000,'multi_vfo':True,'meter_unit':'dBFS','wfm_stereo':False,'iq_replay':True}}
 async def notify(self,actor,action):
  self.seq+=1;self.actor=actor;self.changed=utc();self.log(action,actor);await self.publish({'type':'state','state':self.status()})
 async def configure(self,patch,actor='dashboard'):
  async with self.lock:
   proposed=copy.deepcopy(self.state)
   allowed=(set(DEFAULT)|{'display'})-{'channels'}
   if set(patch)-allowed-{'channel','channels'}:raise ValueError('Unknown radio setting')
   for k in allowed & patch.keys():proposed[k]=({**proposed.get('display',{}),**patch[k]}if k=='display'else patch[k])
   if 'channels'in patch:proposed['channels']=upgrade_settings({'channels':patch['channels']})['channels']
   if 'channel'in patch:
    c=patch['channel'];found=next((x for x in proposed['channels'] if x['id']==c.get('id','vfo1')),None)
    if found is None:raise ValueError('VFO not found')
    if set(c)-set(DEFAULT['channels'][0]):raise ValueError('Unknown VFO setting')
    found.update(c)
    if ('bandwidth'in c or 'mode'in c)and not {'filter_low','filter_high'}&c.keys():found['filter_low'],found['filter_high']=filter_edges(found['mode'],found['bandwidth'])
    if {'filter_low','filter_high'}&c.keys():found['bandwidth']=found['filter_high']-found['filter_low']
   self.validate(proposed)
   if self.recordings and any(k in patch for k in ['center_frequency','sample_rate']):raise ValueError('Stop captures before changing hardware frequency or sample rate')
   old=self.state;self.state=proposed
   if self.source=='recording' and any(proposed[k]!=old[k] for k in ['center_frequency','sample_rate']):
    self.state=old;raise ValueError('Recorded IQ has a fixed center and sample rate; tune a VFO within the recording')
   try:
    if self.writer:await self.send_settings()
    self.save()
   except Exception:
    self.state=old;raise
   self.demods={};self.fft_smoothed=None
   await self.notify(actor,'configure');return self.status()
 @staticmethod
 def validate(s):
  d=s.get('display',{'minimum':-110,'maximum':-10,'zoom':1,'peak_hold':False})
  if set(d)-{'minimum','maximum','zoom','peak_hold','speed','palette','frozen','step'} or not -180<=d['minimum']<d['maximum']<=20 or not 1<=d['zoom']<=64 or not isinstance(d['peak_hold'],bool):raise ValueError('Invalid spectrum display settings')
  if not 1<=d.get('speed',2)<=8 or d.get('palette','ocean')not in ['ocean','fire','gray']or not isinstance(d.get('frozen',False),bool):raise ValueError('Invalid waterfall settings')
  if not isinstance(d.get('step',1000),(int,float))or not 1<=d.get('step',1000)<=100000000:raise ValueError('Invalid snap interval')
  if not isinstance(s['center_frequency'],(int,float)) or not 500000<=s['center_frequency']<=1766000000:raise ValueError('Frequency outside RTL-SDR Blog V4 range')
  r=s['sample_rate']
  if not isinstance(r,int) or not (225000<=r<=300000 or 900000<=r<=3200000):raise ValueError('Unsupported RTL sample rate')
  if s['gain'] not in GAINS:raise ValueError('Select a supported tuner gain')
  for k in ['tuner_agc','rtl_agc','bias_tee','offset_tuning','dc_block','iq_balance']:
   if not isinstance(s[k],bool):raise ValueError(k+' must be boolean')
  if not isinstance(s['ppm'],int) or abs(s['ppm'])>1000:raise ValueError('Invalid PPM')
  if s['direct_sampling'] not in [0,1,2] or s['fft_size'] not in [512,1024,2048,4096,8192] or not 0<=s['fft_average']<1:raise ValueError('Invalid device/FFT settings')
  if not isinstance(s['channels'],list) or not s['channels']:raise ValueError('At least one VFO is required')
  ids=set()
  for c in s['channels']:
   if set(c)!=set(DEFAULT['channels'][0]):raise ValueError('Incomplete VFO settings')
   if not isinstance(c['id'],str) or c['id']in ids or len(c['id'])>80:raise ValueError('Invalid VFO identifier')
   ids.add(c['id'])
   if not isinstance(c['name'],str) or len(c['name'])>100:raise ValueError('Invalid VFO name')
   if c['mode'] not in MODES or not 100<=c['bandwidth']<=min(300000,r*.9):raise ValueError('Invalid mode or bandwidth')
   if not isinstance(c['filter_low'],(int,float))or not isinstance(c['filter_high'],(int,float))or not -300000<=c['filter_low']<c['filter_high']<=300000 or abs(c['filter_high']-c['filter_low']-c['bandwidth'])>.1:raise ValueError('Invalid filter edges')
   if c['frequency']+c['filter_low']<s['center_frequency']-r/2 or c['frequency']+c['filter_high']>s['center_frequency']+r/2:raise ValueError('VFO is outside received bandwidth; change center frequency')
   if not -150<=c['squelch']<=0 or not 0<=c['volume']<=2 or c['deemphasis']not in [0,50,75] or not 200<=c['cw_pitch']<=2000:raise ValueError('Invalid audio settings')
   for k in ['muted','audio_agc','noise_reduction','noise_blanker','squelch_enabled']:
    if not isinstance(c[k],bool):raise ValueError('Invalid audio boolean')
 async def tune(self,frequency,mode=None,bandwidth=None,actor='mcp'):
  c=copy.deepcopy(self.state['channels'][0]);delta=frequency-c['frequency'];c['frequency']=frequency
  if mode:c['mode']=mode.upper()
  if bandwidth:c['bandwidth']=bandwidth
  elif mode:c['bandwidth']={'WFM':180000,'NFM':12500,'AM':10000,'DSB':10000,'USB':3000,'LSB':3000,'CW':700,'RAW':48000}[c['mode']]
  if mode or bandwidth:c['filter_low'],c['filter_high']=filter_edges(c['mode'],c['bandwidth'])
  channels=copy.deepcopy(self.state['channels']);channels[0]=c
  if self.source=='recording':return await self.configure({'channels':channels},actor)
  # Retune hardware and retain other VFO offsets in the current passband.
  for x in channels[1:]:x['frequency']+=delta
  return await self.configure({'center_frequency':int(self.state['center_frequency']+delta),'channels':channels},actor)
 async def send_settings(self):
  s=self.state
  for command,value in [(2,s['sample_rate']),(1,s['center_frequency']),(3,0 if s['tuner_agc'] else 1),(4,round(s['gain']*10)),(5,s['ppm']),(8,int(s['rtl_agc'])),(9,s['direct_sampling']),(10,int(s['offset_tuning'])),(14,int(s['bias_tee']))]:
   self.writer.write(struct.pack('>BI',command,value&0xffffffff))
  await self.writer.drain()
 async def start(self,actor='dashboard'):
  if self.running:return self.status()
  if self.connecting:raise ValueError('Receiver connection already in progress')
  if self.source=='recording':await self.end_playback(actor)
  self.connecting=True
  self.error=''
  try:
   self.reader,self.writer=await asyncio.wait_for(asyncio.open_connection(getattr(self,'source_host',os.getenv('RTL_HOST','127.0.0.1')),getattr(self,'source_port',int(os.getenv('RTL_PORT','1234')))),3)
   header=await asyncio.wait_for(self.reader.readexactly(12),3)
   if header[:4]!=b'RTL0':raise ValueError('Invalid receiver identity')
   await self.send_settings()
  except Exception as e:
   if self.writer:self.writer.close()
   self.writer=None;self.connecting=False;self.error='Receiver unavailable or occupied by SDR++: '+type(e).__name__;await self.notify(actor,'receiver_error');raise ValueError(self.error)
  self.connecting=False
  self.running=True;self.source='rtl_tcp';self.started=time.monotonic();self.demods={};self.bytes=0;self.task=asyncio.create_task(self.run());await self.notify(actor,'start');return self.status()
 async def stop(self,actor='dashboard'):
  if self.scan_task and self.scan_task is not asyncio.current_task():self.scan_task.cancel();self.scan_task=None;self.scan_state=None
  if self.task:
   task=self.task;self.task=None;task.cancel()
   if task is not asyncio.current_task():
    try:await task
    except asyncio.CancelledError:pass
  if self.writer:self.writer.close()
  self.writer=None;self.running=False
  for rid in list(self.recordings):await self.stop_recording(rid,actor)
  await self.notify(actor,'stop');return self.status()
 async def start_playback(self,record,seconds=0,loop=False,actor='dashboard'):
  if self.recordings:raise ValueError('Stop recordings before changing source')
  if record['kind']!='iq' or record['status']=='recording':raise ValueError('Select a finalized IQ recording')
  if not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or seconds<0 or not isinstance(loop,bool):raise ValueError('Invalid replay settings')
  path=self.record_dir/record['filename'];size=path.stat().st_size;duration=size/(record['settings']['sample_rate']*2)
  if seconds>=duration:raise ValueError('Seek position is outside recording')
  await self.stop(actor)
  if self.playback:await self.end_playback(actor)
  self.live_settings=copy.deepcopy(self.state);self.state=upgrade_settings(record['settings']);self.source='recording';self.error=''
  f=path.open('rb');f.seek(int(seconds*self.state['sample_rate'])*2)
  self.playback={'file':f,'recording_id':record['id'],'filename':record['filename'],'position':seconds,'duration':duration,'loop':loop}
  self.running=True;self.started=time.monotonic();self.bytes=0;self.demods={};self.fft_smoothed=None;self.task=asyncio.create_task(self.run());await self.notify(actor,'playback_start');return self.status()
 async def seek_playback(self,seconds,actor='dashboard'):
  if not self.playback or not 0<=seconds<self.playback['duration']:raise ValueError('Invalid replay position')
  self.playback['file'].seek(int(seconds*self.state['sample_rate'])*2);self.playback['position']=seconds;self.demods={};await self.notify(actor,'playback_seek');return self.status()
 async def end_playback(self,actor='dashboard'):
  await self.stop(actor)
  if self.playback:self.playback['file'].close();self.playback=None
  if self.live_settings:self.state=self.live_settings;self.live_settings=None;self.save()
  self.source='rtl_tcp';self.last_fft=None;await self.notify(actor,'playback_stop');return self.status()
 def process(self,raw,s):
  samples=np.frombuffer(raw,np.uint8);self.clipping_fraction=float(np.mean((samples<=1)|(samples>=254)));iq=samples.astype(np.float32);iq=(iq[::2]-127.5+1j*(iq[1::2]-127.5))/127.5
  if s['dc_block']:iq-=np.mean(iq)
  if s['iq_balance']:
   re=iq.real;im=iq.imag;im=im-float(np.dot(re,im)/(np.dot(re,re)+1e-12))*re;im*=np.sqrt(np.mean(re*re)/(np.mean(im*im)+1e-12));iq=re+1j*im
  audio={};levels={}
  for c in s['channels']:
   demod=self.demods.get(c['id'])
   if demod is None or demod.c!=c or demod.rate!=s['sample_rate']:demod=Demod(c,s['sample_rate']);self.demods[c['id']]=demod
   audio[c['id']],levels[c['id']]=demod.run(iq,s['center_frequency'])
  spectrum=None
  if time.monotonic()-self.fft_time>=.1:
   self.fft_time=time.monotonic();n=s['fft_size'];x=iq[:n]
   if len(x)==n:
    z=20*np.log10(np.maximum(np.abs(np.fft.fftshift(np.fft.fft(x*np.hanning(n))))/(n/2),1e-8))
    if self.fft_smoothed is None or len(self.fft_smoothed)!=n:self.fft_smoothed=z
    else:self.fft_smoothed=s['fft_average']*self.fft_smoothed+(1-s['fft_average'])*z
    spectrum=np.round(self.fft_smoothed,1).tolist()
  mixed=np.zeros(max(map(len,audio.values())),np.float32)
  for y in audio.values():mixed[:len(y)]+=y
  pcm=(np.clip(mixed,-1,1)*32767).astype('<i2').tobytes()
  return pcm,audio,levels,spectrum
 async def run(self):
  try:
   while self.running:
    tick=time.monotonic()
    if self.source=='recording':
     f=self.playback['file'];raw=f.read(65536)
     if not raw:
      if self.playback['loop']:f.seek(0);self.demods={};continue
      break
     if len(raw)%2:raw=raw[:-1]
     self.playback['position']=f.tell()/(self.state['sample_rate']*2)
    else:raw=await asyncio.wait_for(self.reader.readexactly(65536),5)
    self.bytes+=len(raw);s=copy.deepcopy(self.state)
    pcm,audio,self.levels,fft=await asyncio.to_thread(self.process,raw,s)
    self.last_audio=pcm
    for rid,rec in list(self.recordings.items()):
     if shutil.disk_usage(self.data).free<256*1024*1024:
      rec['meta']['error']='Storage reserve reached';await self.stop_recording(rid,'system');continue
     if rec['meta']['kind']=='iq':rec['file'].write(raw)
     else:
      y=audio.get(rec['meta']['channel_id']);
      if y is not None:rec['file'].writeframesraw((y*32767).astype('<i2').tobytes())
     rec['meta']['bytes']+=len(raw) if rec['meta']['kind']=='iq' else len(y)*2 if y is not None else 0
     if rec['until'] and time.monotonic()>=rec['until']:await self.stop_recording(rid,'timer')
    await self.publish(pcm)
    if fft is not None:
     self.last_fft={'type':'spectrum','bins':fft,'center_frequency':s['center_frequency'],'sample_rate':s['sample_rate'],'levels':self.levels,'captures':[{'id':x['meta']['id'],'bytes':x['meta']['bytes']}for x in self.recordings.values()],'playback':{k:v for k,v in (self.playback or {}).items()if k!='file'}};await self.publish(self.last_fft)
    if self.source=='recording':await asyncio.sleep(max(0,len(raw)/(s['sample_rate']*2)-(time.monotonic()-tick)))
  except asyncio.CancelledError:pass
  except Exception as e:self.error=str(e) or type(e).__name__
  finally:
   self.running=False
   if self.writer:self.writer.close();self.writer=None
   for rid in list(self.recordings):await self.stop_recording(rid,'system')
   await self.notify('system','receiver_disconnected')
 @staticmethod
 def public_record(m):return {k:v for k,v in m.items() if k!='path'}
 def list_recordings(self):
  result=[]
  for p in self.record_dir.glob('*.json'):
   try:
    m=json.loads(p.read_text());f=self.record_dir/m['filename'];m['bytes']=f.stat().st_size;result.append(self.public_record(m))
   except (OSError,ValueError,KeyError):pass
  for rec in self.recordings.values():
   result=[x for x in result if x['id']!=rec['meta']['id']];result.append(self.public_record(rec['meta']))
  return sorted(result,key=lambda x:x['started'],reverse=True)
 async def record(self,kind,duration=0,channel_id='vfo1',actor='dashboard'):
  if kind not in ['audio','iq']:raise ValueError('Choose audio or iq')
  if not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<0:raise ValueError('Invalid duration')
  if not self.running:raise ValueError('Start the receiver before recording')
  if channel_id not in [x['id'] for x in self.state['channels']]:raise ValueError('VFO not found')
  rid=uuid.uuid4().hex;stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S');name=f'{stamp}-{self.state["center_frequency"]}-{rid[:6]}.'+('cu8' if kind=='iq' else 'wav');path=self.record_dir/name
  if shutil.disk_usage(self.data).free<256*1024*1024:raise ValueError('Insufficient free storage')
  f=open(path,'wb') if kind=='iq' else wave.open(str(path),'wb')
  if kind=='audio':f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000)
  m={'id':rid,'kind':kind,'filename':name,'started':utc(),'status':'recording','bytes':0,'channel_id':channel_id,'settings':copy.deepcopy(self.state),'duration_requested':duration}
  (self.record_dir/(rid+'.json')).write_text(json.dumps(m))
  self.recordings[rid]={'file':f,'meta':m,'until':time.monotonic()+duration if duration else 0};await self.notify(actor,'record_'+kind);return self.public_record(m)
 async def stop_recording(self,rid,actor='dashboard'):
  r=self.recordings.pop(rid,None)
  if r is None:raise ValueError('Recording is not active')
  r['file'].close();m=r['meta'];m.update(status='completed' if actor!='system' else 'interrupted',ended=utc());m['bytes']=(self.record_dir/m['filename']).stat().st_size
  (self.record_dir/(rid+'.json')).write_text(json.dumps(m))
  if m['kind']=='iq':
   meta={'global':{'core:datatype':'cu8','core:sample_rate':m['settings']['sample_rate'],'core:version':'1.2.5','core:description':'RTL MCP baseband capture'},'captures':[{'core:sample_start':0,'core:frequency':m['settings']['center_frequency'],'core:datetime':m['started']}],'annotations':[]}
   (self.record_dir/(m['filename']+'.sigmf-meta')).write_text(json.dumps(meta))
  await self.notify(actor,'stop_recording');return self.public_record(m)
 async def scan(self,frequencies,dwell=1,threshold=-60,actor='mcp'):
  if self.recordings:raise ValueError('Stop recordings before scanning')
  if not isinstance(frequencies,(list,range)) or not frequencies:raise ValueError('Invalid scan frequencies')
  check=[frequencies[0],frequencies[-1]] if isinstance(frequencies,range) else frequencies
  if any(not isinstance(f,(int,float)) or not math.isfinite(f) or not 500000<=f<=1766000000 for f in check):raise ValueError('Invalid scan frequencies')
  if not .2<=dwell<=60 or not -150<=threshold<=0:raise ValueError('Invalid scan settings')
  if self.scan_task:self.scan_task.cancel()
  await self.start(actor);self.scan_state={'running':True,'index':0,'total':len(frequencies),'hits':[]}
  async def worker():
   try:
    for i,f in enumerate(frequencies):
     await self.tune(f,actor=actor);self.scan_state['index']=i+1;await asyncio.sleep(dwell)
     level=self.levels.get('vfo1',-150)
     if level>=threshold:self.scan_state['hits'].append({'frequency':f,'level':level,'time':utc()})
    self.scan_state['running']=False;await self.notify(actor,'scan_completed')
   except asyncio.CancelledError:pass
   except Exception as e:self.scan_state.update(running=False,error=str(e));await self.notify(actor,'scan_error')
  self.scan_task=asyncio.create_task(worker());return self.scan_state
