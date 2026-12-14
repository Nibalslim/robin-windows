"""Windows launcher helpers, tested with mocked platform/filesystem.

The .bat files and a real tor.exe launch can only be verified on Windows;
these cover the decision logic the launcher shares across platforms.
"""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import robin_windows as rw


class FindTorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _touch(self, rel):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        return path

    def test_env_override_wins(self):
        exe = self._touch("elsewhere/tor.exe")
        found = rw.find_tor(root=self.root,
                            environ={"ROBIN_TOR_EXE": str(exe)},
                            which=lambda name: None)
        self.assertEqual(found, exe)

    def test_bundled_tor_folder(self):
        exe_name = "tor.exe" if rw.IS_WINDOWS else "tor"
        exe = self._touch(f"tor/{exe_name}")
        found = rw.find_tor(root=self.root, environ={},
                            which=lambda name: None)
        self.assertEqual(found, exe)

    def test_path_fallback(self):
        found = rw.find_tor(root=self.root, environ={},
                            which=lambda name: "/usr/bin/tor")
        self.assertEqual(found, Path("/usr/bin/tor"))

    def test_missing_returns_none(self):
        with mock.patch.object(rw, "IS_WINDOWS", False):
            found = rw.find_tor(root=self.root, environ={},
                                which=lambda name: None)
        self.assertIsNone(found)


    def test_bad_env_override_warns_and_falls_through(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            found = rw.find_tor(
                root=self.root,
                environ={"ROBIN_TOR_EXE": str(self.root / "nope.exe")},
                which=lambda name: "/usr/bin/tor")
        self.assertEqual(found, Path("/usr/bin/tor"))
        self.assertIn("ROBIN_TOR_EXE", err.getvalue())
        self.assertIn("not a file", err.getvalue())


class EnsureTorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.log = self.root / "tor-notices.log"
        self.log.write_text("Bootstrapped 100% (done)\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_already_listening_keeps_log_and_skips_start(self):
        started = []
        ready, log_path, did_start = rw.ensure_tor(
            self.log,
            check_port=lambda: True,
            find=lambda: self.fail("find_tor should not run"),
            start=lambda exe, log: started.append(exe),
            wait_port=lambda: self.fail("wait_for_port should not run"))
        self.assertTrue(ready)
        self.assertFalse(did_start)
        self.assertEqual(started, [])
        # The bootstrapped line survives, so the bootstrap check is
        # instant on every launch after the first.
        self.assertIn("Bootstrapped 100%",
                      self.log.read_text(encoding="utf-8"))
        self.assertTrue(rw.wait_for_bootstrap(
            log_path, timeout=0, sleep=lambda s: None))

    def test_starting_tor_truncates_log_first(self):
        seen_at_start = []

        def fake_start(exe, log):
            seen_at_start.append(
                Path(log).read_text(encoding="utf-8"))

        ready, log_path, did_start = rw.ensure_tor(
            self.log,
            check_port=lambda: False,
            find=lambda: Path("/fake/tor.exe"),
            start=fake_start,
            wait_port=lambda: True)
        self.assertTrue(ready)
        self.assertTrue(did_start)
        self.assertEqual(seen_at_start, [""])

    def test_missing_tor_reports_not_ready(self):
        ready, _, did_start = rw.ensure_tor(
            self.log,
            check_port=lambda: False,
            find=lambda: None,
            start=lambda exe, log: self.fail("start should not run"),
            wait_port=lambda: True)
        self.assertFalse(ready)
        self.assertFalse(did_start)
        self.assertIn("Bootstrapped 100%",
                      self.log.read_text(encoding="utf-8"))


class WaitTests(unittest.TestCase):
    def test_wait_for_port_eventually(self):
        answers = iter([False, False, True])
        self.assertTrue(rw.wait_for_port(
            timeout=30, sleep=lambda s: None,
            check=lambda port: next(answers)))

    def test_wait_for_bootstrap_reads_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "tor.log"
            log.write_text("Bootstrapped 50%\n", encoding="utf-8")
            self.assertFalse(rw.wait_for_bootstrap(
                log, timeout=0.01, sleep=lambda s: None))
            log.write_text("Bootstrapped 100% (done)\n", encoding="utf-8")
            self.assertTrue(rw.wait_for_bootstrap(
                log, timeout=5, sleep=lambda s: None))

    def test_no_log_means_port_stands(self):
        self.assertTrue(rw.wait_for_bootstrap(None))


class DefaultsTests(unittest.TestCase):
    def test_ollama_defaults_to_localhost(self):
        env = {}
        rw.apply_windows_defaults(env)
        self.assertEqual(env["OLLAMA_BASE_URL"], "http://127.0.0.1:11434")
        self.assertTrue(env["ROBIN_TOR_LOG"].endswith("tor-notices.log"))

    def test_existing_values_kept(self):
        env = {"OLLAMA_BASE_URL": "http://example:1"}
        rw.apply_windows_defaults(env)
        self.assertEqual(env["OLLAMA_BASE_URL"], "http://example:1")

    def test_ensure_env_file_copies_example_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env.example").write_text("KEY=\n", encoding="utf-8")
            self.assertTrue(rw.ensure_env_file(root))
            self.assertEqual((root / ".env").read_text(encoding="utf-8"),
                             "KEY=\n")
            (root / ".env").write_text("KEY=real\n", encoding="utf-8")
            self.assertFalse(rw.ensure_env_file(root))
            self.assertEqual((root / ".env").read_text(encoding="utf-8"),
                             "KEY=real\n")


if __name__ == "__main__":
    unittest.main()
