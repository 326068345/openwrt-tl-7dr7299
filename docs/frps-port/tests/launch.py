import os,sys,time,subprocess as sp, socket,json,re
from pathlib import Path
assert os.getpid()==1
root=Path('base')
def cmd(*a):return ['env','-i','PATH=/bin:/sbin:/usr/bin:/usr/sbin','LC_ALL=C','GOMAXPROCS=2','/usr/sbin/chroot','base',*a]
def run(*a,check=True):
 p=sp.run(cmd(*a),stdout=sp.PIPE,stderr=sp.PIPE,text=True,timeout=12)
 if p.stderr:print(a[0],'diagnostic',p.stderr[:380])
 if check and p.returncode:raise RuntimeError((a[0],p.returncode,p.stdout[:200]))
 return p.stdout
def start():
 bus=sp.Popen(cmd('/sbin/ubusd'))
 time.sleep(.25)
 proc=sp.Popen(cmd('/sbin/procd','-S'))
 time.sleep(.5)
 print('bus/procd',bus.poll(),proc.poll(),run('/bin/ubus','list').strip().splitlines()[:8])
if __name__=='__main__':
 print(run('/bin/sh','-c','echo guest; /sbin/uci get frps.common.bind_port; /usr/bin/frps -v'))
 start()
 print(run('/etc/init.d/frps','enabled',check=False))
 print(run('/bin/ubus','call','service','list','{"name":"frps"}'))
