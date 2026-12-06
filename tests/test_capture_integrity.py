import asyncio,copy,datetime,json,math,tempfile,time,unittest,uuid,wave
from pathlib import Path
from unittest.mock import AsyncMock
from engine import Radio,DEFAULT
from capture import CaptureFile,describe_capture
from scout import Scout

class CapturePipeline(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.temp=tempfile.TemporaryDirectory();self.r=Radio(self.temp.name,AsyncMock());self.r.state['sample_rate']=1024000
  self.r.state['channels'][0].update(mode='NFM',bandwidth=12500,filter_low=-6250,filter_high=6250)
  self.gate=asyncio.Event();self.clients=[];self.sent=bytearray();self.silent=False;self.final_packet=None
  async def source(reader,writer):
   self.clients.append(writer)
   try:
    writer.write(b'RTL0'+bytes(8));await writer.drain();await self.gate.wait();deadline=time.monotonic();n=0
    if self.final_packet is not None:
     await reader.readexactly(45);self.sent.extend(self.final_packet);writer.write(self.final_packet);await writer.drain();writer.write_eof();await reader.read();return
    while not writer.is_closing():
     if not self.silent:
      data=bytes([n%251,(n*3+7)%251])*32768;n+=1;self.sent.extend(data);writer.write(data);await writer.drain()
     deadline+=32768/1024000;await asyncio.sleep(max(0,deadline-time.monotonic()))
   except (ConnectionError,asyncio.CancelledError):pass
   finally:writer.close()
  self.server=await asyncio.start_server(source,'127.0.0.1',0)
  from unittest.mock import patch
  import os
  self.env=patch.dict(os.environ,{'RTL_HOST':'127.0.0.1','RTL_PORT':str(self.server.sockets[0].getsockname()[1])});self.env.start()
 async def asyncTearDown(self):
  await self.r.stop();self.server.close()
  for writer in self.clients:writer.close()
  await self.server.wait_closed();self.env.stop();self.temp.cleanup()
 async def until(self,fn,seconds=7):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   if fn():return
   await asyncio.sleep(.02)
  self.fail('Timed out waiting for capture state')
 async def test_iq_is_exact_and_contiguous_even_when_dsp_is_slower_than_source(self):
  original=self.r.process
  def slow(raw,settings):time.sleep(.08);return original(raw,settings)
  self.r.process=slow;await self.r.start();iq=await self.r.record('iq',1.6);audio=await self.r.record('audio',1.6);self.gate.set()
  await self.until(lambda:not self.r.recordings)
  im=self.r.capture_metadata(iq['id']);am=self.r.capture_metadata(audio['id']);data=(self.r.record_dir/im['filename']).read_bytes()
  expected=round(1.6*1024000)*2
  self.assertEqual(len(data),expected);self.assertEqual(data,bytes(self.sent[:expected]));self.assertEqual(im['status'],'completed');self.assertEqual(im['coverage_percent'],100)
  self.assertGreater(self.r.pipeline_stats['dsp_dropped_blocks'],0)
  self.assertEqual(am['status'],'incomplete');self.assertLess(am['coverage_percent'],100);self.assertGreater(am['dsp_dropped_source_samples'],0)
  with wave.open(str(self.r.record_dir/am['filename']),'rb')as file:self.assertEqual(file.getnframes(),am['captured_sample_count'])
 async def test_known_insufficient_storage_rejects_capture_before_creating_file(self):
  from types import SimpleNamespace
  from unittest.mock import patch
  self.r.running=True
  with patch('engine.shutil.disk_usage',return_value=SimpleNamespace(free=512*1024*1024,total=1024*1024*1024)):
   with self.assertRaisesRegex(ValueError,'Insufficient free storage'):await self.r.record('iq',1000)
  self.assertFalse(self.r.recordings);self.assertFalse(list(self.r.record_dir.glob('*.cu8')))
 async def test_wall_time_alone_never_completes_a_silent_source(self):
  self.silent=True;await self.r.start();record=await self.r.record('iq',.15);self.gate.set();await self.until(lambda:record['id']not in self.r.recordings)
  meta=self.r.capture_metadata(record['id']);self.assertEqual(meta['status'],'incomplete');self.assertEqual(meta['coverage_percent'],0);self.assertEqual(meta['payload_bytes'],0);self.assertEqual(meta['stop_reason'],'sample_shortfall')
 async def test_partial_tcp_tail_is_preserved_before_disconnection_is_reported(self):
  self.final_packet=bytes(range(250))*80;await self.r.start();record=await self.r.record('iq',1);self.gate.set()
  await self.until(lambda:record['id']not in self.r.recordings)
  meta=self.r.capture_metadata(record['id']);self.assertEqual((self.r.record_dir/meta['filename']).read_bytes(),self.final_packet);self.assertEqual(meta['payload_bytes'],20000);self.assertEqual(meta['status'],'interrupted');self.assertIn('partial TCP block',meta['error'])
 async def test_manual_iq_uses_same_direct_source_path(self):
  await self.r.start();record=await self.r.record('iq');self.gate.set();await asyncio.sleep(.35);meta=await self.r.stop_recording(record['id'])
  data=(self.r.record_dir/meta['filename']).read_bytes();self.assertEqual(data,bytes(self.sent[:len(data)]));self.assertGreater(len(data),1024000//2);self.assertEqual(meta['status'],'completed');self.assertEqual(meta['payload_bytes'],len(data))
 async def test_scheduled_capture_records_exact_requested_samples_and_reports_completion(self):
  scout=Scout(self.temp.name,self.r,AsyncMock(),True);scout.user_provider=lambda uid:{'id':'owner','role':'full'};await scout.start();self.gate.set()
  try:
   at=datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=.15)
   job=await scout.save_job({'at':at.isoformat(),'frequency':100000000,'mode':'NFM','bandwidth':12500,'kind':'iq','duration':.25,'user_id':'owner'})
   await self.until(lambda:scout.alert_state()['jobs'][0]['status']=='completed')
   assessed=scout.alert_state()['jobs'][0];meta=self.r.capture_metadata(assessed['recording_id'])
   self.assertEqual(meta['scheduled_job_id'],job['id']);self.assertEqual(meta['payload_bytes'],512000);self.assertEqual(meta['coverage_percent'],100);self.assertEqual(assessed['status'],'completed')
   started=datetime.datetime.fromisoformat(meta['started']);self.assertLess((started-at).total_seconds(),.25)
  finally:await scout.stop()

 async def test_dsp_failure_does_not_stop_raw_iq_capture(self):
  def fail(raw,settings):raise RuntimeError('simulated DSP failure')
  self.r.process=fail;await self.r.start();record=await self.r.record('iq',.15);self.gate.set();await self.until(lambda:record['id']not in self.r.recordings)
  meta=self.r.capture_metadata(record['id']);self.assertEqual(meta['status'],'completed');self.assertEqual(meta['payload_bytes'],307200);self.assertEqual((self.r.record_dir/meta['filename']).read_bytes(),bytes(self.sent[:307200]));self.assertTrue(self.r.running)
 async def test_cancellation_during_final_flush_does_not_leave_recording_metadata_stuck(self):
  await self.r.start();record=await self.r.record('iq',.125);capture=self.r.recordings[record['id']]['capture'];original=capture._close
  def slow_close():time.sleep(.08);original()
  capture._close=slow_close;writer=asyncio.create_task(self.r._append_capture(record['id'],bytes(256000)));await asyncio.sleep(.02);writer.cancel()
  with self.assertRaises(asyncio.CancelledError):await writer
  meta=self.r.capture_metadata(record['id']);self.assertEqual(meta['status'],'completed');self.assertEqual(meta['payload_bytes'],256000);self.assertNotIn(record['id'],self.r.recordings)

class CaptureMetadata(unittest.IsolatedAsyncioTestCase):
 async def test_finite_iq_and_audio_trim_to_exact_target_and_flush_headers(self):
  with tempfile.TemporaryDirectory()as d:
   for kind,rate in [('iq',1024000),('audio',48000)]:
    path=Path(d)/('capture.cu8'if kind=='iq'else 'capture.wav');capture=CaptureFile(path,kind,rate,.125);target=math.ceil(.125*rate)*2
    self.assertTrue(await capture.append(bytes(target+65536)));await capture.close()
    self.assertEqual(capture.payload_bytes,target)
    if kind=='iq':self.assertEqual(path.stat().st_size,target)
    else:
     with wave.open(str(path),'rb')as f:self.assertEqual(f.getnframes(),6000);self.assertEqual(f.getframerate(),48000)
 async def test_truncated_wav_cannot_look_complete_from_its_header(self):
  with tempfile.TemporaryDirectory()as d:
   path=Path(d)/'short.wav'
   with wave.open(str(path),'wb')as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000);f.writeframes(bytes(96000))
   with path.open('r+b')as f:f.truncate(48044)
   meta={'id':'test','kind':'audio','filename':path.name,'status':'completed','duration_requested':1,'settings':copy.deepcopy(DEFAULT)}
   checked=describe_capture(meta,path);self.assertEqual(checked['status'],'incomplete');self.assertTrue(checked['wav_header_mismatch']);self.assertEqual(checked['captured_sample_count'],24000);self.assertEqual(checked['sample_duration_seconds'],.5)
 async def test_existing_capture_file_is_never_overwritten(self):
  with tempfile.TemporaryDirectory()as d:
   path=Path(d)/'existing.cu8';path.write_bytes(b'preserve this original capture')
   with self.assertRaises(FileExistsError):CaptureFile(path,'iq',1024000,1)
   self.assertEqual(path.read_bytes(),b'preserve this original capture')
 async def test_legacy_false_complete_is_reassessed_without_modifying_original_files(self):
  with tempfile.TemporaryDirectory()as d:
   radio=Radio(d,AsyncMock());rid=uuid.uuid4().hex;path=radio.record_dir/(rid+'.cu8')
   with path.open('wb')as file:file.truncate(69730304)
   settings=copy.deepcopy(DEFAULT);settings['sample_rate']=1024000
   meta={'id':rid,'kind':'iq','filename':path.name,'started':'2026-01-01T00:00:00+00:00','ended':'2026-01-01T00:11:50+00:00','status':'completed','duration_requested':710,'settings':settings,'bytes':69730304};metadata=radio.record_dir/(rid+'.json');metadata.write_text(json.dumps(meta));before=metadata.read_bytes()
   row=radio.list_recordings()[0];self.assertEqual(row['status'],'incomplete');self.assertAlmostEqual(row['sample_duration_seconds'],34.048);self.assertLess(row['coverage_percent'],5);self.assertEqual(row['expected_payload_bytes'],1454080000)
   self.assertEqual(metadata.read_bytes(),before);self.assertEqual(path.stat().st_size,69730304)
   manual=describe_capture({**meta,'duration_requested':0},path);self.assertEqual(manual['status'],'incomplete');self.assertEqual(manual['expected_duration_basis'],'wall_clock_estimate')
   scout=Scout(d,radio,AsyncMock(),True);scout.state['jobs']=[{'id':'legacy','status':'completed','recording_id':rid}]
   self.assertEqual(scout.alert_state()['jobs'][0]['status'],'incomplete');await scout.tick();self.assertEqual(scout.state['jobs'][0]['status'],'incomplete');self.assertEqual(metadata.read_bytes(),before)

if __name__=='__main__':unittest.main()
