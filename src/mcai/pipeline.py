"""Inventory generation pipeline."""

import argparse
import datetime
import json
import os

from .collectors import collect_external, collect_gcp, collect_oci
from .config import find_config, load_config
from .outputs import (
    build_workbook,
    finalize_outputs,
    parse_formats,
    write_exports,
    write_html_report,
)
from .version import VERSION


def resolve_input_path(path, base_dir):
    expanded = os.path.expanduser(str(path))
    if os.path.isabs(expanded) or os.path.exists(expanded):
        return expanded
    candidate = os.path.abspath(os.path.join(base_dir, expanded))
    if os.path.exists(candidate):
        return candidate
    return expanded


def resolve_config_inputs(cfg, cfg_path):
    base_dir = os.path.dirname(os.path.abspath(cfg_path))
    external = cfg.get("external") or {}
    for item in external.get("recon_inputs") or []:
        if item.get("path"):
            item["path"] = resolve_input_path(item["path"], base_dir)
    offline = cfg.get("offline") or {}
    if offline.get("internal_fixture"):
        offline["internal_fixture"] = resolve_input_path(offline["internal_fixture"], base_dir)
    return cfg


def load_offline_rows(cfg):
    fixture_path = (cfg.get("offline") or {}).get("internal_fixture")
    if not fixture_path:
        return [], []
    if not os.path.exists(fixture_path):
        raise SystemExit(f"offline internal fixture not found: {fixture_path}")
    with open(fixture_path, encoding="utf-8") as fh:
        fixture = json.load(fh)
    return list(fixture.get("oci_rows") or []), list(fixture.get("gcp_rows") or [])


def main(argv=None):
    ap = argparse.ArgumentParser(description="multi-cloud asset inventory generator")
    ap.add_argument("--config", help="YAML or JSON configuration file")
    ap.add_argument("--offline", action="store_true", help="skip cloud API calls")
    ap.add_argument("--out", help="output directory")
    ap.add_argument("--formats", default="xlsx", help="comma-separated outputs: xlsx,csv,jsonl,html,all")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    cfg_path = find_config(args.config)
    cfg = resolve_config_inputs(load_config(cfg_path), cfg_path)
    outdir = os.path.abspath(os.path.expanduser(args.out or os.path.dirname(cfg_path)))
    today = datetime.date.today().isoformat()
    prefix = cfg.get("output_prefix", "asset_inventory")
    formats = parse_formats(args.formats)

    print(f"[i] config: {cfg_path}")

    oci_rows, gcp_rows, errors = [], [], []
    if args.offline:
        print("[i] offline mode: loading deterministic fixtures")
        oci_rows, gcp_rows = load_offline_rows(cfg)
        print(f"    -> {len(oci_rows) + len(gcp_rows)} internal fixture resources")
    else:
        ocic = cfg.get("oci") or {}
        if ocic.get("profiles"):
            print(f"[i] OCI: enumerating profiles {ocic['profiles']}")
            oci_rows, e1 = collect_oci(ocic)
            errors += e1
            print(f"    -> {len(oci_rows)} resources")
        gcpc = cfg.get("gcp") or {}
        if gcpc.get("projects"):
            print(f"[i] GCP: enumerating {len(gcpc['projects'])} project(s)")
            gcp_rows, e2 = collect_gcp(gcpc)
            errors += e2
            print(f"    -> {len(gcp_rows)} resources")

    print("[i] external surface: merging recon inputs and analyst register")
    ext_rows = collect_external(cfg.get("external") or {})
    print(f"    -> {len(ext_rows)} assets")

    outputs = write_exports(outdir, prefix, today, oci_rows, gcp_rows, ext_rows, formats, errors)

    if "xlsx" in formats:
        merged_cfg = dict(cfg)
        merged_cfg["insights"] = (cfg.get("insights") or [])
        wb = build_workbook(merged_cfg, oci_rows, gcp_rows, ext_rows, errors, args.offline)
        out_path = os.path.join(outdir, f"{prefix}_{today}.xlsx")
        wb.save(out_path)
        outputs["xlsx"] = out_path

    if "html" in formats:
        html_path = os.path.join(outdir, f"{prefix}_{today}.html")
        outputs["html"] = write_html_report(
            html_path, cfg, oci_rows + gcp_rows, ext_rows, errors=errors, offline=args.offline
        )

    finalize_outputs(outdir, prefix, today, outputs, len(oci_rows + gcp_rows), len(ext_rows), errors)

    if errors:
        print(f"[!] {len(errors)} enumeration errors")
    for kind, path in outputs.items():
        print(f"[+] {kind}: {path}")
