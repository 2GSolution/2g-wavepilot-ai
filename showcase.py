"""Anonymous, temporary browser sessions for an optional hosted showcase.

No physical receiver, uploaded files, real API key or persistent data volume.
Each visitor gets a separate app and generated RF source in a temporary folder.
"""
import asyncio,json,secrets,tempfile,time
from pathlib import Path
from types import SimpleNamespace
import aiohttp
from aiohttp import web

ROOT=Path(__file__).resolve().parent

class Showcase:
 def __init__(self,origin,ttl=1800,max_sessions=10):
  self.origin=origin.rstrip('/');self.ttl=ttl;self.max_sessions=max_sessions;self.sessions={};self.lock=asyncio.Lock();self.client=None;self.worker=None
 async def start(self,app):
  self.client=aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar(),auto_decompress=False,timeout=aiohttp.ClientTimeout(total=180));self.worker=asyncio.create_task(self.reap())
 async def close(self,app):
  if self.worker:self.worker.cancel()
  for token in list(self.sessions):await self.remove(token)
  if self.client:await self.client.close()
 async def remove(self,token):
  session=self.sessions.pop(token,None)
  if session:
   for ws in list(session['websockets']):await ws.close()
   await session['runner'].cleanup();session['folder'].cleanup()
 async def reap(self):
  try:
   while True:
    await asyncio.sleep(15)
    await self.expire_sessions()
  except asyncio.CancelledError:pass
 async def expire_sessions(self):
  now=time.monotonic()
  for token,s in list(self.sessions.items()):
   age=now-s['last_seen']
   if (not s['websockets']and age>min(30,self.ttl))or age>self.ttl:await self.remove(token)
 async def session(self,request):
  token=request.cookies.get('wavepilot_showcase','');session=self.sessions.get(token)
  if session:session['last_seen']=time.monotonic();return token,session
  async with self.lock:
   if len(self.sessions)>=self.max_sessions:raise web.HTTPServiceUnavailable(text='The demo is busy. Please try again shortly.')
   from wavepilot import create
   folder=tempfile.TemporaryDirectory(prefix='wavepilot-session-')
   args=SimpleNamespace(demo=True,origin=self.origin,port=8895,data_dir=folder.name,showcase_session=True,quiet=True)
   app=create(args);runner=web.AppRunner(app,shutdown_timeout=2)
   try:
    await runner.setup();site=web.TCPSite(runner,'127.0.0.1',0);await site.start();url='http://127.0.0.1:'+str(site._server.sockets[0].getsockname()[1])
    async with self.client.post(url+'/api/demo/session',json={},headers={'Origin':self.origin})as response:
     if response.status!=200:raise RuntimeError('Demo session initialization failed')
     cookie=response.cookies['rtl_session'].value
   except BaseException:await runner.cleanup();folder.cleanup();raise
   token=secrets.token_urlsafe(32);session={'url':url,'cookie':cookie,'runner':runner,'folder':folder,'last_seen':time.monotonic(),'websockets':set()};self.sessions[token]=session
   return token,session
 def cookie(self,response,token,request):
  response.headers['Cache-Control']='no-store'
  # In-flight responses from a discarded session must never overwrite a newer cookie.
  if request.cookies.get('wavepilot_showcase')!=token:response.set_cookie('wavepilot_showcase',token,httponly=True,secure=self.origin.startswith('https:'),samesite='Lax',path='/')
 async def route(self,request):
  if request.method=='HEAD'and request.path=='/':return web.Response(status=200,headers={'Content-Type':'text/html','Cache-Control':'no-store'})
  if request.path.startswith(('/mcp','/oauth/','/.well-known/')):return web.json_response({'error':'This is an isolated browser showcase. External MCP authorization belongs to your own normal-mode installation.','guide':'/docs/chatgpt-mcp.html'},status=403)
  if request.content_type.startswith('multipart/'):raise web.HTTPUnsupportedMediaType(text='File uploads are not part of the session demo.')
  if request.path.startswith('/api/push/'):raise web.HTTPForbidden(text='The session demo uses in-page alerts only.')
  if request.content_length and request.content_length>262144:raise web.HTTPRequestEntityTooLarge(max_size=262144,actual_size=request.content_length)
  if request.method=='POST'and request.headers.get('Origin')not in [None,self.origin]:raise web.HTTPForbidden()
  if request.path=='/api/showcase/reset'and request.method=='POST':
   await self.remove(request.cookies.get('wavepilot_showcase',''));response=web.json_response({'ok':True});response.del_cookie('wavepilot_showcase');return response
  existing=request.cookies.get('wavepilot_showcase','')
  if existing not in self.sessions and not(request.method=='GET'and request.path in ['/','/api/session']):
   # Only an intentional page/session bootstrap may allocate a visitor instance.
   # Stale API requests, closed websockets and favicons cannot consume new slots.
   status=409 if request.path.startswith(('/api/','/ws','/files/'))else 404
   return web.json_response({'error':'Your temporary demo session expired. Reload the page to start a fresh session.'if status==409 else 'Not found'},status=status,headers={'Cache-Control':'no-store'})
  body=await request.read()
  if request.path=='/api/command'and request.method=='POST':
   try:value=json.loads(body)
   except ValueError:raise web.HTTPBadRequest()
   if value.get('name')=='frequency_import':raise web.HTTPForbidden(text='File and preset uploads are disabled in the session demo. You can create and edit sample presets.')
  token,session=await self.session(request)
  headers={'Cookie':'rtl_session='+session['cookie']}
  for key in ['Content-Type','Origin','X-CSRF-Token','Authorization']:
   if key in request.headers:headers[key]=request.headers[key]
  if request.path.startswith('/files/'):
   for key in ['Range','If-Range']:
    if key in request.headers:headers[key]=request.headers[key]
  if request.path=='/ws':
   ws=web.WebSocketResponse(heartbeat=20);self.cookie(ws,token,request);await ws.prepare(request);session['websockets'].add(ws)
   try:
    async with self.client.ws_connect(session['url']+'/ws',headers=headers,heartbeat=20)as upstream:
     async def outgoing():
      async for message in ws:
       session['last_seen']=time.monotonic()
       if message.type==aiohttp.WSMsgType.TEXT:await upstream.send_str(message.data)
       elif message.type==aiohttp.WSMsgType.BINARY:await upstream.send_bytes(message.data)
     sender=asyncio.create_task(outgoing())
     try:
      async for message in upstream:
       if message.type==aiohttp.WSMsgType.TEXT:await ws.send_str(message.data)
       elif message.type==aiohttp.WSMsgType.BINARY:await ws.send_bytes(message.data)
     finally:sender.cancel()
   except (aiohttp.ClientError,ConnectionError):pass
   finally:session['websockets'].discard(ws)
   return ws
  async with self.client.request(request.method,session['url']+str(request.rel_url),data=body or None,headers=headers,allow_redirects=False)as upstream:
   if 'rtl_session'in upstream.cookies:session['cookie']=upstream.cookies['rtl_session'].value
   response_headers={k:v for k,v in upstream.headers.items()if k.lower()not in ['content-length','transfer-encoding','connection','set-cookie']}
   if request.path.startswith('/files/'):
    if 'Content-Length'in upstream.headers:response_headers['Content-Length']=upstream.headers['Content-Length']
    response=web.StreamResponse(status=upstream.status,headers=response_headers);self.cookie(response,token,request);await response.prepare(request)
    async for chunk in upstream.content.iter_chunked(65536):await response.write(chunk)
    await response.write_eof();return response
   data=await upstream.read()
   if request.path=='/'and upstream.status==200:data=data.replace(b'<html lang=',b'<html data-showcase="true" lang=',1)
   response=web.Response(body=data,status=upstream.status,headers=response_headers);self.cookie(response,token,request);return response
 def app(self):
  app=web.Application(client_max_size=262144);app.on_startup.append(self.start);app.on_cleanup.append(self.close)
  async def docs(request):return web.FileResponse(ROOT/'site/index.html')
  async def health(request):return web.json_response({'ok':True,'service':'wavepilot-showcase','temporary_sessions':True})
  app.router.add_get('/healthz',health);app.router.add_get('/docs/',docs);app.router.add_static('/docs/',ROOT/'site',show_index=False);app.router.add_static('/static/',ROOT/'web',show_index=False);app.router.add_route('*','/{path:.*}',self.route)
  return app
