#!/usr/bin/env bash
set -euo pipefail
umask 022
export LC_ALL=C.UTF-8
action=${1-build}
profile=${2-base}
if (( $# > 2 )) || [[ ! "$action" =~ ^(build|check)$ || ! "$profile" =~ ^(base|full)$ ]]; then
  echo 'Usage: rebuild/build.sh [build|check] [base|full]' >&2
  exit 2
fi
src=$(cd "$(dirname "$0")/.." && pwd -P)
parent=$(realpath "${TL7299_WORK_PARENT:-$HOME}")
case "$parent/" in "$src/"*) echo 'Choose a working directory outside the source tree' >&2; exit 1;; esac
work=$(mktemp -d "$parent/tl7299-compile.XXXXXXXX")
echo "Work directory: $work"
# Do not copy the optional binaries into a base build.
extra=()
if [[ "$profile" == base ]]; then extra+=(--exclude=/rebuild/apps/); fi
rsync -a "${extra[@]}" --exclude='/.git' --exclude='/feeds/' --exclude='/bin/' --exclude='/build_dir/' \
  --exclude='/staging_dir/' --exclude='/tmp/' --exclude='/logs/' --exclude='/key-build*' \
  --exclude='/files/' --exclude='/private/' --exclude='/release/' --exclude='/.config*' "$src/" "$work/"
cd "$work"
if [[ "$profile" == full ]]; then
  revision=$(<version)
  [[ "$revision" == *-base ]]
  printf '%s-full\n' "${revision%-base}" >version
fi
echo "Profile: $profile ($(cat version))"
if [[ -n "${TL7299_DOWNLOAD_CACHE:-}" ]]; then
  rsync -a --ignore-existing "$TL7299_DOWNLOAD_CACHE/" dl/
  (cd dl && sha256sum -c ../rebuild/downloads.sha256 >/dev/null)
fi
./rebuild/check-inputs.sh "$profile"
mkdir feeds
ln -s ../package feeds/base
while read -r method name spec; do
  [[ "$method" == src-git && "$spec" == *^* ]]
  url=${spec%^*}; rev=${spec##*^}
  if [[ -n "${TL7299_FEED_CACHE:-}" ]]; then url="file://$(realpath "$TL7299_FEED_CACHE/$name")"; fi
  git init -q "feeds/$name"
  git -C "feeds/$name" fetch -q --depth=1 --no-tags "$url" "$rev"
  git -C "feeds/$name" checkout -q --detach FETCH_HEAD
  [[ "$(git -C "feeds/$name" rev-parse HEAD)" == "$rev" ]]
done < feeds.conf
git -C feeds/luci apply --check "$work/rebuild/luci.patch"
git -C feeds/luci apply "$work/rebuild/luci.patch"
cp rebuild/tl7299.config .config
make defconfig >"$work/defconfig.log" 2>&1
cmp .config rebuild/tl7299.config
make prereq >"$work/prereq.log" 2>&1
if [[ "$action" == check ]]; then echo 'Inputs and prerequisites verified'; exit 0; fi

jobs=${JOBS:-6}
make -j"$jobs" V=s TL7299_WITH_APPS=0 >"$work/build.log" 2>&1
target=bin/targets/mediatek/filogic_a73
stem="immortalwrt-24.10-snapshot-$(cat version)-mediatek-filogic_a73-tplink_tl-7dr7299-v1"
mkdir release
cp "$target/$stem-initramfs-recovery.itb" release/
# Both profiles start from a verified clean first pass. Keep its recovery FIT.
diff -u <(LC_ALL=C sort rebuild/base-packages.txt) \
        <(awk '{print $1}' "$target/$stem.manifest" | LC_ALL=C sort)
if [[ "$profile" == full ]]; then
  : > tmp/tl7299-local-apps
  while read -r pkg; do
    mapfile -t matches < <(find bin -type f -name "${pkg}_*.ipk")
    [[ ${#matches[@]} == 1 ]] || { echo "Expected one built IPK for $pkg, found ${#matches[@]}" >&2; exit 1; }
    printf '%s\n' "$work/${matches[0]}" >>tmp/tl7299-local-apps
  done <rebuild/local-app-packages.txt
  make -j"$jobs" package/install TL7299_WITH_APPS=1 V=s >>"$work/build.log" 2>&1
  make -j"$jobs" target/install TL7299_WITH_APPS=1 V=s >>"$work/build.log" 2>&1
fi
cp "$target/$stem-squashfs-sysupgrade.itb" "$target/$stem.manifest" "$target/version.buildinfo" release/
staging_dir/host/bin/fwtool -i release/metadata.json "release/$stem-squashfs-sysupgrade.itb"
python3 rebuild/verify-final.py release "$profile"
(cd release && sha256sum *.itb *.manifest version.buildinfo metadata.json >SHA256SUMS)
echo "Release directory: $work/release"
