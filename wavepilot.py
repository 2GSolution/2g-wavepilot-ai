"""Portable entry point. Demo samples never connect to a physical receiver."""
import argparse,asyncio,copy,datetime,json,os,time
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from aiohttp import web
from server import Service
from ai_advisor import AIAdvisor

async def simulated_source(reader,writer):
 import struct
 center=100000000;rate=1536000;n=0
 async def commands():
  nonlocal center,rate
  try:
   while True:
    code,value=struct.unpack('>BI',await reader.readexactly(5))
    if code==1:center=value
    elif code==2:rate=value
  except (asyncio.IncompleteReadError,ConnectionError):pass
 task=asyncio.create_task(commands())
 try:
  writer.write(b'RTL0'+bytes(8));await writer.drain();deadline=time.monotonic()
  while True:
   count=32768;t=(np.arange(count)+n)/rate;n+=count
   tone=(.3 if abs(100100000-center)<rate*.45 else 0)*np.exp(2j*np.pi*(100100000-center)*t+8j*np.sin(2*np.pi*700*t))
   tone+=.006*(np.random.default_rng(n).normal(size=count)+1j*np.random.default_rng(n+1).normal(size=count))
   raw=np.empty(count*2,np.uint8);raw[::2]=np.clip(tone.real*127.5+127.5,0,255);raw[1::2]=np.clip(tone.imag*127.5+127.5,0,255)
   writer.write(raw.tobytes());await writer.drain();deadline+=count/rate;await asyncio.sleep(max(0,deadline-time.monotonic()))
 except (ConnectionError,asyncio.CancelledError):pass
 finally:task.cancel();writer.close()

def seed_demo(service):
 now=datetime.datetime.now(datetime.timezone.utc);service.scout.settings.update(latitude=0,longitude=0,antenna='Demo dipole — simulated receiver',timezone='UTC')
 service.scout.forecast=[{'id':f'demo-pass-{i}','norad':90000+i,'name':('Weather data'if i%2==0 else 'FM audio')+f' · demo {i+1:02}','frequency':137100000 if i%2==0 else 100100000,'mode':'RAW'if i%2==0 else 'NFM','bandwidth':48000 if i%2==0 else 12500,'starts_at':(now+datetime.timedelta(minutes=i*3)).isoformat(),'peaks_at':(now+datetime.timedelta(minutes=i*3+4)).isoformat(),'ends_at':(now+datetime.timedelta(minutes=i*3+9)).isoformat(),'max_elevation':round(25+(i*13)%65,1),'azimuth_start':30,'azimuth_end':210,'orbital_age_days':0,'transmitter_mode':'LRPT'if i%2==0 else 'FM','requires_decoder':i%2==0,'requires_location':True,'source':'Simulated scenario · not an orbital prediction','status':'predicted'}for i in range(36)]
 # The names explicitly mark simulation; weather classification uses metadata.
 for row in service.scout.forecast:
  if row['mode']=='RAW':row['name']='METEOR · '+row['name']
 service.scout.updated=now.isoformat()

def create(args):
 demo=args.demo or os.getenv('MODE','live')=='demo';origin=(args.origin or os.getenv('ORIGIN')or f'http://localhost:{args.port}').rstrip('/');parsed=urlsplit(origin)
 if parsed.scheme not in ['http','https']or not parsed.netloc or parsed.path not in ['', '/']or parsed.query or parsed.fragment:raise SystemExit('ORIGIN must be an absolute HTTP(S) origin, without a path.')
 data=Path(args.data_dir or os.getenv('DATA_DIR')or ('.local/demo'if demo else 'data')).resolve();data.mkdir(parents=True,exist_ok=True)
 if not demo and (data/'demo-only').exists():raise SystemExit('Choose a fresh data directory for normal mode. Demo data cannot become a real account.')
 service=Service(data,origin,development=parsed.scheme=='http',bootstrap=demo,offline=demo);service.demo=demo
 service.showcase=getattr(args,'showcase_session',False)
 if service.showcase:service.radio.state['sample_rate']=250000
 if demo:(data/'demo-only').touch();seed_demo(service)
 source_path=data/'source.json';source=json.loads(source_path.read_text())if source_path.exists()else {'host':os.getenv('RTL_HOST','127.0.0.1'),'port':int(os.getenv('RTL_PORT','1234'))}
 service.radio.source_host=source['host'];service.radio.source_port=source['port'];service.source_settings=source
 app=service.app()
 if demo:
  async def start(_):
   receiver=await asyncio.start_server(simulated_source,'127.0.0.1',0);app['demo_receiver']=receiver
   service.radio.source_host='127.0.0.1';service.radio.source_port=receiver.sockets[0].getsockname()[1]
   await service.radio.tune(100100000,'NFM',12500,'demo');await service.radio.start('demo')
   if not service.manager['bookmarks']:
    service.manager['groups']=['Demo audio','Demo data']
    for i,(name,freq,mode,width,group)in enumerate([('FM listening · demo',100100000,'NFM',12500,'Demo audio'),('Wide FM workspace · demo',100100000,'WFM',180000,'Demo audio'),('Weather IQ workspace · demo',137100000,'RAW',48000,'Demo data')]):
     profile=copy.deepcopy(service.radio.state);profile['center_frequency']=freq;profile['channels'][0].update(frequency=freq,mode=mode,bandwidth=width,filter_low=-width/2,filter_high=width/2)
     service.manager['bookmarks'].append({'id':f'demo-preset-{i}','name':name,'frequency':freq,'mode':mode,'bandwidth':width,'group':group,'profile':profile})
    service.save_manager()
  async def stop(_):app['demo_receiver'].close();await app['demo_receiver'].wait_closed()
  app.on_startup.append(start);app.on_cleanup.append(stop)
 if not getattr(args,'quiet',False):
  if service.auth.setup_required:print('First-run setup code: '+service.auth.state['setup_code'],flush=True)
  print(f'2G WavePilot AI · {"DEMO — simulated RF, OpenAI disconnected"if demo else "normal mode"}\nDashboard: {origin}/\nIntroduction & documentation: {origin}/docs/',flush=True)
 return app

def main():
 parser=argparse.ArgumentParser(description='2G WavePilot AI — AI-connected SDR workstation');parser.add_argument('--demo',action='store_true');parser.add_argument('--showcase',action='store_true');parser.add_argument('--port',type=int,default=int(os.getenv('PORT','8895')));parser.add_argument('--bind',default=os.getenv('BIND','127.0.0.1'));parser.add_argument('--origin');parser.add_argument('--data-dir');args=parser.parse_args()
 if args.showcase or os.getenv('MODE')=='showcase':
  from showcase import Showcase
  origin=args.origin or os.getenv('ORIGIN')or f'http://localhost:{args.port}';app=Showcase(origin,ttl=int(os.getenv('SHOWCASE_IDLE_SECONDS','1800')),max_sessions=int(os.getenv('SHOWCASE_MAX_SESSIONS','10'))).app()
  print(f'2G WavePilot AI · temporary per-visitor showcase\nDashboard: {origin}/\nDocumentation: {origin}/docs/',flush=True)
 else:app=create(args)
 web.run_app(app,host=args.bind,port=args.port,access_log=None)
if __name__=='__main__':main()
