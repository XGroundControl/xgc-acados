#!/usr/bin/env bash
set -euo pipefail
pkg=$1
out=$2
[[ "$SOURCE_DATE_EPOCH" =~ ^[0-9]+$ && -d "$pkg/DEBIAN" && ! -L "$pkg" ]] || exit 2
if find "$pkg" -mindepth 1 -path "$pkg/DEBIAN" -prune -o -iname '*xgc2*' -print | grep -q .; then
  echo "Refusing to pack legacy xgc2 path in payload." >&2
  exit 1
fi
mkdir -p "$out"
if [[ -n "$(find "$out" -name '*.deb' -print -quit)" ]]; then
  echo "Select an empty output directory." >&2
  exit 2
fi
find "$pkg" -type d -exec chmod 0755 {} +
find "$pkg" -type f -exec chmod 0644 {} +
find "$pkg/opt/xgc/acados/lib" -type f \( -name '*.so' -o -name '*.so.*' \) -exec strip --strip-unneeded {} +
find "$pkg" -exec touch --no-dereference --date="@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group --build "$pkg" "$out/"
