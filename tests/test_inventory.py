import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
import sys

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from mcai.cloud_asset_inventory import (  # noqa: E402
    build_workbook,
    collect_external,
    find_config,
    load_config,
    parse_formats,
    write_exports,
    write_html_report,
)
from mcai.pipeline import load_offline_rows, resolve_config_inputs  # noqa: E402


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_cwd = Path.cwd()
        os.chdir(ROOT)
        cfg_path = ROOT / "examples" / "inventory_config.sample.yaml"
        cls.config = resolve_config_inputs(load_config(cfg_path), str(cfg_path))

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.old_cwd)

    def test_parse_formats(self):
        self.assertEqual(parse_formats("xlsx,csv"), {"xlsx", "csv"})
        self.assertEqual(parse_formats("all"), {"xlsx", "csv", "jsonl", "html"})
        with self.assertRaises(SystemExit):
            parse_formats("xlsx,bogus")

    def test_external_collector_uses_synthetic_fixture(self):
        rows = collect_external(self.config["external"])
        self.assertEqual(len(rows), 7)
        by_asset = {r["asset"]: r for r in rows}
        self.assertEqual(by_asset["app.example.com"]["provider"], "Cloud provider A")
        self.assertEqual(by_asset["app.example.com"]["severity"], "HIGH")
        self.assertEqual(by_asset["vpn.example.com"]["provider"], "CDN provider")
        self.assertEqual(by_asset["api.example.net, sample API"]["ownership"], "Vendor-hosted")

    def test_normalized_exports(self):
        with tempfile.TemporaryDirectory() as td:
            outputs = write_exports(
                td,
                "sample",
                "2026-01-01",
                [{"cloud": "OCI", "tenancy": "example", "type": "VCN", "name": "demo-vcn",
                  "region": "region-a", "status": "AVAILABLE", "ips": "", "extra": "cidr=192.0.2.0/24"}],
                [{"cloud": "GCP", "tenancy": "example-project", "type": "VPC network",
                  "name": "demo-vpc", "region": "global", "status": "N/A", "ips": "", "extra": "mode=custom"}],
                [{"asset": "app.example.com", "ip": "192.0.2.10", "provider": "Cloud provider A",
                  "kind": "Application", "severity": "HIGH"}],
                {"csv", "jsonl"},
                [],
            )
            self.assertTrue(Path(outputs["internal_csv"]).exists())
            self.assertTrue(Path(outputs["external_csv"]).exists())
            self.assertTrue(Path(outputs["jsonl"]).exists())
            self.assertTrue(Path(outputs["manifest"]).exists())
            metadata = json.loads(Path(outputs["metadata"]).read_text())
            self.assertEqual(metadata["internal_assets"], 2)
            self.assertEqual(metadata["external_assets"], 1)
            self.assertIn("manifest", metadata["outputs"])
            manifest = Path(outputs["manifest"]).read_text(encoding="utf-8")
            self.assertIn(Path(outputs["metadata"]).name, manifest)

    def test_workbook_builds_expected_sheets(self):
        wb = build_workbook(self.config, [], [], collect_external(self.config["external"]), [], True)
        self.assertIn("Cover", wb.sheetnames)
        self.assertIn("Executive Dashboard", wb.sheetnames)
        self.assertIn("External Surface", wb.sheetnames)
        self.assertIn("Vendor Attribution", wb.sheetnames)
        self.assertIn("Data Dictionary", wb.sheetnames)

    def test_offline_fixture_rows(self):
        cfg_path = ROOT / "examples" / "inventory_config.sample.yaml"
        cfg = resolve_config_inputs(load_config(cfg_path), str(cfg_path))
        oci_rows, gcp_rows = load_offline_rows(cfg)
        self.assertEqual(len(oci_rows), 10)
        self.assertEqual(len(gcp_rows), 9)
        self.assertEqual(oci_rows[0]["cloud"], "OCI")
        self.assertEqual(gcp_rows[0]["cloud"], "GCP")


    def test_html_report_contains_real_inventory_and_escapes_content(self):
        oci_rows, gcp_rows = load_offline_rows(self.config)
        rows = oci_rows + gcp_rows
        external_rows = collect_external(self.config["external"])
        external_rows[0]["asset"] = "<script>alert(1)</script>"
        with tempfile.TemporaryDirectory() as td:
            path = write_html_report(
                str(Path(td) / "report.html"), self.config, rows, external_rows, [], True
            )
            report = Path(path).read_text(encoding="utf-8")
        self.assertIn("correlation atlas", report)
        self.assertIn("192.0.2.10", report)
        self.assertIn("example-tenancy", report)
        self.assertIn("External exposure register", report)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", report)
        self.assertNotIn("<script>alert(1)</script>", report)

    def test_env_config_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "inventory_config.yaml"
            cfg.write_text("output_prefix: demo\n", encoding="utf-8")
            old = os.environ.get("MCAI_CONFIG")
            os.environ["MCAI_CONFIG"] = str(cfg)
            try:
                self.assertEqual(find_config(), str(cfg))
            finally:
                if old is None:
                    os.environ.pop("MCAI_CONFIG", None)
                else:
                    os.environ["MCAI_CONFIG"] = old


if __name__ == "__main__":
    unittest.main()
