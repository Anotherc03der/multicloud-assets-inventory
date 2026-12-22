# Changelog

## 1.3.1

Publication-safety hardening.

| Area | Change |
|---|---|
| Scanner | Client-specific blocklist terms moved out of the repository into an optional gitignored `scripts/scan_terms.local`; the shipped scanner carries no engagement-identifying content |

## 1.3.0

Design system and slide-export update.

| Area | Change |
|---|---|
| Theme | Replaced the generic neon-glass look with an editorial intelligence-brief design: serif display type, brass-on-charcoal palette, squared hairline panels, monospace data labels, and numbered sections |
| Slide export | Added a 16:9 print stylesheet (`@page` 13.33in x 7.5in): printing the report to PDF yields presentation-ready slides, and the correlation atlas is automatically segmented into readable per-slide slices through shifted SVG viewBox windows |
| Layout | Fluid page width up to 1560px with an auto-fitting KPI grid |
| Tables | Fixed-layout exposure register validated against long real-world values |
| Atlas edges | Edges are now color-coded per cloud scope with staggered routing lanes and a swatch legend, replacing the overlapping single-color rope |
| PDF export | Print output defaults to a clean paginated A4 deliverable; `#slides` switches to the 16:9 slide layout |
| Correlation detail | Exposure register gained an internal-correlation column naming the terminating resource (type and private addressing where present) for every correlated public IP |
| Truncation | Hostnames render in full in the correlation atlas; remaining long labels truncate at word boundaries |
| Export UX | In-report export toolbar: one-click A4 document print and 16:9 slide export |
| Provenance | New methodology section enumerating collection scopes, recon inputs, mode, and interpretation limits |
| Observations | Severity, vendor-concentration, governance, and correlation-rate observations are now derived from data when the config provides none |
| Print | Classification running footer on every printed page |
| Atlas density | Row pitch tightened ~25% so large estates render less vertically; print slices carry 11 rows each |
| Navigation | Atlas asset nodes are clickable anchors that jump to and highlight the matching exposure-register row |
| Editing | Edit-text toggle makes headings, notes, table cells, and observations editable in place before printing |

## 1.2.1

Rendering fixes for large inventories (hundreds of internal rows, 50+ external assets).

| Area | Change |
|---|---|
| Correlation atlas | Public addresses shared by many external rows now render as one aligned spanning node instead of floating averaged boxes; shared-address rows connect horizontally without braided connectors |
| Atlas layout | Cloud tenancy cards stack deterministically at the atlas head instead of spreading across the full viewport height |
| Exposure register | Fixed table layout with proportional columns; long real-world values wrap inside the card instead of overflowing the viewport |

## 1.2.0

Reporting experience update.

| Area | Change |
|---|---|
| HTML report | Added a standalone, dependency-free asset-intelligence report with KPI cards, severity posture, ownership model, exposure register, and cloud inventory summary |
| Correlation atlas | Added a deterministic internal-to-external public-IP correlation visual generated from real inventory rows |
| Output contract | `all` now emits the HTML report alongside workbook, CSV, JSONL, metadata, and manifest artifacts |
| Safety | HTML output escapes inventory content and is covered by regression tests |
| Documentation | Refreshed the README hero capture, pipeline diagram, terminal demo, and output documentation |
| Demo fixtures | Expanded deterministic sample data to 19 internal resources and 7 external assets covering correlated, vendor-hosted, SaaS/CDN, and unlinked cases |

## 1.1.0

Enterprise structure and reproducibility update.

| Area | Change |
|---|---|
| Architecture | Split the monolithic implementation into collectors, configuration, pipeline, exposure, and output modules |
| Offline mode | Added deterministic synthetic cloud fixtures for complete demo and CI output |
| Integrity | Added SHA-256 artifact manifest generation |
| Compatibility | Preserved the original `cloud_asset_inventory.py` launcher and public module exports |
| Quality | Enabled Ruff in CI, modernized Python support, and reduced legacy lint debt |
| Documentation | Added architecture pipeline, real workbook rendering, output contract, and project layout |

## 1.0.0

Initial public-ready release.

| Area | Change |
|---|---|
| Collection | OCI and GCP read-only inventory collectors |
| External surface | dnsx, httpx, analyst register, provider attribution, and vendor map |
| Reporting | Styled Excel workbook with dashboard and data dictionary |
| Exports | CSV, JSONL, and run metadata |
| Safety | Ignored runtime configuration, synthetic fixtures, and repository secret scan |
