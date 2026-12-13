"""Generate exactly three IPKs from the project's clean IPK templates and backported sources."""
from pathlib import Path
import io,tarfile,hashlib,os,subprocess as sp,sys,tempfile,shutil,re
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(*a,**kw):return sp.run(a,check=True,**kw)
tree,exe,po2lmo,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
files=Path(__file__).resolve().parent/'files'
src=tree/'rebuild/apps'
assert os.getuid()==0, 'Build only in a disposable root-owned workspace.'
assert exe.read_bytes()[:4]==b'\x7fELF' and exe.read_bytes()[18:20]==b'\xb7\x00'
if out == src or out.is_relative_to(src) or (out.exists() and any(out.iterdir())):
 raise SystemExit('Choose an empty output directory outside rebuild/apps')
out.mkdir(exist_ok=True,parents=True)
os.umask(0o022)
os.environ.update(SOURCE_DATE_EPOCH='1797379200',LC_ALL='C',TZ='UTC')
for pkg in ('frps','luci-app-frps','luci-i18n-frps-zh-cn'):
 old,=src.glob(pkg+'_*.ipk')
 assert sha(old)+'  '+old.name in (tree/'rebuild/apps.sha256').read_text()
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)/'pkg';d.mkdir()
  with tarfile.open(old) as ipk:
   for k,sub in [('control','CONTROL'),('data','.')]:
    with tarfile.open(fileobj=ipk.extractfile('./'+k+'.tar.gz')) as tar:
     tar.extractall(d/sub,filter='data')
  def put(f,path,mode):
   dst=d/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,dst);dst.chmod(mode)
  ctrl=d/'CONTROL/control';s=ctrl.read_text()
  version={'frps':'0.72.1-r3','luci-app-frps':'26.350.54000-r3','luci-i18n-frps-zh-cn':'26.350.54000-r2'}[pkg]
  s=re.sub('^Version: .*','Version: '+version,s,flags=re.M)
  s=re.sub('^SourceDateEpoch: .*','SourceDateEpoch: '+os.environ['SOURCE_DATE_EPOCH'],s,flags=re.M)
  s=re.sub('^Maintainer: .*','Maintainer: TL7299 local backport',s,flags=re.M)
  if pkg=='frps':
   assert 'Require-User: frps:frps' in s and 'ip-full' in s
   put(exe,'usr/bin/frps',0o755)
   for name,path,mode in [('frps.config','etc/config/frps',0o600),('frps.init','etc/init.d/frps',0o755),('frps.uci-defaults','etc/uci-defaults/frps',0o644),('95-frps','etc/hotplug.d/iface/95-frps',0o644)]:
    put(files/name,path,mode)
   put(files/'keep','lib/upgrade/keep.d/frps',0o644)
  elif pkg=='luci-app-frps':
   menu=d/'usr/share/luci/menu.d/luci-app-frps.json'
   assert '"path": "frps_v3"' in menu.read_text()
   alias=d/'www/luci-static/resources/view/frps_v3.js'
   assert alias.is_symlink() and os.readlink(alias)=='frps.js'
   put(files/'frps.js','www/luci-static/resources/view/frps.js',0o644)
  else:
   dest=d/'usr/lib/lua/luci/i18n/frps.zh-cn.lmo'
   run(po2lmo,files/'frps.po',dest)
   assert dest.stat().st_size>3000
  ctrl.write_text(s)
  run(tree/'scripts/ipkg-build',d,out)
