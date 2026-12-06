"""Owner session and OAuth 2.1/PKCE authorization for the same account."""
import asyncio, base64, hashlib, hmac, json, logging, os, re, secrets, time
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from aiohttp import web, ClientSession

def token():return secrets.token_urlsafe(32)
def digest(t):return hashlib.sha256(t.encode()).hexdigest()
def password_hash(password,salt):return hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),350000).hex()
def allowed_redirect(s):
 if not isinstance(s,str):return False
 try:
  u=urlsplit(s)
  if not isinstance(s,str)or len(s)>2048 or not u.hostname or u.username or u.password or u.query or u.fragment:return False
  if u.port is not None and not 1<=u.port<=65535:return False
  # Redirect URIs are registered and matched exactly; they are never fetched.
  return u.scheme=='https'or u.scheme=='http'and u.hostname in ['localhost','127.0.0.1','::1']
 except ValueError:return False

class Auth:
 def __init__(self,data,origin,development=False,bootstrap=False):
  self.data=Path(data);self.origin=origin.rstrip('/');self.resource=self.origin+'/mcp';self.development=development
  self.path=self.data/'auth.json';self.sessions={};self.pending={};self.codes={};self.rates={}
  if self.path.exists():self.state=json.loads(self.path.read_text())
  elif bootstrap:
   password=token()[:24];salt=token();self.state={'username':'admin','salt':salt,'password_hash':password_hash(password,salt),'version':token(),'clients':{},'grants':{}}
   self.save();p=self.data/'initial-access.txt';p.write_text('URL: '+self.origin+'\nUsername: admin\nPassword: '+password+'\nChange credentials in dashboard settings.\n');p.chmod(0o600)
  else:self.state={'setup_code':token(),'users':{},'clients':{},'grants':{}};self.save()
  self.setup_lock=asyncio.Lock();self.sessions=self.state.get('sessions',{})
  if 'users' not in self.state:
   self.state['users']={'owner':{k:self.state[k]for k in ['username','salt','password_hash','version']}}
   self.state['users']['owner'].update(id='owner',role='full',enabled=True,owner=True,created=time.time())
   self.save()
 @property
 def setup_required(self):return not self.state.get('users')
 async def setup(self,r):
  self.allow(r,'setup',8)
  if not self.origin_ok(r):raise web.HTTPForbidden()
  async with self.setup_lock:
   if not self.setup_required:raise web.HTTPConflict(text='Setup is already complete.')
   b=await r.json();name=b.get('username','');password=b.get('password','');code=b.get('setup_code','')
   if not isinstance(code,str)or not hmac.compare_digest(code,self.state.get('setup_code','')):raise web.HTTPForbidden(text='The setup code is incorrect. Check the server console.')
   if not isinstance(name,str)or not re.fullmatch(r'[\w.@+-]{2,80}',name)or not isinstance(password,str)or not 10<=len(password)<=256:raise web.HTTPBadRequest(text='Choose a username and a password of at least 10 characters.')
   salt=token();version=token();hashed=await asyncio.to_thread(password_hash,password,salt)
   self.state.update(username=name,salt=salt,password_hash=hashed,version=version,users={'owner':{'id':'owner','username':name,'salt':salt,'password_hash':hashed,'version':version,'role':'full','enabled':True,'owner':True,'created':time.time()}});self.state.pop('setup_code',None);self.save()
  return web.json_response({'ok':True})
 def user(self,uid):
  u=self.state['users'].get(uid)
  return u if u and u.get('enabled',True) else None
 def public_user(self,u):return {k:u.get(k)for k in ['id','username','role','enabled','owner','created']}
 def describe(self,s):
  u=self.user(s.get('user_id','owner'))
  return {'authenticated':True,'user_id':u['id'],'username':u['username'],'role':u['role'],'owner':u.get('owner',False),'csrf':s['csrf']}
 def invalidate_user(self,uid):
  self.sessions={k:s for k,s in self.sessions.items()if s.get('user_id','owner')!=uid};self.state['sessions']=self.sessions
  self.state['grants']={k:g for k,g in self.state['grants'].items()if g.get('user_id','owner')!=uid}
 async def manage_users(self,r):
  current=self.session(r,r.method!='GET')
  if current['role']!='full':raise web.HTTPForbidden(text='viewer_read_only')
  if r.method=='GET':return web.json_response([self.public_user(u)for u in self.state['users'].values()])
  self.allow(r,'users',20);b=await r.json();op=b.get('action','save');uid=b.get('id');u=self.state['users'].get(uid)if uid else None
  if op=='delete':
   if not u:raise web.HTTPNotFound(text='user_not_found')
   if u.get('owner'):raise web.HTTPBadRequest(text='owner_account_protected')
   self.invalidate_user(uid);del self.state['users'][uid];self.save();return web.json_response({'deleted':uid})
  if op!='save':raise web.HTTPBadRequest(text='invalid_user_action')
  name=b.get('username',u['username']if u else '');role=b.get('role',u['role']if u else 'viewer');enabled=b.get('enabled',u.get('enabled',True)if u else True);password=b.get('password','')
  if not isinstance(name,str)or not re.fullmatch(r'[\w.@+-]{2,80}',name)or role not in ['full','viewer']or not isinstance(enabled,bool):raise web.HTTPBadRequest(text='invalid_user_fields')
  if any(x['username'].casefold()==name.casefold()and x['id']!=uid for x in self.state['users'].values()):raise web.HTTPBadRequest(text='username_exists')
  if u and u.get('owner')and (role!='full'or not enabled or current['user_id']!=uid):raise web.HTTPBadRequest(text='owner_account_protected')
  if password and (not isinstance(password,str)or not 10<=len(password)<=256)or not u and not password:raise web.HTTPBadRequest(text='password_length')
  if u and u.get('owner')and password:raise web.HTTPBadRequest(text='use_account_password_change')
  if not u:uid=token()[:20];u={'id':uid,'owner':False,'created':time.time()}
  if password:
   salt=token();u.update(salt=salt,password_hash=await asyncio.to_thread(password_hash,password,salt))
  u.update(username=name,role=role,enabled=enabled,version=token());self.invalidate_user(uid);self.state['users'][uid]=u
  if u.get('owner'):self.state['username']=name;self.state['version']=u['version']
  self.save();return web.json_response(self.public_user(u))
 def save(self):
  tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(self.state));tmp.chmod(0o600);tmp.replace(self.path)
 def allow(self,r,kind,limit=15):
  # Only the trusted reverse proxy may supply this header. Direct access gets its own peer.
  peer=r.headers.get('X-Forwarded-For',r.remote or '') if r.remote in ['127.0.0.1','::1'] else r.remote
  now=time.time();key=(peer,kind);self.rates={k:[x for x in v if now-x<60] for k,v in self.rates.items() if v and now-v[-1]<60}
  v=self.rates.setdefault(key,[])
  if len(v)>=limit or len(self.rates)>2048:raise web.HTTPTooManyRequests(text='Too many attempts; retry in one minute')
  v.append(now)
 def origin_ok(self,r):return r.headers.get('Origin') in [None,self.origin] or self.development and r.headers.get('Origin','').startswith('http://127.0.0.1:')
 def session(self,r,write=False):
  key=digest(r.cookies.get('rtl_session',''));s=self.sessions.get(key);u=self.user(s.get('user_id','owner'))if s else None
  if not s or not u or s['until']<time.time()or s['version']!=u['version']:raise web.HTTPUnauthorized(text='sign_in_required')
  if not self.origin_ok(r)or write and not hmac.compare_digest(r.headers.get('X-CSRF-Token',''),s['csrf']):raise web.HTTPForbidden(text='invalid_request_origin_or_csrf')
  return {**s,'user_id':u['id'],'role':u['role'],'username':u['username']}
 async def login(self,r):
  self.allow(r,'login')
  if not self.origin_ok(r):raise web.HTTPForbidden()
  b=await r.json();username=b.get('username','');password=b.get('password','')
  if not isinstance(password,str)or len(password)>1024 or not isinstance(username,str):raise web.HTTPBadRequest()
  u=next((x for x in self.state['users'].values()if x['username'].casefold()==username.casefold()),None)
  expected=u or self.state['users'].get('owner')
  if expected is None:raise web.HTTPUnauthorized(text='Complete first-run setup first.')
  good=await asyncio.to_thread(password_hash,password,expected['salt'])
  if not u or not u.get('enabled',True)or not hmac.compare_digest(good,u['password_hash']):raise web.HTTPUnauthorized(text='incorrect_credentials')
  key=token();csrf=token();self.sessions[digest(key)]={'csrf':csrf,'user_id':u['id'],'version':u['version'],'until':time.time()+86400*7}
  self.sessions={k:v for k,v in self.sessions.items()if v['until']>time.time()};self.state['sessions']=self.sessions;self.save()
  result=web.json_response(self.describe(self.sessions[digest(key)]));result.set_cookie('rtl_session',key,httponly=True,secure=not self.development,samesite='Lax',max_age=86400*7,path='/');return result
 async def change(self,r):
  current=self.session(r,True);u=self.user(current['user_id']);self.allow(r,'account',8);b=await r.json()
  if not isinstance(b.get('current_password'),str)or not isinstance(b.get('username'),str)or not isinstance(b.get('password'),str):raise web.HTTPBadRequest(text='complete_account_fields')
  value=await asyncio.to_thread(password_hash,b['current_password'],u['salt'])
  if not hmac.compare_digest(value,u['password_hash']):raise web.HTTPForbidden(text='current_password_incorrect')
  if not re.fullmatch(r'[\w.@+-]{2,80}',b['username'])or not 10<=len(b['password'])<=256:raise web.HTTPBadRequest(text='invalid_account_fields')
  if any(x['username'].casefold()==b['username'].casefold()and x['id']!=u['id']for x in self.state['users'].values()):raise web.HTTPBadRequest(text='username_exists')
  salt=token();value=await asyncio.to_thread(password_hash,b['password'],salt);u.update(username=b['username'],salt=salt,password_hash=value,version=token());self.invalidate_user(u['id'])
  if u.get('owner'):self.state.update({k:u[k]for k in ['username','salt','password_hash','version']})
  self.save();return web.json_response({'ok':True,'sign_in_again':True})
 def identity(self,bearer):
  v=self.state['grants'].get(digest(bearer));u=self.user(v.get('user_id','owner'))if v else None
  if v and u and v['kind']=='access'and v['until']>time.time()and v['version']==u['version']and v['resource']==self.resource:
   role=u['role']if v.get('scope','sdr')=='sdr'else 'viewer'
   return {**v,'user_id':u['id'],'username':u['username'],'role':role}
  return None
 def require_mcp(self,r):
  auth=r.headers.get('Authorization','');v=self.identity(auth[7:]) if auth.startswith('Bearer ') else None
  if not v:raise web.HTTPUnauthorized(headers={'WWW-Authenticate':'Bearer resource_metadata="'+self.origin+'/.well-known/oauth-protected-resource/mcp", scope="sdr"'},text='Authorization required')
  if not self.origin_ok(r):raise web.HTTPForbidden()
  return v
 async def client(self,client_id):
  c=self.state['clients'].get(client_id)
  if c:return c
  u=urlsplit(client_id)
  trusted={'chatgpt.com','claude.ai','claude.com','gemini.google.com'}
  if u.scheme!='https'or u.netloc not in trusted or u.query or u.fragment or not u.path.endswith('.json'):return None
  try:
   async with ClientSession() as s:
    async with s.get(client_id,allow_redirects=False,timeout=6) as r:
     if r.status!=200 or r.content_length and r.content_length>65536:return None
     chunks=[];size=0
     async for chunk in r.content.iter_chunked(8192):
      size+=len(chunk)
      if size>65536:return None
      chunks.append(chunk)
     raw=b''.join(chunks)
     c=json.loads(raw)
     if c.get('client_id')!=client_id or not c.get('redirect_uris') or not all(allowed_redirect(x) for x in c['redirect_uris']):return None
     if c.get('token_endpoint_auth_method')!='none' and 'none'not in c.get('token_endpoint_auth_methods_supported',[]):return None
     if len(self.state['clients'])>=256:return None
     self.state['clients'][client_id]=c;self.save();return c
  except Exception as e:
   logging.getLogger('rtlmcp.oauth').warning('MCP client metadata HTTPS fetch failed: %s',type(e).__name__)
   raise web.HTTPBadGateway(text='chatgpt_client_metadata_unavailable'if u.netloc=='chatgpt.com'else 'mcp_client_metadata_unavailable') from e
 async def handle(self,r):
  p=r.path
  if p.startswith('/.well-known/oauth-protected-resource'):
   return web.json_response({'resource':self.resource,'resource_name':'2G WavePilot AI','authorization_servers':[self.origin],'scopes_supported':['sdr','sdr:listen'],'bearer_methods_supported':['header']})
  if p=='/.well-known/oauth-authorization-server':
   return web.json_response({'issuer':self.origin,'authorization_endpoint':self.origin+'/oauth/authorize','token_endpoint':self.origin+'/oauth/token','registration_endpoint':self.origin+'/oauth/register','revocation_endpoint':self.origin+'/oauth/revoke','response_types_supported':['code'],'grant_types_supported':['authorization_code','refresh_token'],'code_challenge_methods_supported':['S256'],'token_endpoint_auth_methods_supported':['none'],'scopes_supported':['sdr','sdr:listen'],'client_id_metadata_document_supported':True,'authorization_response_iss_parameter_supported':True})
  if p=='/oauth/register' and r.method=='POST':
   self.allow(r,'register');b=await r.json();redirects=b.get('redirect_uris',[])
   if not isinstance(redirects,list) or not 1<=len(redirects)<=8 or not all(isinstance(x,str) and allowed_redirect(x) for x in redirects) or b.get('token_endpoint_auth_method','none')!='none':raise web.HTTPBadRequest(text='invalid_client_metadata')
   if any(x not in ['authorization_code','refresh_token'] for x in b.get('grant_types',[])) or any(x!='code' for x in b.get('response_types',[])):raise web.HTTPBadRequest(text='invalid_client_metadata')
   name=str(b.get('client_name','MCP client'))[:100]
   for cid,c in self.state['clients'].items():
    if c.get('redirect_uris')==redirects and c.get('client_name')==name:break
   else:
    if len(self.state['clients'])>=256:raise web.HTTPTooManyRequests()
    cid=token();c={'client_id':cid,'client_name':name,'redirect_uris':redirects,'token_endpoint_auth_method':'none','grant_types':['authorization_code','refresh_token'],'response_types':['code']};self.state['clients'][cid]=c;self.save()
   return web.json_response(c,status=201)
  if p=='/oauth/authorize' and r.method=='GET':
   self.allow(r,'authorize',30);q=dict(r.query);c=await self.client(q.get('client_id',''))
   scopes=q.get('scope','').split() or ['sdr']
   if not c or q.get('redirect_uri')not in c['redirect_uris'] or q.get('response_type')!='code' or q.get('code_challenge_method')!='S256' or not re.fullmatch(r'[A-Za-z0-9_-]{43}',q.get('code_challenge','')) or q.get('resource')!=self.resource or not set(scopes)<=set(['sdr','sdr:listen']) or len(q.get('state',''))>2048:raise web.HTTPBadRequest(text='invalid_authorization_request')
   q['scope']=' '.join(scopes)
   self.pending={k:v for k,v in self.pending.items() if v['until']>time.time()}
   if len(self.pending)>=128:raise web.HTTPTooManyRequests()
   nonce=token();browser=token();self.pending[nonce]={'query':q,'browser':digest(browser),'until':time.time()+600}
   result=web.HTTPFound('/?connect='+nonce);result.set_cookie('rtl_link',browser,secure=not self.development,httponly=True,samesite='Lax',max_age=600,path='/');raise result
  if p=='/oauth/pending'and r.method=='GET':
   self.session(r);v=self.pending.get(r.query.get('request',''))
   if not v or v['until']<time.time()or not hmac.compare_digest(v['browser'],digest(r.cookies.get('rtl_link',''))):raise web.HTTPBadRequest(text='Link expired; connect again')
   c=await self.client(v['query']['client_id']);return web.json_response({'client_name':c.get('client_name','MCP client'),'redirect_uri':v['query']['redirect_uri'],'scope':v['query']['scope']})
  if p=='/oauth/approve' and r.method=='POST':
   identity=self.session(r,True);b=await r.json();nonce=b.get('request');v=self.pending.get(nonce)
   if not v or v['until']<time.time() or not hmac.compare_digest(v['browser'],digest(r.cookies.get('rtl_link',''))):raise web.HTTPBadRequest(text='Link expired; connect again')
   # OAuth scope identifies this service; effective actions are bounded by the
   # user's live role. Never return an unrequested scope to a ChatGPT client.
   q=v['query'];q['scope']='sdr'if 'sdr'in q.get('scope','sdr').split()else 'sdr:listen';response={'state':q.get('state',''),'iss':self.origin}
   if b.get('allow')is True:
    code=token();self.codes={k:v for k,v in self.codes.items() if v['until']>time.time()};self.codes[digest(code)]={'query':q,'until':time.time()+120,'version':self.user(identity['user_id'])['version'],'user_id':identity['user_id']};response['code']=code
   else:response['error']='access_denied'
   del self.pending[nonce];return web.json_response({'redirect':q['redirect_uri']+'?'+urlencode(response)})
  if p=='/oauth/token' and r.method=='POST':
   self.allow(r,'token',120);b=await r.post();cid=b.get('client_id','');resource=b.get('resource','')
   if resource!=self.resource:raise web.HTTPBadRequest(text='invalid_target')
   family=token();uid='owner';scope='sdr'
   if b.get('grant_type')=='authorization_code':
    key=digest(b.get('code',''));v=self.codes.get(key);verifier=b.get('code_verifier','')
    if not v or v['until']<time.time() or (not self.user(v.get('user_id','owner'))or v['version']!=self.user(v.get('user_id','owner'))['version']) or v['query']['client_id']!=cid or v['query']['redirect_uri']!=b.get('redirect_uri') or not re.fullmatch(r'[A-Za-z0-9._~-]{43,128}',verifier) or not hmac.compare_digest(base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('='),v['query']['code_challenge']):raise web.HTTPBadRequest(text='invalid_grant')
    uid=v.get('user_id','owner');scope=v['query'].get('scope','sdr');del self.codes[key]
   elif b.get('grant_type')=='refresh_token':
    key=digest(b.get('refresh_token',''));v=self.state['grants'].get(key)
    if not v or v['kind']!='refresh' or v['until']<time.time() or v['client_id']!=cid or (not self.user(v.get('user_id','owner'))or v['version']!=self.user(v.get('user_id','owner'))['version']):raise web.HTTPBadRequest(text='invalid_grant')
    uid=v.get('user_id','owner');scope=v.get('scope','sdr');family=v['family']
    if v.get('used'):
     self.state['grants']={k:g for k,g in self.state['grants'].items() if g['family']!=family};self.save();raise web.HTTPBadRequest(text='invalid_grant')
    v['used']=True
   else:raise web.HTTPBadRequest(text='unsupported_grant_type')
   access=token();refresh=token();now=time.time();self.state['grants']={k:g for k,g in self.state['grants'].items() if g['until']>now}
   for raw,kind,ttl in [(access,'access',3600),(refresh,'refresh',86400*30)]:self.state['grants'][digest(raw)]={'kind':kind,'until':now+ttl,'client_id':cid,'version':self.user(uid)['version'],'user_id':uid,'scope':scope,'resource':resource,'family':family,'created':now}
   self.save();return web.json_response({'access_token':access,'refresh_token':refresh,'token_type':'Bearer','expires_in':3600,'scope':scope},headers={'Cache-Control':'no-store'})
  if p=='/oauth/revoke' and r.method=='POST':
   b=await r.post();v=self.state['grants'].get(digest(b.get('token','')))
   if v and v['client_id']==b.get('client_id'):self.state['grants']={k:g for k,g in self.state['grants'].items() if g['family']!=v['family']};self.save()
   return web.json_response({})
  raise web.HTTPNotFound()
