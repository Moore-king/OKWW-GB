"""stealthfw 回归测试（P0-5）。

运行（用宿主内嵌 python 即可，无需启动游戏）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_stealthfw.py" -v

覆盖：naming 稳定性/轮换面、shadow 僵尸识别与清理、junction 拒绝大目录复制、
artifact_guard 精确路径匹配/误伤、selfcheck 输出、identity 环境清洗、adapters 补丁点。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))


class TestNaming(unittest.TestCase):
    def setUp(self):
        from stealthfw import naming
        self.naming = naming

    def test_stable_fields_survive_seed_rotation(self):
        stable_keys = ("shadow_parent", "shadow_dir", "exe_name", "loader_name",
                       "log_basename", "overlay_class", "thread_prefix",
                       "clipboard_class", "tray_class")
        a = self.naming.install("a" * 32, install_root=r"C:\Fake\OKWW-GB")
        first = {k: a[k] for k in stable_keys}
        for seed in ("b" * 32, "c" * 32, "d" * 32):
            b = self.naming.install(seed, install_root=r"C:\Fake\OKWW-GB")
            self.assertEqual({k: b[k] for k in stable_keys}, first)
            self.assertRegex(b["log_basename"], r"^(runtime|session|service|activity|console)-[0-9a-f]{4}$")
            self.assertRegex(os.path.basename(b["shadow_dir"]), r"^[0-9a-f]{8}$")

    def test_rotating_fields_change_with_seed(self):
        titles, prefixes, mutexes = set(), set(), set()
        for seed in ("a" * 32, "b" * 32, "c" * 32, "d" * 32):
            s = self.naming.install(seed, install_root=r"C:\Fake\OKWW-GB")
            titles.add(s["gui_title"])
            prefixes.add(s["temp_prefix"])
            mutexes.add(s["mutex"])
        self.assertGreater(len(titles), 1)
        self.assertGreater(len(prefixes), 1)
        self.assertGreater(len(mutexes), 1)

    def test_install_root_changes_layout(self):
        a = self.naming.install("a" * 32, install_root=r"C:\Fake\A")
        b = self.naming.install("a" * 32, install_root=r"C:\Fake\B")
        self.assertNotEqual(a["shadow_dir"], b["shadow_dir"])


class TestShadowCleanup(unittest.TestCase):
    def setUp(self):
        from stealthfw import shadow
        self.shadow = shadow
        self.tmp = tempfile.TemporaryDirectory()
        self.parent = Path(self.tmp.name) / "Programs"
        self.parent.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _make_shadow(self, name, owner=None, runtime=True, app_target=None):
        path = self.parent / name
        path.mkdir()
        if runtime:
            (path / "python312.dll").write_bytes(b"dll")
        if owner is not None:
            (path / "owner.txt").write_text(owner, encoding="utf-8")
        if app_target is not None:
            os.symlink(app_target, path / "app", target_is_directory=True)
        return path

    def test_zombie_and_stale_detected(self):
        sh = self.shadow
        zombie = self._make_shadow("1111aaaa", runtime=True)
        stale = self._make_shadow("2222bbbb.stale-1797825746", runtime=True)
        self.assertTrue(sh._looks_like_shadow(str(zombie)))
        self.assertTrue(sh._looks_like_shadow(str(stale)))
        self.assertTrue(sh._is_our_stale(str(stale)))

    def test_cleanup_removes_ours_keeps_foreign(self):
        sh = self.shadow
        ours = self._make_shadow("1111aaaa", owner=sh.SHADOW_OWNER_HEX)
        stale = self._make_shadow("2222bbbb.stale-1797825746")
        foreign = self._make_shadow("3333cccc", owner="deadbeef00")
        # 没有指向目标会按 owner / 结构指纹认领；有目标且目标是别的安装时跳过
        keep = self.shadow.cleanup_orphans(current_root=str(self.parent / "current"),
                                           current_app=r"C:\Fake\Install",
                                           parents=[str(self.parent)])
        self.assertIn(str(ours), keep)
        self.assertIn(str(stale), keep)
        self.assertFalse(ours.exists())
        self.assertFalse(stale.exists())
        self.assertTrue(foreign.exists())

    def test_count_our_shadows(self):
        sh = self.shadow
        self._make_shadow("1111aaaa", owner=sh.SHADOW_OWNER_HEX)
        self._make_shadow("3333cccc", owner="deadbeef00")
        count = sh.count_our_shadows(current_root=str(self.parent / "nope"),
                                    current_app=r"C:\Fake\Install",
                                    parents=[str(self.parent)])
        self.assertEqual(count, 1)


class TestJunctionCopyPolicy(unittest.TestCase):
    def setUp(self):
        from stealthfw import shadow
        self.shadow = shadow
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.target = self.base / "target"
        self.target.mkdir()
        (self.target / "a.txt").write_text("hello", encoding="utf-8")
        self.link = self.base / "out" / "link"

    def tearDown(self):
        self.tmp.cleanup()

    def test_refuses_large_copy_fallback(self):
        failed = mock.Mock(returncode=1, stdout=b"", stderr=b"blocked")
        with mock.patch.object(self.shadow.subprocess, "run", return_value=failed), \
                mock.patch.object(self.shadow.shutil, "copytree",
                                  side_effect=AssertionError("must not copy")):
            with self.assertRaises(OSError) as ctx:
                self.shadow._junction(str(self.link), str(self.target))
        self.assertIn("refusing to copy", str(ctx.exception))
        self.assertFalse(self.link.exists())

    def test_small_dir_copy_allowed_only_when_explicit(self):
        failed = mock.Mock(returncode=1, stdout=b"", stderr=b"blocked")
        with mock.patch.object(self.shadow.subprocess, "run", return_value=failed):
            mode = self.shadow._junction(str(self.link), str(self.target), allow_copy=True)
        self.assertEqual(mode, "copy")
        self.assertTrue((self.link / "a.txt").is_file())

    def test_copy_limit_enforced(self):
        failed = mock.Mock(returncode=1, stdout=b"", stderr=b"blocked")
        with mock.patch.object(self.shadow.subprocess, "run", return_value=failed):
            with self.assertRaises(OSError):
                self.shadow._junction(str(self.link), str(self.target),
                                      allow_copy=True, copy_limit=1)


class TestArtifactGuard(unittest.TestCase):
    def setUp(self):
        from stealthfw import artifact_guard, naming
        self.ag = artifact_guard
        self.naming = naming
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name) / "OKWW-GB"
        self.working = base / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
        self.working.mkdir(parents=True)
        self.install = base
        self.shadow_root = Path(self.tmp.name) / "shadow"
        self.shadow_root.mkdir()
        self._cwd = os.getcwd()
        os.chdir(self.working)
        self.naming.install("a" * 32, install_root=str(self.working))
        self.naming._state["shadow_dir"] = str(self.shadow_root)

    def tearDown(self):
        os.chdir(self._cwd)
        self.tmp.cleanup()

    def test_matches_exact_runtime_paths_only(self):
        m = self.ag._matches
        self.assertTrue(m(str(self.working / "logs" / "x.log")))
        self.assertTrue(m(str(self.shadow_root / "Host.exe")))
        self.assertTrue(m(str(self.install / "OKWW-GB 启动.cmd")))
        self.assertFalse(m("D:\\notes\\ok-ww-guide.txt"))
        self.assertFalse(m("D:\\notes\\about-ok-script.txt"))
        self.assertFalse(m("ok-ww"))
        self.assertFalse(m(str(self.install / "docs" / "DEVLOG.md")))
        self.assertFalse(m(str(self.install / "other-shortcut.lnk")))
        self.assertFalse(m(str(self.working) + "2\\x.py"))

    def test_scrub_recent_only_removes_our_targets(self):
        appdata = Path(self.tmp.name) / "appdata"
        recent = appdata / "Microsoft" / "Windows" / "Recent"
        recent.mkdir(parents=True)
        (recent / "ours.lnk").write_bytes(str(self.working / "main.py").encode("utf-16-le"))
        (recent / "shadow.lnk").write_bytes(str(self.shadow_root / "Host.exe").encode("utf-16-le"))
        (recent / "doc.lnk").write_bytes(str(self.install / "docs" / "DEVLOG.md").encode("utf-16-le"))
        (recent / "other.lnk").write_bytes("D:\\notes\\ok-ww\\readme.txt".encode("utf-16-le"))
        with mock.patch.dict(os.environ, {"APPDATA": str(appdata)}):
            result = self.ag.scrub_recent()
        self.assertEqual(result, "removed 2")
        self.assertFalse((recent / "ours.lnk").exists())
        self.assertFalse((recent / "shadow.lnk").exists())
        self.assertTrue((recent / "doc.lnk").exists())
        self.assertTrue((recent / "other.lnk").exists())

    def test_userassist_off_by_default(self):
        self.assertEqual(self.ag.scrub_userassist(), "off")


class TestLogCleanup(unittest.TestCase):
    def test_removes_legacy_random_logs_and_old_backups(self):
        from stealthfw import maintenance, naming
        naming.install("a" * 32, install_root=r"C://Fake//OKWW-GB")
        current = naming.get("log_basename") + ".log"
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / "logs"
            logs.mkdir()
            keep = [current, current + ".2026-12-24"]
            legacy = ["activity-699a.log", "activity-699a.2026-12-09.log",
                      "service-78aa.2026-12-11.log", "runtime-1234.2026-12-01.log"]
            unrelated = ["ok-script.log", "watchdog.log", "axis_runs.json"]
            for name in keep + legacy + unrelated:
                (logs / name).write_text("x", encoding="utf-8")
            result = maintenance.cleanup_logs(tmp)
            self.assertEqual(result["removed"], len(legacy))
            for name in keep + unrelated:
                self.assertTrue((logs / name).exists(), name)
            for name in legacy:
                self.assertFalse((logs / name).exists(), name)


class TestSelfcheck(unittest.TestCase):
    def test_hits(self):
        from stealthfw import selfcheck
        self.assertEqual(selfcheck._hits("C:\\ok-ww\\main.py"), ["ok-ww"])
        self.assertEqual(selfcheck._hits("C:\\runtime\\main.py"), [])

    def test_format_and_out_path(self):
        from stealthfw import selfcheck
        data = {"checks": [{"name": "a", "ok": True, "detail": "x"},
                           {"name": "b", "ok": False, "detail": "y"}], "failures": []}
        data["failures"] = [c for c in data["checks"] if not c["ok"]]
        text = selfcheck.format_text(data)
        self.assertIn("1 user-mode surface(s) still exposed", text)
        self.assertIn("kernel/memory/behavioral layers are NOT verified", text)
        self.assertIn("[FAIL] b", text)
        self.assertEqual(selfcheck.out_path(["--out", "x.json"]), "x.json")
        self.assertEqual(selfcheck.out_path(["--out=y.json"]), "y.json")
        self.assertIsNone(selfcheck.out_path([]))

    def test_write_report_and_main_exit(self):
        from stealthfw import selfcheck
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "r.json")
            data = {"checks": [{"name": "a", "ok": False, "detail": "bad"}],
                    "failures": [{"name": "a", "ok": False, "detail": "bad"}]}
            with mock.patch.object(selfcheck, "collect", return_value=data):
                rc = selfcheck.main(["--json", "--no-install", "--out", out])
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(Path(out).read_text(encoding="utf-8")), data)


class TestIdentityAndAdapters(unittest.TestCase):
    def test_sanitize_path_list(self):
        from stealthfw import identity
        self.assertEqual(identity._sanitize_path_list(
            r"C:\Windows;C:\ok-ww\app;D:\tools", r"C:\ok-ww"), r"C:\Windows;D:\tools")
        self.assertIsNone(identity._sanitize_path_list(r"C:\Windows;D:\tools", r"C:\ok-ww"))

    def test_host_adapter_targets_exist(self):
        """升级 ok-ww 后先跑这条：内部属性改名会让 adapters patch 静默失效。"""
        checks = [
            ("ok.util.logger", ["config_logger"]),
            ("ok.util.process", ["_read_owner_info", "_read_owner_pid", "_retain_mutex"]),
            ("ok.util.Analytics", ["Analytics"]),
            ("ok.util.win32_window", ["get_exe_by_hwnd"]),
            ("ok.util.window", ["get_exe_by_hwnd"]),
        ]
        import importlib
        missing = []
        for module_name, names in checks:
            try:
                module = importlib.import_module(module_name)
            except Exception as error:  # noqa: BLE001
                missing.append(f"{module_name}:import({type(error).__name__})")
                continue
            for name in names:
                if not hasattr(module, name):
                    missing.append(f"{module_name}.{name}")
        self.assertEqual(missing, [])


class TestExtras(unittest.TestCase):
    def test_logs_stats(self):
        from stealthfw import selfcheck
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / "logs"
            (logs / "sub").mkdir(parents=True)
            (logs / "a.log").write_text("12345", encoding="utf-8")
            (logs / "sub" / "b.log").write_text("123", encoding="utf-8")
            self.assertEqual(selfcheck._logs_stats(tmp), (2, 8))

    def test_win_guard_plugin_whitelist(self):
        from stealthfw import win_guard
        calls = []
        win_guard._whitelisted.clear()
        with mock.patch.object(win_guard, "own_windows", return_value=[101, 102, 103]), \
                mock.patch.object(win_guard, "is_overlay_whitelisted",
                                  side_effect=lambda h: h == 101 or bool(win_guard._get_exstyle(h) & 0x20)), \
                mock.patch.object(win_guard, "harden_window", side_effect=lambda h, **kw: calls.append(h) or {}), \
                mock.patch.object(win_guard, "title_of", return_value="neutral"), \
                mock.patch.object(win_guard, "_get_exstyle", side_effect=lambda h: 0x20 if h == 102 else 0):
            win_guard.register_overlay(hwnd=101, reason="test-overlay")
            # 101 = 显式登记；102 = WS_EX_TRANSPARENT 自动豁免；103 = 普通窗口照常加固
            win_guard.harden_own_windows()
        self.assertEqual(calls, [103])
        win_guard.unregister_overlay(hwnd=101)
        self.assertNotIn(101, win_guard._whitelisted)

    def test_stream_modules_lazy_loaded(self):
        import importlib
        for name in ("stealthfw.moonlight_stream", "stealthfw.browser_stream"):
            sys.modules.pop(name, None)
        import stealthfw.adapters as adapters
        importlib.reload(adapters)
        self.assertNotIn("stealthfw.moonlight_stream", sys.modules)
        self.assertNotIn("stealthfw.browser_stream", sys.modules)
        self.assertEqual(adapters.uninstall.__name__, "uninstall")


class TestRhythm(unittest.TestCase):
    def setUp(self):
        from stealthfw import _state, rhythm
        self.rhythm = rhythm
        self.state = _state
        self.old = _state.settings
        self._set({})
        rhythm.reset_counters()

    def tearDown(self):
        self.state.settings = self.old
        self.rhythm.reset_counters()

    def _set(self, overrides):
        base = {"task_wait_min_wait": 2.0, "task_wait_max_extra": 0.30,
                "task_wait_long_min": 5.0, "task_wait_long_extra": 0.35,
                "task_wait_short_extra": 0.25, "task_wait_micro_min": 0.05,
                "task_wait_micro_extra": 0.10, "task_wait_medium_early": 0.03,
                "task_wait_long_early": 0.06, "pause_prob": 0.0,
                "pause_ms": [100, 700], "rest_every": 0, "rest_ms": [400, 1200]}
        base.update(overrides)
        self.state.settings = {"behavior": base}

    def test_long_wait_two_sided_and_bounded(self):
        import random
        rng = random.Random(42)
        samples = [self.rhythm.adjust_wait(10.0, rng) for _ in range(800)]
        vals = [v for v, m in samples]
        self.assertTrue(any(m["early"] for v, m in samples))
        self.assertTrue(any(m["late"] for v, m in samples))
        self.assertGreaterEqual(min(vals), 9.4 - 1e-9)   # <=6% early
        self.assertLessEqual(max(vals), 13.5 + 1e-9)   # <=35% late
        for v, m in samples:
            if m["early"]:
                self.assertLess(v, 10.0)
            if m["late"]:
                self.assertGreater(v, 10.0)
            self.assertAlmostEqual(v - 10.0, m["jitter_s"], places=6)

    def test_medium_two_sided_short_and_micro_never_early(self):
        import random
        rng = random.Random(7)
        med = [self.rhythm.adjust_wait(3.0, rng) for _ in range(500)]
        self.assertTrue(any(m["early"] for v, m in med))
        self.assertTrue(any(m["late"] for v, m in med))
        self.assertTrue(all(2.91 - 1e-9 <= v <= 3.9 + 1e-9 for v, m in med))
        short = [self.rhythm.adjust_wait(1.0, rng) for _ in range(300)]
        self.assertFalse(any(m["early"] for v, m in short))
        self.assertTrue(all(1.0 <= v <= 1.25 + 1e-9 for v, m in short))
        micro = [self.rhythm.adjust_wait(0.1, rng) for _ in range(300)]
        self.assertFalse(any(m["early"] for v, m in micro))
        self.assertTrue(all(0.1 <= v <= 0.11 + 1e-9 for v, m in micro))
        tiny, meta = self.rhythm.adjust_wait(0.01, rng)
        self.assertEqual(tiny, 0.01)
        self.assertEqual(meta["tier"], "none")

    def test_zero_config_disables_everything(self):
        self._set({"task_wait_long_extra": 0, "task_wait_long_early": 0,
                   "task_wait_max_extra": 0, "task_wait_medium_early": 0,
                   "task_wait_short_extra": 0, "task_wait_micro_extra": 0,
                   "pause_prob": 0, "rest_every": 0})
        import random
        rng = random.Random(1)
        for t in (10.0, 3.0, 1.0, 0.1):
            v, m = self.rhythm.adjust_wait(t, rng)
            self.assertEqual(v, t)
            self.assertEqual(m["jitter_s"], 0.0)

    def test_pause_only_on_flow_tiers(self):
        self._set({"task_wait_long_extra": 0, "task_wait_long_early": 0,
                   "task_wait_max_extra": 0, "task_wait_medium_early": 0,
                   "task_wait_short_extra": 0, "task_wait_micro_extra": 0,
                   "pause_prob": 1.0, "pause_ms": [100, 200], "rest_every": 0})
        import random
        rng = random.Random(3)
        v, m = self.rhythm.adjust_wait(3.0, rng)
        self.assertTrue(0.1 - 1e-9 <= m["pause_s"] <= 0.2 + 1e-9)
        self.assertAlmostEqual(v, 3.0 + m["pause_s"], places=6)
        v2, m2 = self.rhythm.adjust_wait(1.0, rng)  # short: never paused
        self.assertEqual(m2["pause_s"], 0.0)
        self.assertEqual(v2, 1.0)

    def test_periodic_rest_on_flow_tiers(self):
        self._set({"task_wait_long_extra": 0, "task_wait_long_early": 0,
                   "task_wait_max_extra": 0, "task_wait_medium_early": 0,
                   "task_wait_short_extra": 0, "task_wait_micro_extra": 0,
                   "pause_prob": 0, "rest_every": 3, "rest_ms": [300, 400]})
        import random
        rng = random.Random(5)
        metas = [self.rhythm.adjust_wait(3.0, rng)[1] for _ in range(4)]
        self.assertEqual([m["rest"] for m in metas], [False, False, True, False])
        self.assertTrue(0.3 - 1e-9 <= metas[2]["rest_s"] <= 0.4 + 1e-9)
        self.assertEqual(self.rhythm.flow_sleep_count(), 4)
        self.rhythm.adjust_wait(1.0, rng)  # short 不计数
        self.assertEqual(self.rhythm.flow_sleep_count(), 4)


class TestTaskWaitAdapter(unittest.TestCase):
    def test_wrapper_applies_rhythm_and_debug_exact(self):
        import types
        from stealthfw import adapters, _state, rhythm
        from ok.task.TaskExecutor import TaskExecutor
        old_settings = _state.settings
        orig = TaskExecutor.sleep
        seen = []

        def fake(self, timeout):
            seen.append(timeout)
            return "slept"

        fake._sfw = False
        _state.settings = {"behavior": {
            "task_wait_min_wait": 2.0, "task_wait_max_extra": 0.30,
            "task_wait_long_min": 5.0, "task_wait_long_extra": 0.35,
            "task_wait_short_extra": 0.25, "task_wait_micro_min": 0.05,
            "task_wait_micro_extra": 0.10, "task_wait_medium_early": 0.03,
            "task_wait_long_early": 0.06, "pause_prob": 0.0, "rest_every": 0,
            "stats_enabled": False}}
        rhythm.reset_counters()
        TaskExecutor.sleep = fake
        try:
            self.assertEqual(adapters.patch_task_wait_jitter(), "wrapped")
            dummy = types.SimpleNamespace(debug_mode=False, current_task=None)
            for _ in range(200):
                self.assertEqual(TaskExecutor.sleep(dummy, 10.0), "slept")
            self.assertTrue(any(t < 10.0 for t in seen))
            self.assertTrue(any(t > 10.0 for t in seen))
            self.assertTrue(all(9.4 - 1e-6 <= t <= 13.5 + 1e-6 for t in seen))
            dummy.debug_mode = True
            TaskExecutor.sleep(dummy, 10.0)
            self.assertEqual(seen[-1], 10.0)
        finally:
            TaskExecutor.sleep = orig
            _state.settings = old_settings
            rhythm.reset_counters()


class TestBehaviorStats(unittest.TestCase):
    def test_flush_jsonl_dedupe_and_trim(self):
        from stealthfw import behavior_stats as bs
        with tempfile.TemporaryDirectory() as tmp:
            bs.install(tmp, enabled=True, max_sessions=2)
            try:
                bs.reset_session()
                bs.record_sleep(10.0, 9.5, {"tier": "long", "early": True}, "TaskA")
                bs.record_sleep(3.0, 3.2, {"tier": "medium", "late": True, "pause_s": 0.2}, "TaskB")
                bs.record_sleep(3.0, 3.0, {"tier": "medium"}, "TaskB")
                bs.record_input()
                bs.record_input()
                self.assertTrue(bs.flush())
                path = Path(tmp) / "logs" / "behavior_stats.jsonl"
                lines = path.read_text(encoding="utf-8").strip().splitlines()
                self.assertEqual(len(lines), 1)
                data = json.loads(lines[0])
                self.assertEqual(data["tasks"], ["TaskA", "TaskB"])
                self.assertEqual(data["sleeps"]["count"], 3)
                self.assertEqual(data["sleeps"]["early"], 1)
                self.assertEqual(data["sleeps"]["late"], 1)
                self.assertEqual(data["sleeps"]["pause_count"], 1)
                self.assertEqual(data["sleeps"]["requested_s"], 16.0)
                self.assertEqual(data["by_tier"]["long"]["count"], 1)
                self.assertEqual(data["by_tier"]["medium"]["count"], 2)
                self.assertEqual(data["inputs"]["count"], 2)
                self.assertTrue(bs.flush())  # same session: still one line
                self.assertEqual(len(path.read_text(encoding="utf-8").strip().splitlines()), 1)
                sids = [data["session_id"]]
                for i in range(2):
                    bs.reset_session()
                    bs.record_sleep(3.0, 3.1, {"tier": "medium"})
                    bs.flush()
                    sids.append(bs.snapshot()["session_id"])
                lines = path.read_text(encoding="utf-8").strip().splitlines()
                self.assertEqual(len(lines), 2)  # trimmed to max_sessions=2
                self.assertEqual(json.loads(lines[-1])["session_id"], sids[-1])
            finally:
                bs._transport.update({"enabled": False, "installed": False})


class TestInputGap(unittest.TestCase):
    def test_min_gap_and_stats(self):
        from stealthfw import input_guard, behavior_stats, _state
        old = _state.settings
        with tempfile.TemporaryDirectory() as tmp:
            behavior_stats.install(tmp, enabled=True)
            behavior_stats.reset_session()
            _state.settings = {"input": {"humanize": True, "jitter_ms": [2, 4],
                                         "min_gap_ms": 40}}
            old_emit = input_guard._last_emit
            input_guard._last_emit = 0.0
            try:
                first = input_guard.human_delay()
                second = input_guard.human_delay()
                self.assertGreater(first, 0.0)
                self.assertGreaterEqual(second, 0.030)  # 40ms gap minus tiny elapsed
                self.assertEqual(behavior_stats.snapshot()["inputs"]["count"], 2)
            finally:
                input_guard._last_emit = old_emit
                _state.settings = old
                behavior_stats._transport.update({"enabled": False, "installed": False})



class TestUpdaterWindowHelpers(unittest.TestCase):
    def test_launcher_env_preserves_restart_values(self):
        from stealthfw import shadow
        with tempfile.TemporaryDirectory() as tmp:
            working = os.path.join(tmp, "ok-ww", "data", "apps", "ok-ww", "working")
            os.makedirs(working)
            app_dir = os.path.dirname(working)
            with open(os.path.join(app_dir, "app.json"), "w", encoding="utf-8") as handle:
                json.dump({"current_version": "v9.9.9", "current_profile": "GB"}, handle)
            generated = shadow._launcher_env({"app_dir": working})
            # 必须和 PYAPPIFY_RESTART_DIR（app 目录，不是 working）比较，否则更新后重启的
            # 「更新成功」页/注释环境变量永远被覆盖
            expected = 'if /i not "%PYAPPIFY_RESTART_DIR%"=="' + os.path.normpath(app_dir) + '" ('
            self.assertIn(expected, generated)
            self.assertIn('set "PYAPPIFY_RESTART_DIR="', generated)
            self.assertIn('set "PYAPPIFY_APP_VERSION=v9.9.9"', generated)
            self.assertIn('set "PYAPPIFY_APP_PROFILE=GB"', generated)

    def test_launch_installed_app_env_override(self):
        from stealthfw import updater_core as uc
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "OKWW-GB" / "ok-ww" / "data" / "apps" / "ok-ww"
            (app / "working" / "stealthfw").mkdir(parents=True)
            (app / "pyappify-package.json").write_text("{}", encoding="utf-8")
            launcher = app.parents[3] / "OKWW-GB 启动.cmd"
            launcher.write_text("@echo off\r\n", encoding="utf-8")
            self.assertEqual(uc.find_install_root(str(app)), app.parents[3])
            stub = Path(tmp) / "stub.py"
            marker = Path(tmp) / "marker.json"
            stub.write_text(
                "import json, os, sys\n"
                "keys = ('PYAPPIFY_APP_VERSION', 'PYAPPIFY_APP_STARTING_VERSION',\n"
                "        'PYAPPIFY_RESTART_DIR', 'PYAPPIFY_UPDATE_NOTE')\n"
                "json.dump({k: os.environ.get(k) for k in keys}, open(sys.argv[1], 'w'))\n",
                encoding="utf-8")
            old = os.environ.get("OKWW_GB_UPDATER_LAUNCH_JSON")
            os.environ["OKWW_GB_UPDATER_LAUNCH_JSON"] = json.dumps(
                [sys.executable, str(stub), str(marker)])
            try:
                proc = uc.launch_installed_app(str(app), version="v9.9.9",
                                               previous_version="v9.9.8", notes=["note"])
                proc.wait(timeout=15)
            finally:
                if old is None:
                    os.environ.pop("OKWW_GB_UPDATER_LAUNCH_JSON", None)
                else:
                    os.environ["OKWW_GB_UPDATER_LAUNCH_JSON"] = old
            data = json.loads(marker.read_text(encoding="utf-8"))
            self.assertEqual(data["PYAPPIFY_APP_VERSION"], "v9.9.9")
            self.assertEqual(data["PYAPPIFY_APP_STARTING_VERSION"], "v9.9.8")
            self.assertEqual(os.path.normcase(data["PYAPPIFY_RESTART_DIR"]),
                             os.path.normcase(str(app)))
            self.assertIn("note", data["PYAPPIFY_UPDATE_NOTE"])

    def test_updater_files_request_and_lock(self):
        from stealthfw import updater_core as uc
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "ok-ww" / "data" / "apps" / "ok-ww"
            (app / "working" / "stealthfw").mkdir(parents=True)
            (app / "pyappify-package.json").write_text("{}", encoding="utf-8")
            update_dir, gui = uc.prepare_updater_files(str(app))
            self.assertTrue((update_dir / "updater_gui.py").is_file())
            self.assertTrue((update_dir / "updater_core.py").is_file())
            request = uc.build_request(str(app), "v9.9.9", "v9.9.8", pid=4321)
            self.assertEqual(request["target_version"], "v9.9.9")
            self.assertEqual(request["previous_version"], "v9.9.8")
            self.assertEqual(request["pid"], 4321)
            self.assertIn("argv", request["relaunch"])
            if os.name == "nt":
                lock = uc.acquire_updater_lock(str(app))
                self.assertIsNotNone(lock)
                try:
                    self.assertTrue(uc.updater_running(str(app)))
                finally:
                    uc.release_updater_lock(lock)
                self.assertFalse(uc.updater_running(str(app)))

if __name__ == "__main__":
    unittest.main()
