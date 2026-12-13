from launch import *
import tomllib,shutil,hashlib
assert os.getpid()==1 and socket.if_nameindex()==[(1,'lo')]
os.umask(0o022)
case=sys.argv[1]
print('CASE',case)
def sh(code):return run('/bin/sh','-c',code)
def status():
 m=json.loads(run('/bin/ubus','call','service','list','{"name":"frps","verbose":true}'))
 return next(iter(m.get('frps',{}).get('instances',{}).values()),{})
def addr():
 sp.run(['ip','addr','add','192.0.2.1/32','dev','lo'],check=True)
def event():
 sh('INTERFACE=lan ACTION=ifup /sbin/hotplug-call iface')
def ports():
 return sorted(int(r.split()[1].split(':')[1],16) for k in ('tcp','tcp6') for r in Path('/proc/net/'+k).read_text().splitlines()[1:] if r.split()[3]=='0A')
def ensure(yes=True,dash=True):
 target=sorted([17500,17000]) if dash else [17000]
 for _ in range(60):
  if ports()==(target if yes else []):break
  time.sleep(.16)
 v=status();print('ports',ports(),'user',v.get('user'),'running',v.get('running'))
 assert bool(v.get('running'))==yes
 if not yes:assert not ports();return
 assert ports()==target and v['user']=='frps'
 uid=(root/'etc/passwd').read_text().split('\nfrps:x:')[1].split(':')[0]
 assert uid!='0'
 assert re.search(r'Uid:\s+(\d+)',Path('/proc/%d/status'%v['pid']).read_text())[1]==uid
 assert toml.stat().st_uid==int(uid) and toml.stat().st_mode&511==384
 parsed=tomllib.loads(toml.read_text())
 assert parsed['kcpBindPort']==17000 and parsed['bindPort']==17000
 assert ('webServer' in parsed)==dash
 assert any(int(r.split()[1].split(':')[1],16)==17000 for k in ('udp','udp6') for r in Path('/proc/net/'+k).read_text().splitlines()[1:])
 print('daemon nonroot, TOML 0600, KCP ok')
 return v['pid']
ini=root/'etc/config/frps'
toml=root/'tmp/etc/frps.toml'
marker=root/'tmp/run/frps.wait-lan'
link=root/'etc/rc.d/S99frps'
assert not link.is_symlink()
start()
if case!='firstboot':run('/bin/sh','/etc/uci-defaults/frps')
print('migration done',run('/sbin/uci','get','frps.@init[0].enabled').strip())
sample="frps_token='lab-fixture';frps_admin_pwd='only-example';. /sample"
if case=='normal':
 assert not (root/'tmp/etc').exists()
 sh(sample)
 print('link',link.is_symlink(),'marker',marker.is_file())
 assert link.is_symlink() and marker.exists()
 ensure(False)
 addr();event()
 print('toml',toml.exists())
 ensure()
if case=='normal':
 import http.client,base64
 for auth,code in [(False,401),(True,200)]:
  conn=http.client.HTTPConnection('192.0.2.1',17500,timeout=4)
  conn.request('GET','/static/',headers={'Authorization':'Basic '+base64.b64encode(b'admin:only-example').decode()} if auth else {})
  resp=conn.getresponse();body=resp.read()
  print('HTTP',resp.status,len(body))
  assert resp.status==code
  if auth:assert b'<script' in body
  conn.close()
 # Simulated appliance service behind a real client and server in a network namespace.
 import threading
 with socket.socket() as s:
  s.bind(('127.0.0.1',19255));s.listen();s.settimeout(14)
  def echo():
   c,_=s.accept()
   with c:c.sendall(c.recv(120))
  threading.Thread(target=echo,daemon=True).start()
  (root/'tmp/client.toml').write_text('serverAddr="127.0.0.1"\nserverPort=17000\nauth.token="lab-fixture"\n[[proxies]]\nname="isolated"\ntype="tcp"\nlocalIP="127.0.0.1"\nlocalPort=19255\nremotePort=16000\n')
  cli=sp.Popen(cmd('/usr/bin/frpc','-c','/tmp/client.toml'),stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
  try:
   for _ in range(60):
    if 16000 in ports():break
    time.sleep(.16)
   with socket.create_connection(('127.0.0.1',16000),timeout=5) as c:
    msg=os.urandom(24);c.sendall(msg);assert c.recv(200)==msg
   print('TCP proxy 16000 -> 19255 roundtrip ok')
  finally:
   cli.terminate();cli.wait(timeout=6)
if case=='repeat':
 addr()
 sh(sample);pid=ensure()
 before=ini.read_bytes()
 sh(sample);ensure()
 assert ini.read_bytes()==before and before.count(b'config init')==1
 assert not marker.exists()
 print('repeat stable')
 sh("uci set 'frps.@init[0].enabled=0';uci commit frps; /etc/init.d/frps reload")
 ensure(False)
 sh("uci set 'frps.@init[0].enabled=1';uci commit frps; /etc/init.d/frps reload")
 ensure()
if case=='empty':
 original=ini.read_bytes()
 sh('frps_token="";. /sample')
 assert not link.is_symlink() and ini.read_bytes()==original
 sh('/etc/init.d/frps start')
 ensure(False)
 sh("frps_token='sample';frps_admin_pwd='';. /sample")
 ensure(True,False)
if case=='legacy':
 addr();sh('cp /legacy /etc/config/frps; sh /legacy-sample >/dev/null; sh /etc/uci-defaults/frps')
 print('init sections',ini.read_text().count('config init'))
 assert ini.read_text().count('config init')==1 and 'dashboard_pwd' not in ini.read_text()
 sh('/etc/init.d/frps enable; /etc/init.d/frps start')
 ensure()
if case=='special':
 addr()
 tok="a'bc$$ !#;\\"+'x"123'
 import shlex
 line='frps_token='+shlex.quote(tok)+';frps_admin_pwd='+shlex.quote(tok)+';. /sample'
 p=sp.run(cmd('/bin/sh','-xc','set +x;'+line.replace(';. /sample',';set -x;. /sample')),capture_output=True,text=True,timeout=14)
 assert tok not in p.stderr and 'bc$$' not in p.stderr
 assert p.returncode==0
 assert run('/sbin/uci','get','frps.common.token').rstrip('\n')==tok
 ensure()
 doc=tomllib.loads(toml.read_text())
 assert doc['auth']['token']==tok==doc['webServer']['password']
 print('special credentials preserved without xtrace')
if case=='missing':
 addr();sh('sed -i "/^frps:/d" /etc/passwd')
 p=sp.run(cmd('/bin/sh','-c',sample),capture_output=True,timeout=9)
 assert p.returncode!=0 and not link.is_symlink()
 ensure(False)
if case=='cold':
 addr();sh(sample);ensure()
 sh('/etc/init.d/frps stop');ensure(False)
 toml.unlink(missing_ok=True)
 run('/etc/rc.d/S99frps','boot')
 ensure()
if case=='delayed':
 sh(sample);assert marker.exists()
 sh('INTERFACE=wan ACTION=ifup /sbin/hotplug-call iface')
 time.sleep(32)
 assert marker.exists()
 ensure(False);addr();event();ensure()
 sh('/etc/init.d/frps stop');event();ensure(False)
if case=='invalid':
 addr();sh(sample);ensure()
 old=toml.read_bytes()
 sh("uci set frps.common.bind_port=99999;uci commit frps; /etc/init.d/frps start")
 assert toml.read_bytes()==old
 assert not list((root/'tmp/etc').glob('.frps.*'))
 print('invalid port rejected; valid TOML preserved')
if case=='firstboot':
 boot=(root/'etc/init.d/boot').read_text()
 fn=boot[boot.index('uci_apply_defaults()'):boot.index('\nboot()')]
 script=root/'etc/uci-defaults/99-test-only'
 script.write_text(sample+'\n')
 sh(fn+'\nuci_apply_defaults\n')
 assert not script.exists() and link.is_symlink() and marker.exists()
 assert not (root/'etc/uci-defaults/frps').exists()
 assert ini.stat().st_mode&511==384
 ensure(False)
 addr();event();ensure()
if case=='conflict':
 addr()
 with socket.socket() as sock:
  sock.bind(('192.0.2.1',17500));sock.listen()
  sh(sample)
  for _ in range(40):
   if not status().get("running") and 17000 not in ports():break
   time.sleep(.2)
  print("collision",ports(),status().get("running"))
  assert 17000 not in ports() and not status().get('running')
  print('occupied dashboard port reproduced')
 time.sleep(5)
 ensure()
if case=='nocreds':
 addr();sh("uci set 'frps.@init[0].enabled=1';uci commit frps;/etc/init.d/frps start")
 ensure(False)
 sh("uci set frps.common.token=sample;uci set frps.common.admin_port=17500;uci commit frps;/etc/init.d/frps start")
 ensure(False)
 assert not toml.exists()
if case=='baduser':
 addr();sh(sample);ensure()
 sh('/etc/init.d/frps stop; sed -i "/^frps:/d" /etc/passwd;/etc/init.d/frps start')
 ensure(False)
print('PASS',case)
