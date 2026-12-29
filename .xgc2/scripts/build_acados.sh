#!/usr/bin/env bash
# Build and test the native solver and its C/C++ headers from the same source.
set -euo pipefail
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd "$script_dir/../.." && pwd)
source_dir=${XGC_ACADOS_SOURCE_CACHE:-$repo_root/third_party/acados}
stage=${XGC_ACADOS_STAGE_DIR:-$repo_root/.ci/stage}
jobs=${XGC_ACADOS_JOBS:-2}
[[ "$jobs" =~ ^[1-9][0-9]*$ && "$stage" = /* && ! -e "$stage" && ! -L "$stage" ]] || {
  echo "Use a new absolute stage directory and a positive worker count." >&2
  exit 2
}
source "$script_dir/native_build_config.sh"
python3 -B "$script_dir/fetch_native.py" "$source_dir" --verify
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
src="$tmp/acados"
cp -r "$source_dir" "$src"
export GIT_CEILING_DIRECTORIES="$tmp"
unset ACADOS_INSTALL_DIR ACADOS_SOURCE_DIR
prefix=/opt/xgc/acados
cmake -S "$src" -B "$tmp/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$prefix" \
  -DACADOS_WITH_PYTHON=OFF -DACADOS_OCTAVE=OFF \
  -DACADOS_WITH_QPOASES="$acados_with_qpoases" -DACADOS_WITH_OSQP="$acados_with_osqp" \
  -DACADOS_UNIT_TESTS=ON -DLA=HIGH_PERFORMANCE \
  -DBLASFEO_TARGET="$blasfeo_target" -DHPIPM_TARGET="$hpipm_target" \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build "$tmp/build" --config Release -- -j"$jobs"
DESTDIR="$stage" cmake --install "$tmp/build" --config Release
mkdir -p "$stage$prefix/lib"
cp "$src/lib/link_libs.json" "$stage$prefix/lib/"
printf '%s' "$acados_sha" > "$stage$prefix/lib/git_commit_hash"
(
  cd "$tmp/build"
  export ACADOS_SOURCE_DIR="$src" ACADOS_INSTALL_DIR="$stage$prefix"
  export LD_LIBRARY_PATH="$stage$prefix/lib"
  LC_ALL=C ctest -C Release -N -R '^unit_tests$' | grep -Fx 'Total Tests: 1'
  ctest -C Release --output-on-failure -j"$jobs"
)
echo "Native acados SDK verified."
