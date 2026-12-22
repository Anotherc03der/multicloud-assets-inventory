# Contributing

Contributions should keep the tool read-only, deterministic, and safe to publish.

1. Fork and create a feature branch.
2. Install the development dependencies.
3. Add or update tests for collector normalization and export behavior.
4. Run the test suite and publication scan.
5. Submit a pull request with the change rationale and verification evidence.

```bash
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python scripts/secret_scan.py
```

Use synthetic hostnames and RFC 5737 addresses in examples. Do not submit real tenant IDs, account IDs, domains, IP addresses, private keys, generated workbooks, or recon output.
