"""Verify the final upgrade image using tools built in the clean work directory."""
import argparse
import json
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__:
    raise SystemExit("Run with Python assertions enabled")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('release', type=Path)
parser.add_argument('profile', nargs='?', choices=('base', 'full'), default='base')
args = parser.parse_args()
full = args.profile == 'full'
root = Path.cwd()
release = args.release
stem, = release.glob('*-squashfs-sysupgrade.itb')
recovery, = release.glob('*-initramfs-recovery.itb')
manifest, = release.glob('*.manifest')
subprocess.run([sys.executable, 'rebuild/check-fit.py', stem, recovery], check=True)
rows = manifest.read_text().splitlines()
packages = dict(row.split(' - ', 1) for row in rows)
count = 359 if full else 287
package_list = 'final-packages.txt' if full else 'base-packages.txt'
expected = set((Path('rebuild') / package_list).read_text().split())
assert len(rows) == len(packages) == len(expected) == count
assert packages.keys() == expected, (packages.keys() - expected, expected - packages.keys())
requested = set(Path('rebuild/requested-apps.txt').read_text().split())
if full:
    assert requested <= expected
else:
    assert not requested & expected
driver_makefile = Path('package/mtk/drivers/mt_wifi7/Makefile').read_text().splitlines()
driver_version = next(line.split(':=')[1] for line in driver_makefile if line.startswith('PKG_VERSION:='))
assert packages['kmod-mt_wifi7'].endswith('.' + driver_version + '-r1')
if full:
    for line in Path('rebuild/app-versions.tsv').read_text().splitlines()[1:]:
        name, _, version = line.split('\t')
        assert packages[name] == version, (name, packages[name], version)
revision = Path('version').read_text().strip()
assert revision.endswith('-' + args.profile), (revision, args.profile)
metadata = json.loads((release / 'metadata.json').read_text())
assert metadata['version']['revision'] == revision
assert 'tplink,tl-7dr7299-v1' in metadata['supported_devices']
data = stem.read_bytes()
with tempfile.TemporaryDirectory() as temp:
    sq = Path(temp) / 'root.squashfs'
    sq.write_bytes(data[data.index(b'hsqs'):])
    tool = root / 'staging_dir/host/bin/unsquashfs4'
    def cat(path):
        return subprocess.check_output([tool, '-cat', sq, path])
    status = cat('usr/lib/opkg/status').decode()
    installed = {}
    for block in status.strip().split('\n\n'):
        fields = dict(line.split(': ', 1) for line in block.splitlines() if ': ' in line and not line.startswith(' '))
        if 'Package' in fields:
            assert fields['Status'].endswith(' installed'), fields['Package']
            installed[fields['Package']] = fields['Version']
    assert installed == packages
    assert revision.encode() in cat('etc/openwrt_release')
    assert cat('sbin/smp.sh') == Path('package/mtk/applications/mtk-smp/files/smp.sh').read_bytes()
    assert cat('etc/config/dropbear') == Path('package/network/services/dropbear/files/dropbear.config').read_bytes()
    assert b"option Interface 'lan'" in cat('etc/config/dropbear')
    paths = {line.partition('squashfs-root/')[2] for line in subprocess.check_output([tool, '-ls', sq], text=True).splitlines()}
    assert not any(path.startswith('etc/uci-defaults/') and path.endswith('-init')
                   for path in paths)
    services = {'ddns', 'etherwake', 'frps', 'miniupnpd', 'nikki', 'openvpn', 'swanctl'}
    started = {Path(p).name[3:] for p in paths if p.startswith('etc/rc.d/S')}
    assert not services & started, services & started
    if full:
        assert packages['frps'] == '0.72.1-r3'
        assert packages['luci-app-frps'] == '26.350.54000-r3'
        assert packages['luci-i18n-frps-zh-cn'] == '26.350.54000-r2'
        assert hashlib.sha256(cat('usr/bin/frps')).hexdigest() == '213f424044b228a7cce54f950b87423f428478c57a0cf179bcbdc41f20cd2c02'
        assert hashlib.sha256(cat('usr/lib/lua/luci/i18n/frps.zh-cn.lmo')).hexdigest() == 'f90aac2543eade37530e2819b4d0f7c3cfec6d3c165bfae086112f0e1321c939'
        menu = json.loads(cat('usr/share/luci/menu.d/luci-app-frps.json'))
        assert menu['admin/services/frps']['action']['path'] == 'frps_v3'
        alias = 'www/luci-static/resources/view/frps_v3.js -> frps.js'
        listing = subprocess.check_output([tool, '-ll', sq], text=True)
        assert any(row.endswith('/' + alias) for row in listing.splitlines())
        assert 'etc/hotplug.d/iface/95-frps' in paths
        assert 'etc/uci-defaults/frps' in paths
        assert any(row.startswith(b'frps:') and int(row.split(b':')[2])>0 for row in cat('etc/passwd').splitlines())
        assert any(row.startswith(b'frps:') and int(row.split(b':')[2])>0 for row in cat('etc/group').splitlines())
        assert b'frps.wait-lan' in cat('etc/init.d/frps')
        assert b'admin_port' in cat('www/luci-static/resources/view/frps.js')
    else:
        excluded = {'usr/bin/frps', 'usr/libexec/mihomo', 'usr/sbin/openvpn',
                    'etc/config/frps', 'etc/config/nikki', 'etc/config/ddns'}
        excluded.update('etc/init.d/' + name for name in services)
        assert not paths & excluded, paths & excluded
    mods = ('mt_wifi.ko', 'mtk_warp.ko', 'nft_fullcone.ko')
    for name in mods:
        assert any(p.endswith('/' + name) for p in paths), name
    # Require the image to contain the exact module produced from the tested patch.
    pkg = Path('package/mtk/drivers/mt_wifi7')
    drv, = Path('build_dir').glob('target-*/linux-mediatek_filogic_a73/mt_wifi7')
    assert hashlib.sha256((pkg / 'patches/973-mt7992-pmf-group-keys.patch').read_bytes()).hexdigest() == 'cd1deaacfc62bfe4bb71b3765b4ac1c1fcc0ce7ef41c322915a424413c554c21'
    assert hashlib.sha256((drv / 'mt_wifi/common/security/cmm_sec.c').read_bytes()).hexdigest() == '95266d4f4bf3dd448a87253c5df4561dd2f9369fc2f697229bd13cdf527f7ecc'
    patch974 = pkg / 'patches/974-mt7992-group-confirm.patch'
    assert hashlib.sha256(patch974.read_bytes()).hexdigest() == 'bb083adae4756d64703182f19dd3b7d0a203177842bd443ae4ce3779194616d9'
    expected = dict((line[66:],line[:64]) for line in Path('rebuild/974.sha256').read_text().splitlines())
    changed = {line[6:] for line in patch974.read_text().splitlines() if line.startswith('+++ b/')}
    assert len(expected)==809 and len(changed)==19
    for name in sorted(changed):
        assert hashlib.sha256((drv/name).read_bytes()).hexdigest()==expected[name], name
    print('Verified patch 974 and all 19 changed files')
    module, = drv.glob('ipkg-*/kmod-mt_wifi7/lib/modules/*/mt_wifi.ko')
    image_module = cat('lib/modules/6.6.164/mt_wifi.ko')
    assert image_module == module.read_bytes()
    print('Verified patch 973, prepared cmm_sec.c and embedded mt_wifi.ko:', hashlib.sha256(image_module).hexdigest())
print(f'PASS: {args.profile} FIT, device, revision, {count} installed packages, LAN SSH and service defaults')
