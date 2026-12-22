#!/usr/bin/env python3
"""Publication-safety scanner for tracked repository files."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".yaml", ".yml", ".json", ".toml", ".cfg", ".ini",
    ".sh", ".dockerfile", ".gitignore", ".gitattributes", ".cff",
}
ALWAYS_SKIP = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "dist", "build", "output", "recon", "secrets",
}
IGNORED_NAMES = {
    "inventory_config.yaml", "inventory_config.yml", "inventory_config.json",
    "scan_terms.local",
}
IGNORED_SUFFIXES = {
    ".xlsx", ".pdf", ".png", ".jpg", ".jpeg", ".pem", ".key", ".p12", ".pfx",
    ".keystore", ".jks", ".kubeconfig", ".token", ".secret", ".log",
}


def client_terms():
    """Load operator-specific blocklist terms from an optional local file.

    `scripts/scan_terms.local` (one term per line) is intentionally gitignored:
    the terms themselves are sensitive, because they describe the engagement
    they are meant to protect. The repository ships without them; each operator
    maintains their own local blocklist.
    """
    terms_file = Path(__file__).with_name("scan_terms.local")
    if not terms_file.exists():
        return []
    patterns = []
    for line in terms_file.read_text(encoding="utf-8").splitlines():
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        patterns.append(re.compile(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", re.I))
    return patterns


SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{36,}\b"),
    re.compile(r"\bgho_[A-Za-z0-9]{36,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"(?i)aws_secret_access_key\s*[:=]"),
    re.compile(r"(?i)client_secret[\"']?\s*[:=]"),
    re.compile(r"(?i)\"private_key\"\s*:"),
    re.compile(r"(?i)key_fingerprint\s*[:=]\s*(?:[0-9a-f]{2}:){15}[0-9a-f]{2}"),
]


def git_tracked_files():
    try:
        proc = subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except Exception:
        return []
    return [ROOT / p.decode() for p in proc.stdout.split(b"\0") if p]


def candidate_files(all_files=False):
    tracked = git_tracked_files()
    if tracked and not all_files:
        return tracked
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in ALWAYS_SKIP for part in rel.parts):
            continue
        if path.name in IGNORED_NAMES or path.suffix.lower() in IGNORED_SUFFIXES:
            continue
        if re.fullmatch(r"cloud_asset_inventory\d+\.py", path.name):
            continue
        files.append(path)
    return files


def is_text(path):
    if path.suffix.lower() in TEXT_SUFFIXES or path.name in {
        "LICENSE", "Dockerfile", "Makefile", ".gitignore", ".gitattributes",
    }:
        return True
    try:
        with open(path, "rb") as fh:
            return b"\0" not in fh.read(2048)
    except OSError:
        return False


def scan_file(path):
    try:
        data = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    findings = []
    for pattern in SECRET_PATTERNS:
        match = pattern.search(data)
        if match:
            findings.append(("credential pattern", match.group(0)[:80]))
    for pattern in client_terms():
        match = pattern.search(data)
        if match:
            findings.append(("blocked identifier", match.group(0)[:80]))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="scan tracked files for secrets and blocked identifiers")
    ap.add_argument("--all", action="store_true", help="scan all non-ignored files, not only git-tracked files")
    args = ap.parse_args(argv)
    files = [p for p in candidate_files(args.all) if is_text(p)]
    failed = False
    for path in files:
        findings = scan_file(path)
        for kind, sample in findings:
            print(f"{path.relative_to(ROOT)}: {kind}: {sample}")
            failed = True
    print(f"scanned {len(files)} files")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
