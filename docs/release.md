# Release checklist

Before publishing or pushing a release, confirm the following checks.

| Check | Command or action |
|---|---|
| Unit tests | `python -m unittest discover -s tests -v` |
| Publication scan | `python scripts/secret_scan.py` |
| Offline generation | `python cloud_asset_inventory.py --config examples/inventory_config.sample.yaml --offline --formats all --out output` |
| Runtime config | Confirm `inventory_config.*` remains untracked |
| Generated artifacts | Confirm no workbook, HTML report, recon output, key, or customer data is staged |
| Commit history | Review every staged file and diff before pushing |

Suggested repository name: `multicloud-assets-inventory`.

To publish a local repository, create the remote repository in GitHub, add it as `origin`, and push `main`. Do not push generated outputs or private runtime files.
