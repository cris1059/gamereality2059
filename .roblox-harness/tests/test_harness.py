import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "harness.py"
spec = importlib.util.spec_from_file_location("roblox_harness", MODULE)
rh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rh)


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "Scripts" / "NPC").mkdir(parents=True)
        (self.root / ".roblox-harness").mkdir()
        (self.root / "Scripts" / "NPC" / "AI.server.luau").write_text(
            'local RunService = game:GetService("RunService")\n'
            'local function moveNPC(dt)\n    return dt\nend\n'
            'RunService.Heartbeat:Connect(moveNPC)\n', encoding="utf-8"
        )
        (self.root / "Scripts" / "UI.client.luau").write_text(
            'local function renderUI()\n  print("ready")\nend\n', encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_initial_index_scans_only_scripts(self):
        index, stats = rh.build_index(self.root)
        self.assertEqual(stats["indexed"], 2)
        self.assertEqual(stats["scanned"], 2)
        self.assertIn("Scripts/NPC/AI.server.luau", index["files"])

    def test_index_cache_reuses_without_changes(self):
        rh.build_index(self.root)
        _, stats = rh.build_index(self.root)
        self.assertEqual(stats["reused"], 2)
        self.assertEqual(stats["scanned"], 0)

    def test_index_detects_modifications(self):
        rh.build_index(self.root)
        source = self.root / "Scripts" / "UI.client.luau"
        source.write_text(source.read_text(encoding="utf-8") + "local x = 1\n", encoding="utf-8")
        _, stats = rh.build_index(self.root)
        self.assertEqual(stats["scanned"], 1)
        self.assertEqual(stats["reused"], 1)

    def test_removed_files_disappear(self):
        rh.build_index(self.root)
        (self.root / "Scripts" / "UI.client.luau").unlink()
        index, stats = rh.build_index(self.root)
        self.assertEqual(stats["removed"], 1)
        self.assertEqual(len(index["files"]), 1)

    def test_ignored_folders_and_secrets(self):
        for name in ("node_modules", ".git", ".roblox-harness", ".hermes-roblox", "Packages"):
            path = self.root / name
            path.mkdir(exist_ok=True)
            (path / "secret.luau").write_text("return 'secret'", encoding="utf-8")
        (self.root / ".env").write_text("TOKEN=secret", encoding="utf-8")
        index, _ = rh.build_index(self.root)
        self.assertEqual(len(index["files"]), 2)

    def test_config_exclude_dirs(self):
        rh.atomic_json(rh.config_path(self.root), {"exclude_dirs": ["NPC"]})
        index, _ = rh.build_index(self.root)
        self.assertEqual(list(index["files"]), ["Scripts/UI.client.luau"])

    def test_oversized_skips(self):
        rh.atomic_json(rh.config_path(self.root), {"max_file_bytes": 15})
        index, stats = rh.build_index(self.root)
        self.assertEqual(stats["skipped_oversize"], 2)
        self.assertEqual(index["files"], {})

    def test_identifies_hotpath_as_signal_not_proof(self):
        index, _ = rh.build_index(self.root)
        entry = index["files"]["Scripts/NPC/AI.server.luau"]
        self.assertIn("moveNPC", entry["symbols"])
        self.assertIn("RunService loop", [x["signal"] for x in entry["signals"]])

    def test_ranked_context_and_hard_limit(self):
        value = rh.context_for_task(self.root, "optimiza NPC Heartbeat", 270, snippets=True)
        self.assertLessEqual(len(value), 270)
        self.assertIn("NPC", value)

    def test_no_match_does_not_dump_source(self):
        value = rh.context_for_task(self.root, "zzzz nonmatch", 6000)
        self.assertIn("Sin coincidencias", value)
        self.assertNotIn('print("ready")', value)

    def test_routing_simple(self):
        self.assertEqual(rh.route_task("Renombra variable local")["route"], "fast")

    def test_routing_normal(self):
        self.assertEqual(rh.route_task("Optimiza la animación del NPC")["route"], "balanced")

    def test_routing_complex(self):
        self.assertEqual(rh.route_task("Optimizar todo el mapa con mediciones de microprofiler")["route"], "deep")

    def test_routing_accent_insensitive(self):
        self.assertEqual(rh.route_task("Analiza la replicacion completa de vehiculos")["route"], "deep")
        self.assertEqual(rh.route_task("Arregla la animacion del NPC")["route"], "balanced")

    def test_manual_route_override(self):
        self.assertEqual(rh.route_task("renombra X", "deep")["route"], "deep")

    def test_model_route_persistence(self):
        rh.set_model_route(self.root, "fast", "anthropic", "claude-sonnet-5")
        route = rh.model_routes(self.root)["fast"]
        self.assertEqual(route, {"provider": "anthropic", "model": "claude-sonnet-5"})

    def test_model_validation_prevents_newlines(self):
        with self.assertRaises(ValueError):
            rh.set_model_route(self.root, "fast", "anthropic\n", "x")

    def test_billing_guard_prevents_execution(self):
        # This test is deliberately guaranteed not to invoke any model.
        with patch.object(rh, "installed_command", side_effect=AssertionError("Should not check Hermes")):
            result = rh.task_run(self.root, "Optimiza NPC", "auto", 600, True, False)
        self.assertEqual(result, 3)

    def test_dry_run_never_calls_model(self):
        with patch.object(rh, "installed_command", side_effect=AssertionError("Should not check Hermes")):
            result = rh.task_run(self.root, "Explica el script UI", "auto", 600, False, False)
        self.assertEqual(result, 0)

    def test_metrics_roundtrip(self):
        rh.add_metric(self.root, "Lobby PC", 60, 16.7, 700, 40, "Base")
        rh.add_metric(self.root, "Lobby PC", 45, 22.2, 690, 50, "Carga")
        result = rh.metric_summary(self.root)
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["scenarios"]["Lobby PC"]["mean_fps"], 52.5)

    def test_rejects_negative_metric(self):
        with self.assertRaises(ValueError):
            rh.add_metric(self.root, "Lobby", -10, 30, 10, 10, "bad")

    def test_no_follow_symlinks(self):
        external = self.root / "external"
        external.mkdir()
        (external / "outside.luau").write_text("x", encoding="utf-8")
        other = self.root / "Scripts" / "alias.luau"
        try:
            other.symlink_to(external / "outside.luau")
        except (OSError, NotImplementedError):
            self.skipTest("Sistema no permite symlink")
        index, _ = rh.build_index(self.root)
        self.assertNotIn("Scripts/alias.luau", index["files"])

    def test_check_static_offline(self):
        report = rh.check_local(self.root, run_linters=False)
        self.assertFalse(report["runtime_studio_tested"])
        self.assertTrue(report["static_signals"])


if __name__ == "__main__":
    unittest.main()
