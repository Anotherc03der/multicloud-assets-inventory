#!/usr/bin/env sh
set -eu

python cloud_asset_inventory.py \
  --config examples/inventory_config.sample.yaml \
  --offline \
  --formats all \
  --out output
