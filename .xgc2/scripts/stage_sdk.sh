#!/usr/bin/env bash
# Stage a native SDK from a verified source export and a clean install.
set -euo pipefail
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$script_dir/../.." && pwd)
source_dir=${XGC_ACADOS_SOURCE_CACHE:-$root/third_party/acados}
export LC_ALL=C.UTF-8
source /etc/os-release
python3 -B "$script_dir/stage_native.py" "$source_dir" "$1" "$2" \
  --architecture "$(dpkg --print-architecture)" --distribution "$VERSION_CODENAME"
