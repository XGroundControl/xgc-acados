#!/usr/bin/env bash
# Select a locked CPU target without requiring a cross compiler.
set -euo pipefail
repo_root=$(cd "$(dirname "$0")/../.." && pwd)
check_target() (
  unset BLASFEO_TARGET HPIPM_TARGET
  machine=$1
  uname() { test "$1" = '-m' && printf '%s\n' "$machine"; }
  source "$repo_root/.xgc2/scripts/native_build_config.sh"
  [[ "$blasfeo_target" == "$2" && "$hpipm_target" == GENERIC ]]
  [[ "$acados_with_osqp" == ON && "$acados_with_qpoases" == ON ]]
)
for arch in aarch64 arm64; do check_target "$arch" ARMV8A_ARM_CORTEX_A53; done
for arch in x86_64 amd64; do check_target "$arch" X64_AUTOMATIC; done
if check_target unknown GENERIC 2>/dev/null; then
  echo 'Unexpected CPU default.' >&2
  exit 1
fi
