"""Sample-counted captures and file-derived integrity, independent of live DSP."""
import asyncio,copy,datetime,json,math,os,time,wave
from pathlib import Path

def now_iso():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def describe_capture(meta,path=None):
 m=copy.deepcopy(meta);kind=m['kind'];rate=m['settings']['sample_rate']if kind=='iq'else 48000
 payload=m.get('payload_bytes')
 if path is not None and Path(path).exists():
  m['bytes']=Path(path).stat().st_size
  if m.get('status')!='recording':
   if kind=='iq':payload=m['bytes']
   else:
    try:
     with Path(path).open('rb')as raw:
      with wave.open(raw,'rb')as f:
       declared=f.getnframes()*f.getnchannels()*f.getsampwidth();available=max(0,m['bytes']-raw.tell());payload=min(declared,available);rate=f.getframerate()
       if declared!=available:
        m['wav_header_mismatch']=True
        if m.get('status')=='completed':m.update(stored_status='completed',status='incomplete',integrity_reason='wav_header_mismatch',error='WAV header and stored audio payload disagree.')
    except (OSError,EOFError,wave.Error):m.setdefault('error','Audio file header could not be read.')
 if payload is None:payload=max(0,m.get('bytes',0)-(44 if kind=='audio'else 0))
 if m.get('ended'):
  try:m['wall_duration_seconds']=round((datetime.datetime.fromisoformat(m['ended'])-datetime.datetime.fromisoformat(m['started'])).total_seconds(),6)
  except (ValueError,TypeError,KeyError):pass
 actual=payload//2;requested=m.get('duration_requested',0)or 0;expected=math.ceil(requested*rate)if requested else m.get('expected_sample_count',0)
 if not expected and not requested and m.get('wall_duration_seconds',0)>0:
  expected=round(m['wall_duration_seconds']*rate);m['expected_duration_basis']='wall_clock_estimate'
 m.update(payload_bytes=payload,captured_sample_count=actual,sample_duration_seconds=round(actual/rate,6),expected_sample_count=expected,expected_payload_bytes=expected*2 if expected else None)
 if expected:m.update(coverage_percent=round(min(100,actual/expected*100),4),missing_samples=max(0,expected-actual))
 else:m.update(coverage_percent=None,missing_samples=None)
 if m.get('ended'):
  try:m['wall_duration_seconds']=round((datetime.datetime.fromisoformat(m['ended'])-datetime.datetime.fromisoformat(m['started'])).total_seconds(),6)
  except (ValueError,TypeError):pass
 # Assess old "completed" metadata without rewriting the original file or payload.
 tolerance=m.get('completion_tolerance_samples',0)if m.get('capture_version',0)>=2 else max(65536,round(rate*.05))
 if m.get('status')=='completed'and expected and expected-actual>tolerance:
  m.update(stored_status='completed',status='incomplete',integrity_reason='sample_shortfall',error=f'Capture contains {actual/rate:.3f} seconds of {expected/rate:.3f} expected seconds ({actual/expected*100:.2f}%).')
 if m.get('status')=='completed'and actual==0:m.update(stored_status='completed',status='incomplete',integrity_reason='no_samples',error='No samples were captured.')
 m['integrity']='partial'if m.get('status')in ['incomplete','interrupted','stopped']else 'complete'if m.get('status')=='completed'else 'pending'
 return m

class CaptureFile:
 def __init__(self,path,kind,sample_rate,duration):
  self.path=Path(path);self.kind=kind;self.rate=sample_rate if kind=='iq'else 48000;self.target=math.ceil(duration*self.rate)if duration else 0
  self.payload_bytes=0;self.closed=False;self.lock=asyncio.Lock();self.raw=self.path.open('xb');self.file=wave.open(self.raw,'wb')if kind=='audio'else self.raw
  if kind=='audio':self.file.setnchannels(1);self.file.setsampwidth(2);self.file.setframerate(48000)
 async def _io(self,fn,*args):
  task=asyncio.create_task(asyncio.to_thread(fn,*args))
  try:return await asyncio.shield(task)
  except asyncio.CancelledError:
   await task;raise
 def _write(self,data):
  if self.kind=='audio':self.file.writeframesraw(data)
  else:
   view=memoryview(data)
   while view:
    count=self.file.write(view)
    if not count:raise OSError('Capture write made no progress')
    view=view[count:]
  self.payload_bytes+=len(data)
 async def append(self,data):
  async with self.lock:
   if self.closed:return False
   if self.target:data=data[:max(0,self.target*2-self.payload_bytes)]
   data=data[:len(data)//2*2]
   if data:await self._io(self._write,data)
   return bool(self.target and self.payload_bytes>=self.target*2)
 def _close(self):
  try:
   if self.kind=='audio':self.file.close()
   self.raw.flush();os.fsync(self.raw.fileno())
  finally:self.raw.close()
 async def close(self):
  async with self.lock:
   if not self.closed:
    self.closed=True;await self._io(self._close)

def save_metadata(directory,meta):
 path=Path(directory)/(meta['id']+'.json');tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(meta));tmp.replace(path)
