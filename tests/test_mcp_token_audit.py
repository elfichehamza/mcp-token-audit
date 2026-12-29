#!/usr/bin/env python3
"""Unit tests (stdlib only) for mcp_token_audit."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "mcp_token_audit.py"
FIXTURES = ROOT / "fixtures"

sys.path.insert(0, str(ROOT))
import mcp_token_audit  # noqa: E402


class TestMcpTokenAudit(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
        )

    def test_light_2_servers(self) -> None:
        proc = self._run_cli(str(FIXTURES / "light_2_servers.mcp.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["estimation_mode"], "static_heuristic")
        self.assertIn("heuristique statique", data["disclaimer"])
        self.assertEqual(data["config_file"], "light_2_servers.mcp.json")
        self.assertEqual(data["active_servers"], 2)
        self.assertEqual(data["disabled_servers"], 0)
        self.assertEqual(data["estimated_tools"], 20)
        self.assertEqual(data["estimated_schema_tokens_range"], [11000, 28000])
        self.assertTrue(data["verdict"].startswith("OK_LIGHT"))

    def test_moderate_3_servers(self) -> None:
        proc = self._run_cli(str(FIXTURES / "moderate_3_servers.mcp.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["active_servers"], 3)
        self.assertEqual(data["disabled_servers"], 0)
        self.assertEqual(data["estimated_tools"], 30)
        self.assertEqual(data["estimated_schema_tokens_range"], [16500, 42000])
        self.assertTrue(data["verdict"].startswith("MODERATE"))

    def test_bloat_disabled_and_no_secret_leak(self) -> None:
        cfg = FIXTURES / "bloat_6_servers_with_disabled.mcp.json"
        proc_json = self._run_cli(str(cfg))
        self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
        raw_out = proc_json.stdout
        self.assertNotIn("SYNTHETIC_SECRET_MUST_NEVER_LEAK", raw_out)
        self.assertNotIn("FAKE_API_TOKEN", raw_out)
        self.assertNotIn("Authorization", raw_out)
        self.assertNotIn(str(FIXTURES), raw_out)
        data = json.loads(raw_out)
        self.assertEqual(data["active_servers"], 5)
        self.assertEqual(data["disabled_servers"], 1)
        self.assertNotIn("legacy-analytics", data["active_server_names"])
        self.assertEqual(data["estimated_tools"], 50)
        self.assertEqual(data["estimated_schema_tokens_range"], [27500, 70000])
        self.assertTrue(data["verdict"].startswith("BLOAT_RISK"))

        proc_txt = self._run_cli(str(cfg), "--format", "text")
        self.assertEqual(proc_txt.returncode, 0, proc_txt.stderr)
        self.assertNotIn("SYNTHETIC_SECRET_MUST_NEVER_LEAK", proc_txt.stdout)
        self.assertNotIn("FAKE_API_TOKEN", proc_txt.stdout)
        self.assertNotIn(str(FIXTURES), proc_txt.stdout)
        self.assertIn("heuristique statique", proc_txt.stdout)
        self.assertIn("BLOAT_RISK", proc_txt.stdout)

    def test_vscode_servers_key(self) -> None:
        proc = self._run_cli(str(FIXTURES / "vscode_servers_key.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["active_servers"], 2)
        self.assertEqual(data["active_server_names"], ["calendar-ro", "workspace-fs"])
        self.assertTrue(data["verdict"].startswith("OK_LIGHT"))

    def test_tools_export_option_and_avg_tools(self) -> None:
        proc = self._run_cli(
            str(FIXTURES / "light_2_servers.mcp.json"),
            "--tools-file",
            str(FIXTURES / "sample_tools_export.json"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["estimation_mode"], "static_tools_export_heuristic")
        self.assertEqual(data["tools_export"]["declared_tools_count"], 12)
        self.assertGreater(data["tools_export"]["estimated_tokens_chars_div4"], 0)
        self.assertEqual(data["estimated_tools"], 12)
        self.assertEqual(data["estimated_schema_tokens_range"], [6600, 16800])
        self.assertTrue(data["verdict"].startswith("MODERATE"))

        proc_avg = self._run_cli(
            str(FIXTURES / "light_2_servers.mcp.json"),
            "--avg-tools",
            "15",
        )
        self.assertEqual(proc_avg.returncode, 0, proc_avg.stderr)
        data_avg = json.loads(proc_avg.stdout)
        self.assertEqual(data_avg["estimated_tools"], 30)
        self.assertEqual(data_avg["estimated_schema_tokens_range"], [16500, 42000])

    def test_error_cases(self) -> None:
        proc_missing = self._run_cli(str(FIXTURES / "does_not_exist.json"))
        self.assertEqual(proc_missing.returncode, 2)
        self.assertIn("introuvable", proc_missing.stderr)

        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.mcp.json"
            bad.write_text("{not valid json", encoding="utf-8")
            proc_bad = self._run_cli(str(bad))
            self.assertEqual(proc_bad.returncode, 2)
            self.assertIn("JSON invalide", proc_bad.stderr)

            empty = Path(td) / "empty.mcp.json"
            empty.write_text("{}", encoding="utf-8")
            proc_empty = self._run_cli(str(empty))
            self.assertEqual(proc_empty.returncode, 2)
            self.assertIn("mcpServers", proc_empty.stderr)

    def test_direct_api_invalid_ranges(self) -> None:
        with self.assertRaises(ValueError):
            mcp_token_audit.audit_mcp_config(FIXTURES / "light_2_servers.mcp.json", avg_tools_per_server=0)
        with self.assertRaises(ValueError):
            mcp_token_audit.audit_mcp_config(FIXTURES / "light_2_servers.mcp.json", tok_min=1500, tok_max=1000)


if __name__ == "__main__":
    unittest.main()
