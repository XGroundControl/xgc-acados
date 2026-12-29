#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for script in .xgc2/scripts/*.sh; do bash -n "$script"; done
python3 -B .xgc2/scripts/test_native_notices.py
.xgc2/scripts/test_native_targets.sh
python3 -B - <<'PY'
from pathlib import Path
import re
for path in Path('.xgc2/scripts').glob('*.py'):
    compile(path.read_text(), str(path), 'exec')
metadata = Path('.xgc2/product.yml').read_text()
version = re.search(r'^version: (\d+\.\d+\.\d+-[1-9]\d*)$', metadata, re.M).group(1)
for target in ['bionic', 'focal', 'jammy', 'noble']:
    if '    {}: {}~{}'.format(target, version, target) not in metadata.splitlines():
        raise SystemExit('Incorrect distribution version for ' + target)
for required in ('/opt/xgc/acados', '/usr/lib/cmake/xgc_acados', 'find_package(xgc_acados'):
    if required not in metadata:
        raise SystemExit('Missing clean SDK surface in .xgc2/product.yml: ' + required)
for forbidden in ('/opt/xgc2/acados', '/usr/lib/cmake/xgc2_acados', 'xgc2_acados'):
    if forbidden in metadata:
        raise SystemExit('Legacy SDK surface in .xgc2/product.yml: ' + forbidden)
if Path('.xgc2/scripts/xgc2_acadosConfig.cmake').exists():
    raise SystemExit('Legacy xgc2_acadosConfig.cmake must not exist')
for name in ('xgc_acadosConfig.cmake', 'xgc_acadosConfigVersion.cmake'):
    cfg = Path('.xgc2/scripts') / name
    if not cfg.is_file():
        raise SystemExit('Missing CMake config: ' + name)
    text = cfg.read_text()
    if 'xgc2' in text.lower() or 'acados_vendor' in text.lower():
        raise SystemExit('Legacy token in CMake config: ' + name)
readme = Path('README.md').read_text()
for forbidden in ('/opt/xgc2/acados', 'xgc2_acados', 'XGC2_ACADOS'):
    if forbidden in readme:
        raise SystemExit('Legacy SDK token in README.md: ' + forbidden)
paths = Path('.xgc2/scripts/native-files.txt').read_text().splitlines()
if len(set(paths)) != len(paths) or not all(
    p.startswith(('include/', 'lib/', 'cmake/', 'share/')) and '..' not in Path(p).parts for p in paths
):
    raise SystemExit('Invalid SDK path list')
PY
