"""Validate locked package identities and local FRPS sources, without installing anything."""
import csv
import hashlib
import io
import json
import tarfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Run with Python assertions enabled")
base = Path(__file__).resolve().parent
port = base.parent / 'docs/frps-port/port'
with (base / 'app-versions.tsv').open() as f:
    versions = {row['Package']: row['Selected'] for row in csv.DictReader(f, delimiter='\t')}
installed = set((base / 'final-packages.txt').read_text().split())
assert len(installed) == 359 and versions.keys() <= installed
seen = set()
for ipk in sorted((base / 'apps').glob('*.ipk')):
    with tarfile.open(ipk) as archive:
        def members(part):
            return tarfile.open(fileobj=io.BytesIO(archive.extractfile('./' + part + '.tar.gz').read()))
        with members('control') as control:
            fields = dict(line.split(': ', 1) for line in control.extractfile('./control').read().decode().splitlines()
                          if ': ' in line and not line.startswith(' '))
        name = fields['Package']
        assert name not in seen and versions[name] == fields['Version'], ipk.name
        assert ipk.name == '_'.join(fields[k] for k in ('Package','Version','Architecture')) + '.ipk', ipk.name
        seen.add(name)
        if name not in ('frps', 'luci-app-frps', 'luci-i18n-frps-zh-cn'):
            continue
        with members('data') as data:
            def read(path):
                return data.extractfile('./' + path).read()
            if name == 'frps':
                assert fields['Require-User'] == 'frps:frps'
                for src,dest in [('frps.config','etc/config/frps'),('frps.init','etc/init.d/frps'),
                                 ('frps.uci-defaults','etc/uci-defaults/frps'),('95-frps','etc/hotplug.d/iface/95-frps'),
                                 ('keep','lib/upgrade/keep.d/frps')]:
                    assert (port / 'files' / src).read_bytes() == read(dest), dest
                assert hashlib.sha256(read('usr/bin/frps')).hexdigest() == '213f424044b228a7cce54f950b87423f428478c57a0cf179bcbdc41f20cd2c02'
            elif name == 'luci-app-frps':
                menu = json.loads(read('usr/share/luci/menu.d/luci-app-frps.json'))
                assert menu['admin/services/frps']['action']['path'] == 'frps_v3'
                view = 'www/luci-static/resources/view/'
                assert read(view+'frps.js') == (port/'files/frps.js').read_bytes()
                link = data.getmember('./'+view+'frps_v3.js')
                assert link.issym() and link.linkname == 'frps.js'
            else:
                assert hashlib.sha256(read('usr/lib/lua/luci/i18n/frps.zh-cn.lmo')).hexdigest() == 'f90aac2543eade37530e2819b4d0f7c3cfec6d3c165bfae086112f0e1321c939'
assert len(seen) == 57 and {'frps','luci-app-frps','luci-i18n-frps-zh-cn'} <= seen
baseline = set((base / 'base-packages.txt').read_text().split())
local = set((base / 'local-app-packages.txt').read_text().split())
assert len(baseline) == 287 and len(local) == 15
assert not seen & local and baseline < installed
assert installed - baseline == seen | local
assert set((base / 'requested-apps.txt').read_text().split()) <= installed - baseline
print('PASS: 57 IPKs, FRPS, LuCI menu, view alias and zh-cn catalog')
