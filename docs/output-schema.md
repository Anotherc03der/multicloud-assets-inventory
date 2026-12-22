# Output schema

The normalized exports use stable column names for downstream ingestion.

## PDF, slide, and image export

The HTML report ships with two print modes:

**Document PDF (default)** — printing the report produces a clean A4 deliverable with proper margins and pagination, suitable for client distribution:

```bash
chromium --headless --print-to-pdf=inventory-report.pdf --no-pdf-header-footer report.html
```

**Slide deck** — appending `#slides` to the report URL switches the print layout to exact 16:9 pages (13.33in x 7.5in). The hero and KPI strip form the opening slide, each section paginates onto its own slide, and the correlation atlas is automatically segmented into readable per-slide slices:

```bash
chromium --headless --print-to-pdf=inventory-slides.pdf --no-pdf-header-footer 'report.html#slides'
```

The resulting slide PDF pages can be inserted directly into PowerPoint or Google Slides. For a single-frame raster capture (for example the README hero), use `--screenshot` with a fixed window size instead.

## Internal inventory

| Field | Meaning |
|---|---|
| `cloud` | Provider label |
| `tenancy` | OCI profile or GCP project identifier |
| `type` | Resource class |
| `name` | Provider resource name |
| `region` | Cloud region or global |
| `status` | Provider lifecycle or observed status |
| `ips` | Comma-separated public and private addresses |
| `extra` | Provider-specific context |
| `comp` | OCI compartment name where available |

## External surface

| Field | Meaning |
|---|---|
| `asset` | Hostname or analyst-maintained asset name |
| `hosts` | Related hosts |
| `ip` | Resolved IP addresses |
| `provider` | Derived or configured provider label |
| `kind` | Asset classification |
| `status` | HTTP status or supplied status |
| `title` | HTTP page title |
| `tech` | HTTP technology string |
| `exposure` | Analyst note |
| `severity` | Analyst-assigned rating |
| `internal` | Linked internal resource or ownership note |
| `ownership` | Client-controlled, vendor-hosted, outside governance, or SaaS/CDN endpoint |

## HTML report

The standalone HTML report is a review surface generated from the same normalized rows as the machine-readable exports. It includes inventory KPIs, an internal-to-external IP correlation atlas, resource distribution, severity and ownership posture, an external exposure register, and a condensed cloud inventory summary. It requires no JavaScript dependencies or network access; the small table filter runs locally in the browser.

## Run metadata and manifest

The run JSON records the tool version, timestamp, row counts, errors, and generated output paths. The manifest lists SHA-256 checksums for generated artifacts so downstream jobs can verify file integrity before ingestion.

## JSONL envelope

Each JSONL record carries `surface` set to `internal` or `external`, followed by the fields above.
