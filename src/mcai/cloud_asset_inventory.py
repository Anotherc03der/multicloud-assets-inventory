"""Backward-compatible public API facade.

New integrations should import from ``mcai.collectors``, ``mcai.config``,
``mcai.outputs``, or ``mcai.pipeline`` directly.
"""

from .collectors import collect_external, collect_gcp, collect_oci
from .config import find_config, load_config
from .exposure import is_public_ip, row_public_ips
from .outputs import (
    build_workbook,
    finalize_outputs,
    parse_formats,
    write_csv,
    write_exports,
    write_html_report,
    write_jsonl,
)
from .pipeline import main
from .version import VERSION

__all__ = [
    "VERSION",
    "build_workbook",
    "collect_external",
    "collect_gcp",
    "collect_oci",
    "finalize_outputs",
    "find_config",
    "is_public_ip",
    "load_config",
    "main",
    "parse_formats",
    "row_public_ips",
    "write_csv",
    "write_exports",
    "write_html_report",
    "write_jsonl",
]

if __name__ == "__main__":
    main()
