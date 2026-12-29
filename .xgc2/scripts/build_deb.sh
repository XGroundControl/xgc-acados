#!/usr/bin/env bash
set -euo pipefail
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$script_dir/../.." && pwd)
arch=$(dpkg --print-architecture)
source /etc/os-release
version=$(awk '/^version:/ {print $2}' "$root/.xgc2/product.yml")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+-[1-9][0-9]*$ ]] || exit 2
[[ "${SOURCE_DATE_EPOCH:-}" =~ ^[0-9]+$ ]] || { echo "Supply the release commit timestamp." >&2; exit 2; }
[[ "$VERSION_CODENAME" == "${PACKAGE_DISTRIBUTION:-$VERSION_CODENAME}" ]] || exit 2
[[ "$arch" == "${TARGET_ARCH:-$arch}" ]] || exit 2
[[ -z "${PACKAGE_VERSION:-}" && -z "${PACKAGE_BASE_VERSION:-}" ]] || exit 2
out="${XGC_ACADOS_DEB_OUTPUT_DIR:-$root/debs}"
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
export XGC_ACADOS_STAGE_DIR="$temp/stage"
"$script_dir/build_acados.sh"
"$script_dir/stage_sdk.sh" "$XGC_ACADOS_STAGE_DIR" "$temp/pkg"
"$script_dir/pack_native.sh" "$temp/pkg" "$out"
