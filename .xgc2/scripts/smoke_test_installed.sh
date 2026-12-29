#!/usr/bin/env bash
# Compile, link and execute fresh C consumers against the installed package,
# and verify legacy xgc2 paths/CMake names are rejected.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
root=/opt/xgc/acados
source /etc/os-release
version=$(awk '/^version:/ {print $2}' "$repo/.xgc2/product.yml")
[[ "$(dpkg-query -W -f='${Version}' xgc-acados)" == "$version~$VERSION_CODENAME" ]]
grep -Fxq "XGC_PACKAGE_VERSION=$version" "$root/acados.lock"
! grep -q "XGC2_PACKAGE_VERSION" "$root/acados.lock"
test -s /usr/share/doc/xgc-acados/copyright
! grep -q "/opt/xgc2/" /usr/share/doc/xgc-acados/copyright
test -s "$root/legal-notices/native/NOTICE-MANIFEST.json"
! grep -qi "xgc2" "$root/legal-notices/native/NOTICE-MANIFEST.json"
(cd "$root/corresponding-source/qpoases" && sha256sum -c SOURCE-SHA256SUMS)
! grep -qi "xgc2" "$root/corresponding-source/qpoases/SOURCE-MANIFEST.json"
(cd "$root" && find cmake include lib share \( -type f -o -type l \) -print | LC_ALL=C sort) |
  diff -u <(LC_ALL=C sort "$repo/.xgc2/scripts/native-files.txt") -
for path in bin python interfaces codegen-python setup.bash; do
  [[ ! -e "$root/$path" && ! -L "$root/$path" ]]
done
for legacy in /opt/xgc2/acados /usr/lib/cmake/xgc2_acados; do
  [[ ! -e "$legacy" && ! -L "$legacy" ]]
done
if dpkg -L xgc-acados | grep -qi "xgc2"; then
  echo "Unexpected legacy xgc2 path in xgc-acados package listing." >&2
  exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
cat > main.c <<'C'
#include <acados_c/ocp_nlp_interface.h>
#if !defined(ACADOS_WITH_OSQP) || !defined(ACADOS_WITH_QPOASES)
#error "Expected solver compile definitions from xgc_acados"
#endif
int main(void) {
    ocp_nlp_plan_t *plan = ocp_nlp_plan_create(4);
    if (!plan) return 1;
    ocp_nlp_plan_destroy(plan);
    return 0;
}
C

# Positive 1: Modern imported target xgc_acados::acados with version check
mkdir -p target_case
cp main.c target_case/main.c
cat > target_case/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.10)
project(solver_target_check C)
find_package(xgc_acados 0.6.0 CONFIG REQUIRED)
add_executable(consumer_target main.c)
target_link_libraries(consumer_target PRIVATE xgc_acados::acados)
CMAKE
cmake -S target_case -B target_case/build -DCMAKE_SKIP_RPATH=ON
cmake --build target_case/build
env -u LD_LIBRARY_PATH ./target_case/build/consumer_target

# Positive 2: Macro + variable style xgc_acados_require()
mkdir -p macro_case
cp main.c macro_case/main.c
cat > macro_case/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.10)
project(solver_macro_check C)
find_package(xgc_acados CONFIG REQUIRED)
xgc_acados_require()
add_executable(consumer_macro main.c)
target_include_directories(consumer_macro PRIVATE ${XGC_ACADOS_INCLUDE_DIRS})
target_link_libraries(consumer_macro PRIVATE ${XGC_ACADOS_LIBRARIES})
CMAKE
cmake -S macro_case -B macro_case/build -DCMAKE_SKIP_RPATH=ON
cmake --build macro_case/build
env -u LD_LIBRARY_PATH ./macro_case/build/consumer_macro

# Negative 1: Legacy xgc2_acados CMake package MUST NOT resolve
mkdir -p neg_legacy
cat > neg_legacy/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.10)
project(legacy_reject C)
find_package(xgc2_acados CONFIG REQUIRED)
CMAKE
if cmake -S neg_legacy -B neg_legacy/build >/dev/null 2>&1; then
  echo "Legacy find_package(xgc2_acados) unexpectedly succeeded." >&2
  exit 1
fi

# Negative 2: Incompatible newer version MUST NOT resolve
mkdir -p neg_ver
cat > neg_ver/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.10)
project(version_reject C)
find_package(xgc_acados 0.7.0 CONFIG REQUIRED)
CMAKE
if cmake -S neg_ver -B neg_ver/build >/dev/null 2>&1; then
  echo "Incompatible find_package(xgc_acados 0.7.0) unexpectedly succeeded." >&2
  exit 1
fi
