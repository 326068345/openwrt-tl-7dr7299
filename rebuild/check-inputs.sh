#!/usr/bin/env bash
# Run these checks from a fresh checkout without fetching feeds.
set -euo pipefail
profile=${1-base}
if (( $# > 1 )) || [[ "$profile" != base && "$profile" != full ]]; then
  echo 'Usage: rebuild/check-inputs.sh [base|full]' >&2
  exit 2
fi
export LC_ALL=C.UTF-8
cd "$(dirname "$0")/.."
(cd dl && sha256sum --quiet -c ../rebuild/vendor-downloads.sha256)
test "$(sort -u rebuild/base-packages.txt | wc -l)" -eq 287
if [[ "$profile" == full ]]; then
  (cd rebuild/apps && sha256sum --quiet -c ../apps.sha256)
  diff -u <(awk '{print $2}' rebuild/apps.sha256 | LC_ALL=C sort) \
          <(find rebuild/apps -maxdepth 1 -name '*.ipk' -printf '%f\n' | LC_ALL=C sort)
  python3 rebuild/check-apps.py
fi
python3 rebuild/test-drivers.py
python3 rebuild/test-wifi-rx.py
drv=package/mtk/drivers/mt_wifi7
python3 rebuild/test-wifi-pmf.py "$drv/src" "$drv/patches/973-mt7992-pmf-group-keys.patch"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cp -a "$drv/src" "$scratch/driver"
for patchfile in "$drv"/patches/*.patch; do
    patch -s --batch --forward --fuzz=0 -d "$scratch/driver" -p1 < "$patchfile"
done
(cd "$scratch/driver" && sha256sum --quiet -c "$OLDPWD/rebuild/974.sha256")
echo 'PASS: locked inputs, driver tests and 809 prepared files'
