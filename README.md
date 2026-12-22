# mcai — Multi-Cloud Asset Inventory

[![CI](https://github.com/Anotherc03der/multicloud-assets-inventory/actions/workflows/ci.yml/badge.svg)](https://github.com/Anotherc03der/multicloud-assets-inventory/actions/workflows/ci.yml)
[![Security](https://github.com/Anotherc03der/multicloud-assets-inventory/actions/workflows/security.yml/badge.svg)](https://github.com/Anotherc03der/multicloud-assets-inventory/actions/workflows/security.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-30363d?style=flat-square&labelColor=30363d)
![License](https://img.shields.io/badge/license-Apache--2.0-30363d?style=flat-square&labelColor=30363d)

**Read-only multi-cloud inventory generator for internal cloud resources and externally reachable assets.**

`mcai` combines Oracle Cloud Infrastructure, Google Cloud, DNS/HTTP recon exports, and analyst ownership data into one normalized inventory. It produces a polished standalone HTML report, executive-ready Excel workbooks, and machine-readable feeds with checksums for downstream processing.

<p align="center">
  <img src="docs/assets/screenshots/html-report.png" alt="Standalone HTML asset intelligence report generated from deterministic synthetic inventory data" width="94%">
</p>

## Why use it

| Capability | Outcome |
|---|---|
| Unified inventory | One normalized view across OCI, GCP, and public edge assets |
| Exposure context | Provider, ownership, exposure note, severity, and linked internal context |
| Executive reporting | Standalone HTML report plus styled workbook with dashboard, inventories, vendor attribution, and data dictionary |
| Machine-readable output | CSV, JSONL, run metadata, and SHA-256 manifest for automation |
| Safe demos and tests | Deterministic offline fixtures without cloud credentials |
| Least-privilege design | Collection is limited to read-only `list` and `get` style APIs |

## Architecture

<p align="center">
  <img src="docs/assets/diagrams/pipeline.svg" alt="mcai inventory pipeline" width="94%">
</p>

The implementation is split into focused modules under `src/mcai/`:

| Module | Responsibility |
|---|---|
| `mcai.config` | Configuration loading, path resolution, and sanitization |
| `mcai.collectors.oci` | Oracle Cloud Infrastructure read-only collection |
| `mcai.collectors.gcp` | Google Cloud authenticated REST collection |
| `mcai.collectors.external` | dnsx, httpx, analyst, ownership, and provider attribution |
| `mcai.exposure` | Public exposure and enrichment helpers |
| `mcai.outputs` | HTML, CSV, JSONL, metadata, manifest, and workbook writers |
| `mcai.pipeline` | Collection orchestration and report composition |
| `mcai.cli` | Command-line interface |

Detailed design notes are in [docs/architecture.md](docs/architecture.md).

## Output contract

| Artifact | Contents |
|---|---|
| `*_internal.csv` | Normalized cloud resources across providers |
| `*_external.csv` | Public edge assets and analyst-maintained external rows |
| `*_assets.jsonl` | Unified internal and external asset events |
| `*_run.json` | Version, timestamp, counts, errors, and output paths |
| `*.html` | Standalone asset-intelligence report with correlation atlas, posture summaries, and exposure register |
| `*.xlsx` | Cover, executive dashboard, cloud inventories, external surface, vendor attribution, and data dictionary |
| `*.manifest.txt` | SHA-256 checksums for generated artifacts |

Field definitions are documented in [docs/output-schema.md](docs/output-schema.md).

<details>
<summary>Excel workbook dashboard sample</summary>
<br>
<p align="center"><img src="docs/assets/screenshots/workbook-dashboard.png" alt="Rendered Excel workbook dashboard generated from deterministic synthetic inventory data" width="92%"></p>
</details>

## Quick start

Requirements: Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp config.example.yaml inventory_config.yaml
mcai --config inventory_config.yaml --offline --formats all --out output
```

The first run can use `--offline`, which loads deterministic synthetic fixtures and requires no cloud credentials:

<p align="center">
  <img src="docs/assets/screenshots/terminal-demo.svg" alt="mcai offline demo generating inventory artifacts" width="88%">
</p>

For live provider collection, install the provider extras and configure credentials locally:

```bash
python -m pip install -e ".[all]"
mcai --config inventory_config.yaml --formats all --out output
```

Credentials remain outside the repository. Runtime configuration references local credential paths, but never embeds private keys.

## Configuration

Start with [config.example.yaml](config.example.yaml). The runtime file must be named `inventory_config.yaml`, `inventory_config.yml`, or `inventory_config.json`, or be selected explicitly.

Resolution order:

1. `--config PATH`
2. `MCAI_CONFIG`
3. `inventory_config.*` in the working directory
4. `inventory_config.*` in the project root

Relative recon and fixture paths resolve from the configuration file location. Runtime configuration files are ignored by Git. Full options are documented in [docs/configuration.md](docs/configuration.md).

## Output controls

```bash
mcai --formats xlsx          # workbook, run metadata, and manifest
mcai --formats xlsx,csv      # workbook plus CSV exports
mcai --formats jsonl         # JSONL, run metadata, and manifest
mcai --formats all           # HTML, workbook, CSV, JSONL, metadata, and manifest
```

The HTML report and Excel workbook are optional independent artifacts. Run metadata and the checksum manifest are written with every run.

## Provider coverage

| Provider | Collection method | Coverage |
|---|---|---|
| Oracle Cloud Infrastructure | OCI Python SDK | Compute, networking, load balancing, object storage, Kubernetes, databases, file storage, bastions, DNS |
| Google Cloud | Authenticated REST | Compute, networking, load balancing, GKE, Cloud SQL, Cloud Run, Cloud DNS, storage, service accounts |
| External surface | File-based recon inputs | dnsx A records, httpx probes, analyst rows, ownership attribution, provider attribution, vendor mapping |

Provider SDK imports are lazy. Offline execution and single-provider use do not require both SDKs.

## Security model

| Control | Implementation |
|---|---|
| Least privilege | Read-only cloud collection only |
| Secret isolation | Credentials stay outside Git and are never embedded in examples |
| Data isolation | Runtime configs, recon exports, and generated inventories are ignored |
| Reproducibility | Dated artifacts, run metadata, and checksum manifest |
| Offline verification | Synthetic fixtures exercise the pipeline without credentials |
| Publication hygiene | Tracked-file secret scan runs locally and in CI |

Before committing:

```bash
python scripts/secret_scan.py
```

## Repository layout

```text
.
├── src/mcai/
│   ├── collectors/              # OCI, GCP, and external-surface collectors
│   ├── outputs/                 # HTML, CSV, JSONL, metadata, manifest, workbook
│   ├── cli.py                   # Command-line entry point
│   ├── config.py                # Configuration and path handling
│   ├── exposure.py              # Exposure enrichment helpers
│   ├── pipeline.py              # Orchestration
│   └── cloud_asset_inventory.py # Compatibility exports
├── examples/                    # Synthetic config, recon inputs, fixtures
├── tests/                       # Unit, regression, and publication tests
├── docs/                        # Architecture, configuration, output schema
│   └── assets/                  # README visuals generated from synthetic data
├── scripts/                     # Demo and repository hygiene utilities
├── cloud_asset_inventory.py     # Compatibility launcher
└── config.example.yaml          # Documented runtime template
```

## Development

```bash
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python -m ruff check .
python scripts/secret_scan.py
python -m pip wheel . --no-deps -w dist
```

Use synthetic hostnames and RFC 5737 addresses in examples and tests. Never commit real tenant identifiers, account IDs, domains, IP addresses, private keys, recon output, runtime configuration, or generated workbooks.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

Apache-2.0. See [LICENSE](LICENSE).
