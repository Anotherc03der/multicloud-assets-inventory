# Configuration

Configuration is external to source code so the public repository does not carry account names, tenants, domains, IP ranges, credentials, or analyst findings.

| Section | Purpose |
|---|---|
| `workbook_title`, `client_name`, `classification` | Workbook document control |
| `oci.profiles` | OCI CLI profiles to enumerate |
| `oci.region_notes` | Optional region labels for document control |
| `gcp.projects` | Project IDs, service-account key paths, and Cloud Run regions |
| `methodology` | Cover-sheet methodology statements |
| `insights` | Executive dashboard observations |
| `external.dns_suffix_filter` | Recon hostname allowlist |
| `external.recon_inputs` | dnsx and httpx input files |
| `external.ip_provider_rules` | Ordered provider and ownership attribution |
| `external.kind_rules` | Hostname classification rules |
| `external.findings` | Analyst severity and note overrides |
| `external.extra_assets` | Hand-maintained external rows |
| `external.vendor_map` | Vendor attribution sheet rows |
| `offline.internal_fixture` | Optional deterministic internal-resource fixture for offline runs |

The runtime file must be named `inventory_config.yaml`, `inventory_config.yml`, or `inventory_config.json`, or be selected with `--config` or `MCAI_CONFIG`.

## Path resolution

Relative recon input and offline fixture paths resolve from the configuration file location, not the process working directory. Absolute paths are supported but should remain local runtime details rather than committed examples.

## Offline fixtures

`--offline` never calls cloud APIs. If `offline.internal_fixture` is configured, the pipeline loads deterministic internal inventory rows from that JSON file. If no fixture is configured, offline mode loads only external recon inputs. The sample configuration uses a synthetic fixture so demos, tests, and CI produce complete HTML reports and workbook dashboards without credentials.

Fixture rows should use RFC 5737 addresses, reserved domains, generic project names, and synthetic resource identifiers.
