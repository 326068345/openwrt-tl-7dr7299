import os,sys,shutil
from pathlib import Path
os.chdir(sys.argv[1]);p=Path("base")
for d in [p,*p.rglob("*")]:
 if d.is_symlink():continue
 if d.is_dir(): d.chmod(0o755)
 elif d.is_file():
  d.chmod(0o755 if d.stat().st_mode & 0o100 else 0o644)
for name in 'bin/busybox bin/ubus sbin/ubusd sbin/uci sbin/validate_data sbin/procd usr/bin/frps usr/bin/jshn usr/bin/jsonfilter'.split():
 d=p/name; assert d.read_bytes()[:4]==b'\x7fELF'
 orig=p/'arm'/name
 orig.parent.mkdir(exist_ok=True,parents=True);orig.parent.chmod(0o755)
 d.rename(orig);shutil.copy2("runner",d);d.chmod(0o755)
for f in (p/'arm').rglob('*'):
 if f.is_dir():f.chmod(0o755)
for d in ('dev','tmp/run/ubus','tmp/lock','tmp/.uci','tmp/state','proc','sys','usr/sbin','etc/uci-defaults'):
 (p/d).mkdir(exist_ok=True,parents=True)
for x in ('null','urandom','random','zero'):(p/'dev'/x).touch()
for x in ('etc/rc.common','etc/init.d/frps','sbin/reload_config'):(p/x).chmod(0o755)
