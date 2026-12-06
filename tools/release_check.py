"""Check the distributable checkout, docs links and private-data exclusions."""
from pathlib import Path
import argparse,hashlib,ipaddress,json,re,zipfile
from urllib.parse import unquote,urlsplit

ROOT=Path(__file__).resolve().parents[1]
EXCLUDED={'.git','.venv','.local','data','__pycache__','.pytest_cache'}
LICENSE_SHA='ffcca38841adb694b6f380647e15f17c446a4d1656fed51a1e2041d064c94cc8'

def files():
 for p in ROOT.rglob('*'):
  relative=p.relative_to(ROOT)
  if any(part in EXCLUDED for part in relative.parts)or not p.is_file()or p.name=='.DS_Store':continue
  if p.name.startswith('.env')and p.name!='.env.example':continue
  yield p

def check():
 issues=[];paths=list(files())
 if hashlib.sha256((ROOT/'LICENSE').read_bytes()).hexdigest()!=LICENSE_SHA:issues.append('LICENSE differs from the approved unmodified PolyForm text.')
 for p in paths:
  rel=str(p.relative_to(ROOT))
  if p.is_symlink():issues.append(rel+': symbolic links are not distributable');continue
  if p.name in ['auth.json','ai-private.json','initial-access.txt','source.json']or p.suffix.lower()in ['.wav','.cu8','.pem','.key']:issues.append(rel+': runtime/private file')
  if p.suffix.lower()in ['.jpg','.jpeg','.png']:continue
  try:text=p.read_text()
  except UnicodeDecodeError:issues.append(rel+': unexpected binary');continue
  if re.search(r'sk-[A-Za-z0-9_-]{25,}',text):issues.append(rel+': possible API key')
  if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',text):issues.append(rel+': private key')
  if re.search(r'/(?:Users|Volumes)/',text):issues.append(rel+': host-specific absolute path')
  for match in re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b',text):
   try:address=ipaddress.ip_address(match)
   except ValueError:continue
   if address.is_private and not address.is_loopback and not address.is_unspecified:issues.append(rel+': private network address')
  if p.suffix in ['.md','.html']:
   links=re.findall(r'(?:href|src)="([^"#]+)"',text)if p.suffix=='.html'else re.findall(r'\]\(([^)]+)\)',text)
   for link in links:
    parsed=urlsplit(link)
    if parsed.scheme or parsed.netloc:continue
    link=unquote(parsed.path)
    if not link or link.startswith(('/','#')):continue
    if not (p.parent/link).exists():issues.append(rel+': missing local link '+link)
 return paths,sorted(set(issues))

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--archive',type=Path);args=parser.parse_args();paths,issues=check()
 if issues:
  print(json.dumps({'ok':False,'issues':issues},indent=2));raise SystemExit(1)
 if args.archive:
  args.archive.parent.mkdir(parents=True,exist_ok=True)
  with zipfile.ZipFile(args.archive,'w',compression=zipfile.ZIP_DEFLATED)as archive:
   for p in paths:archive.write(p,Path('2g-wavepilot-ai')/p.relative_to(ROOT))
 print(json.dumps({'ok':True,'distributable_files':len(paths),'license':'PolyForm Noncommercial 1.0.0 unchanged','excluded':sorted(EXCLUDED),'archive':str(args.archive)if args.archive else None},indent=2))
