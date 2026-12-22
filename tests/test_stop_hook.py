import json
import subprocess
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts import check

ROOT = Path(__file__).resolve().parents[1]


class StopHookTests(TestCase):
    def test_success_and_successful_repair_are_silent(self):
        for active in (False, True):
            with self.subTest(active=active), patch.object(check, "verify", return_value=None):
                event = {"hook_event_name": "Stop", "stop_hook_active": active}
                self.assertEqual(check.on_stop(event), {})

    def test_failure_requests_one_repair_and_rechecks_the_result(self):
        with patch.object(check, "verify", return_value="Python tests failed") as verify:
            first = check.on_stop({"hook_event_name": "Stop", "stop_hook_active": False})
            second = check.on_stop({"hook_event_name": "Stop", "stop_hook_active": True})

        self.assertEqual(first["decision"], "block")
        self.assertIn("Python tests failed", first["reason"])
        self.assertNotIn("decision", second)
        self.assertIn("Python tests failed", second["systemMessage"])
        self.assertEqual(verify.call_count, 2)

    def test_bad_event_never_starts_a_repair(self):
        with patch.object(check, "verify") as verify:
            for event in ([], {}, {"hook_event_name": "Stop", "stop_hook_active": "false"}):
                self.assertIn("systemMessage", check.on_stop(event))
            verify.assert_not_called()

    def test_command_failures_are_not_passes(self):
        failures = [
            FileNotFoundError(),
            subprocess.CalledProcessError(1, "test"),
            subprocess.TimeoutExpired("test", 1),
        ]
        for error in failures:
            with self.subTest(error=error), patch("subprocess.run", side_effect=error):
                self.assertTrue(check.verify(full=False, quiet=True))

    def test_registered_command_works_from_a_subdirectory_with_malformed_input(self):
        config = json.loads((ROOT / ".codex/hooks.json").read_text())
        handler = config["hooks"]["Stop"][0]["hooks"][0]
        self.assertEqual(handler["type"], "command")
        self.assertEqual(
            handler["command"],
            'python3 "$(git rev-parse --show-toplevel)/scripts/check.py" --hook',
        )
        result = subprocess.run(
            [sys.executable, "../scripts/check.py", "--hook"],
            cwd=ROOT / "fixtures",
            input="{",
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("systemMessage", json.loads(result.stdout))
