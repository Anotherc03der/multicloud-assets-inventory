# Security Policy

Report vulnerabilities privately to the repository owner. Do not open public issues containing exploit details, credentials, tenant identifiers, internal hostnames, private IP ranges, or generated inventory files.

## Supported versions

| Version | Support |
|---|---|
| 1.0.x | Supported |

## Publication rules

| Item | Rule |
|---|---|
| Cloud credentials | Never commit keys, tokens, fingerprints, or service-account files |
| Runtime configuration | Keep `inventory_config.*` local and ignored |
| Generated outputs | Keep workbooks, CSV, JSONL, PDF, and run metadata local |
| Recon inputs | Commit only synthetic fixtures under `examples/` |
| Sanitization | Run `python scripts/secret_scan.py` before every push |

A finding should include the affected version, reproduction steps, expected behavior, actual behavior, and remediation suggestion. Do not attach private inventory files.
