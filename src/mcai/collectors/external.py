"""External surface collector and normalization helpers."""

import os
import re
from collections import defaultdict


def strip_ansi(s):
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def provider_of(ip, rules):
    """Return (provider label, declared ownership) for the first matching prefix rule."""
    for rule in rules:
        for pref in rule.get("prefixes", []):
            if ip.startswith(pref):
                return rule["label"], rule.get("ownership", "")
    return "Other", ""


def collect_external(cfg):
    """Merge analyst-configured extra assets with parsed recon files."""
    out = []
    for item in cfg.get("extra_assets", []):
        out.append({"asset": item.get("asset", ""), "hosts": item.get("hosts", ""),
                    "ip": item.get("ip", ""), "provider": item.get("provider", ""),
                    "kind": item.get("kind", "External web app"), "status": item.get("status", ""),
                    "title": item.get("title", ""), "tech": item.get("tech", ""),
                    "exposure": item.get("exposure", ""), "severity": item.get("severity", "INFO"),
                    "internal": item.get("internal", ""), "ownership": item.get("ownership", "")})

    findings = cfg.get("findings", {})
    kind_rules = cfg.get("kind_rules", [])
    ip_rules = cfg.get("ip_provider_rules", [])
    suffixes = cfg.get("dns_suffix_filter", [])

    hosts_ips = defaultdict(set)
    probe = {}
    for inp in cfg.get("recon_inputs", []):
        path = os.path.expanduser(inp["path"])
        kind = inp.get("type", "dnsx")
        if not os.path.exists(path):
            continue
        with open(path, errors="replace") as fh:
            text = strip_ansi(fh.read())
        if kind == "dnsx":
            for m in re.finditer(r"^(\S+)\s+\[A\]\s+\[([0-9.]+)\]", text, re.M):
                h = m.group(1).lower()
                if suffixes and not any(h.endswith(s) for s in suffixes):
                    continue
                hosts_ips[h].add(m.group(2))
        elif kind == "httpx":
            for line in text.splitlines():
                line = line.strip()
                m = re.match(r"(https?://(\S+?))(:\d+)?/?\s+\[(\d+)\]\s+\[([^\]]*)\](.*)", line)
                if not m:
                    continue
                h = m.group(2).lower().split(":")[0]
                if suffixes and not any(h.endswith(s) for s in suffixes):
                    continue
                probe.setdefault(h, []).append({
                    "url": m.group(1), "code": m.group(4),
                    "title": m.group(5).strip(), "rest": (m.group(6) or "").strip()})

    for h, ips in sorted(hosts_ips.items()):
        ips = sorted(ips)
        prov, own = provider_of(ips[0], ip_rules)
        title, code, tech = "", "", ""
        for rec in probe.get(h, []):
            if rec["url"].startswith("https"):
                code, title, tech = rec["code"], rec["title"], rec["rest"][:120]
                break
        f = findings.get(h, {})
        sev = f.get("severity", "INFO")
        note = f.get("note", "")
        kind = f.get("kind", "")
        if not kind:
            kind = "Subdomain"
            for rule in kind_rules:
                if re.search(rule["pattern"], h, re.I):
                    kind = rule["label"]
                    break
        out.append({"asset": h, "hosts": "", "ip": ",".join(ips), "provider": prov, "kind": kind,
                    "status": code, "title": title[:80], "tech": tech[:100],
                    "exposure": note, "severity": sev, "ownership": own,
                    "internal": f.get("internal", "")})
    return out
