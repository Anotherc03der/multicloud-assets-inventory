# Security and publication controls

The repository is intentionally sanitized. Runtime configuration, service-account files, private keys, generated workbooks and HTML reports, recon output, and environment-specific files are ignored by Git.

| Control | Enforcement |
|---|---|
| Read-only collection | Collectors call list and get APIs only |
| Credential isolation | Cloud credentials remain in local provider configuration or outside the repository |
| Private output isolation | Excel, HTML, CSV, JSONL, PDF, and run files are ignored |
| Secret scanning | `scripts/secret_scan.py` checks tracked files for credential patterns and blocked terms |
| CI scanning | The GitHub security workflow runs the local scanner and gitleaks |
| Deterministic testing | Offline tests use synthetic documentation domains and reserved IP ranges |

Do not commit generated Excel workbooks or HTML reports. They can contain tenancy names, private IP space, account IDs, internal hostnames, public exposure details, and analyst findings.
