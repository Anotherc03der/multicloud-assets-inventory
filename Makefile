PYTHON ?= python

.PHONY: install test scan demo package clean

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m unittest discover -s tests -v

scan:
	$(PYTHON) scripts/secret_scan.py

demo:
	$(PYTHON) cloud_asset_inventory.py --config examples/inventory_config.sample.yaml --offline --formats all --out output

package:
	$(PYTHON) -m pip wheel . --no-deps -w dist

clean:
	$(PYTHON) - <<'PY'
from pathlib import Path
import shutil
for name in ("build", "dist", "output", ".pytest_cache", ".ruff_cache", ".mypy_cache"):
    shutil.rmtree(Path(name), ignore_errors=True)
PY
