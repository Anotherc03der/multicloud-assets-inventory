"""Normalized CSV, JSONL, metadata, and manifest writers."""

import csv
import datetime
import hashlib
import json
import os

from ..version import VERSION

INTERNAL_FIELDS = ("cloud", "tenancy", "type", "name", "region", "status", "ips", "extra", "comp")
EXTERNAL_FIELDS = ("asset", "hosts", "ip", "provider", "kind", "status", "title", "tech",
                   "exposure", "severity", "internal", "ownership")


def parse_formats(value):
    requested = {x.strip().lower() for x in (value or "xlsx").split(",") if x.strip()}
    if "all" in requested:
        requested = {"xlsx", "csv", "jsonl", "html"}
    valid = {"xlsx", "csv", "jsonl", "html"}
    invalid = requested - valid
    if invalid:
        raise SystemExit("unsupported output format(s): " + ", ".join(sorted(invalid)))
    return requested


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_jsonl(path, internal_rows, external_rows):
    with open(path, "w", encoding="utf-8") as fh:
        for surface, rows in (("internal", internal_rows), ("external", external_rows)):
            for row in rows:
                fh.write(json.dumps({"surface": surface, **row}, ensure_ascii=False) + "\n")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_metadata(path, outputs, internal_count, external_count, errors):
    metadata = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tool_version": VERSION,
        "internal_assets": internal_count,
        "external_assets": external_count,
        "errors": len(errors),
        "outputs": dict(sorted(outputs.items())),
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(metadata, fh, indent=2)
        fh.write("\n")


def write_manifest(path, outputs):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# SHA-256 artifact manifest\n")
        for kind, artifact in sorted(outputs.items()):
            if kind == "manifest" or not os.path.exists(artifact):
                continue
            fh.write(f"{sha256_file(artifact)}  {os.path.basename(artifact)}\n")


def finalize_outputs(outdir, prefix, today, outputs, internal_count, external_count, errors):
    """Refresh run metadata and the checksum manifest after all artifacts exist."""
    metadata_path = outputs.pop("metadata", os.path.join(outdir, f"{prefix}_{today}_run.json"))
    manifest_path = outputs.pop("manifest", os.path.join(outdir, f"{prefix}_{today}.manifest.txt"))
    outputs["metadata"] = metadata_path
    outputs["manifest"] = manifest_path
    write_metadata(outputs["metadata"], outputs, internal_count, external_count, errors)
    write_manifest(outputs["manifest"], outputs)
    return outputs


def write_exports(outdir, prefix, today, oci_rows, gcp_rows, ext_rows, formats, errors):
    os.makedirs(outdir, exist_ok=True)
    outputs = {}
    internal_rows = oci_rows + gcp_rows
    if "csv" in formats:
        internal_path = os.path.join(outdir, f"{prefix}_{today}_internal.csv")
        external_path = os.path.join(outdir, f"{prefix}_{today}_external.csv")
        write_csv(internal_path, internal_rows, INTERNAL_FIELDS)
        write_csv(external_path, ext_rows, EXTERNAL_FIELDS)
        outputs["internal_csv"] = internal_path
        outputs["external_csv"] = external_path
    if "jsonl" in formats:
        jsonl_path = os.path.join(outdir, f"{prefix}_{today}_assets.jsonl")
        write_jsonl(jsonl_path, internal_rows, ext_rows)
        outputs["jsonl"] = jsonl_path
    return finalize_outputs(outdir, prefix, today, outputs, len(internal_rows), len(ext_rows), errors)
