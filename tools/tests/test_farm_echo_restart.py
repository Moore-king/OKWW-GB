"""刷 4C 声骸「重新挑战」点击复核+重试回归（2026-12-26 群友反馈）。

背景：点「重新挑战」后被游戏吞掉（弹窗进场动画期 OCR 框偏 16px 的那一帧/偶发丢点击）时，
旧逻辑点完只做一次 wait_in_team_and_world(120) 盲等，超时就把整夜任务停掉。
修复：ESC 后等弹窗稳定 0.5s 再取按钮框；点后宽限期复核弹窗是否还在，还在就重新取框再点
（最多 3 次、总时长仍 120s 封顶）；弹窗始终在报「未能确认按钮」，加载超时才报「加载超时」。

运行（宿主内嵌 python，offscreen，无需游戏）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_farm_echo_restart.py" -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def time(self):
        return self.t


class _Box:
    """OCR 命中的「重新挑战」文字框（只需要真值与非 str 判定；每次读都生成新对象）。"""

    def __init__(self, seq):
        self.seq = seq
        self.name = '重新挑战'

    def __repr__(self):
        return f'_Box(seq={self.seq})'


class _FakeFarmTask:
    """只实现 restart_in_realm 用到的接口（不植入真实任务/引擎）。"""

    RECHALLENGE_LOAD_TIMEOUT = 120
    RECHALLENGE_MAX_CLICKS = 3
    RECHALLENGE_STILL_OPEN_AFTER = 3.0

    def __init__(self, clock, click_handler=None, *, dialog_open=False, first_state=None):
        self.clock = clock
        self.click_handler = click_handler
        self.dialog_open = dialog_open
        self.first_state = first_state
        self.loaded = False
        self.load_at = None
        self.esc_count = 0
        self.dialog_opened_at = None
        self.click_times = []
        self.clicked_boxes = []
        self.sleeps = []
        self.settles = []
        self.box_seq = 0

    def tr(self, message):
        return message

    def send_key(self, key, after_sleep=0):
        if key == 'esc':
            self.esc_count += 1
            if not self.dialog_open:
                self.dialog_open = True
                self.dialog_opened_at = self.clock.t
        self.clock.t += after_sleep

    def realm_restart_state(self, *, allow_realm=True):
        if self.first_state is not None:
            state, self.first_state = self.first_state, None
            return state
        if self.dialog_open:
            self.box_seq += 1
            return _Box(self.box_seq)
        if allow_realm and not self.loaded:
            return 'realm'
        return None

    def in_team_and_world(self):
        return self.loaded and (self.load_at is None or self.clock.t >= self.load_at)

    def accept_click(self, load_delay=4.0):
        """点击生效：弹窗关闭，load_delay 秒后进入队伍/大世界。"""
        self.dialog_open = False
        self.loaded = True
        self.load_at = self.clock.t + load_delay

    def click(self, state, after_sleep=0):
        self.clicked_boxes.append(state)
        self.click_times.append(self.clock.t)
        self.clock.t += after_sleep
        if self.click_handler is not None:
            self.click_handler(self, len(self.click_times))

    def sleep(self, timeout):
        self.sleeps.append(timeout)
        self.clock.t += timeout

    def wait_until(self, condition, time_out=0, settle_time=-1, raise_if_not_found=False, **_kw):
        limit = time_out if time_out and time_out > 0 else 30
        start = self.clock.t
        settled = None
        while self.clock.t - start <= limit + 1e-9:
            result = condition()
            if result:
                if settle_time and settle_time > 0:
                    if settled is not None and self.clock.t - settled > settle_time:
                        self.settles.append(settle_time)
                        return result
                    if settled is None:
                        settled = self.clock.t
                    self.clock.t += 0.25
                    continue
                return result
            settled = None
            self.clock.t += 0.25
        if raise_if_not_found:
            raise AssertionError('wait_until timeout in fake task')
        return None


class RestartInRealmTest(unittest.TestCase):

    def setUp(self):
        from src.task import FarmEchoTask as farm_module
        self.mod = farm_module
        self.clock = _Clock()
        patcher = mock.patch.object(farm_module, 'time', self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _run(self, task):
        if not hasattr(task, 'rechallenge_click_result'):
            task.rechallenge_click_result = self.mod.FarmEchoTask.rechallenge_click_result.__get__(task)
        self.mod.FarmEchoTask.restart_in_realm(task)
        return task

    def test_normal_click_settles_dialog_then_returns_after_load(self):
        def handler(task, n):
            task.accept_click(load_delay=4.0)

        task = _FakeFarmTask(self.clock, handler)
        self._run(task)
        self.assertEqual(task.esc_count, 1)
        self.assertEqual(len(task.clicked_boxes), 1)
        # 弹窗稳定（settle_time=0.5）后才点：点击时刻晚于弹窗出现 ≥0.5s
        self.assertIn(0.5, task.settles)
        self.assertGreaterEqual(task.click_times[0] - task.dialog_opened_at, 0.5)
        # 进队后的结尾 sleep(0.5) 保留（与 wait_in_team_and_world 原尾部一致）
        self.assertIn(0.5, task.sleeps)

    def test_swallowed_first_click_is_retried_with_fresh_box(self):
        def handler(task, n):
            if n == 1:
                return  # 点击被吞：弹窗留在原地
            task.accept_click(load_delay=4.0)

        task = _FakeFarmTask(self.clock, handler)
        self._run(task)
        self.assertEqual(task.esc_count, 1)
        self.assertEqual(len(task.clicked_boxes), 2)
        first, second = task.clicked_boxes
        self.assertNotEqual(first.seq, second.seq)       # 重点前重新取了按钮框
        self.assertGreaterEqual(task.click_times[1] - task.click_times[0], 3.0)

    def test_all_three_clicks_swallowed_raises_verify_error(self):
        task = _FakeFarmTask(self.clock, lambda task, n: None)
        with self.assertRaises(self.mod.RealmRestartError) as ctx:
            self._run(task)
        self.assertEqual(len(task.clicked_boxes), 3)
        self.assertEqual(str(ctx.exception), 'Could not verify the Rechallenge button. Stopped.')
        # 三次都在 120s 总预算内，不会拖成 3×120s
        elapsed = self.clock.t - 1000.0
        self.assertLess(elapsed, 60.0)

    def test_accepted_click_but_load_never_finishes_raises_timeout(self):
        def handler(task, n):
            task.dialog_open = False   # 点击生效、加载开始……但一直不回来
            task.loaded = False

        task = _FakeFarmTask(self.clock, handler)
        with self.assertRaises(self.mod.RealmRestartError) as ctx:
            self._run(task)
        self.assertEqual(len(task.clicked_boxes), 1)
        self.assertEqual(str(ctx.exception), 'Rechallenge did not finish loading. Stopped.')
        self.assertGreaterEqual(self.clock.t - 1000.0, 120.0)
        self.assertLess(self.clock.t - 1000.0, 125.0)

    def test_world_state_raises_verify_error_without_click(self):
        task = _FakeFarmTask(self.clock, first_state='world')
        with self.assertRaises(self.mod.RealmRestartError) as ctx:
            self._run(task)
        self.assertEqual(task.esc_count, 0)
        self.assertEqual(task.clicked_boxes, [])
        self.assertEqual(str(ctx.exception), 'Could not verify the Rechallenge button. Stopped.')

    def test_preopened_dialog_clicks_without_esc(self):
        def handler(task, n):
            task.accept_click(load_delay=4.0)

        task = _FakeFarmTask(self.clock, handler, dialog_open=True)
        self._run(task)
        self.assertEqual(task.esc_count, 0)
        self.assertEqual(len(task.clicked_boxes), 1)


if __name__ == '__main__':
    unittest.main()
