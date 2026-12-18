"""队列执行器：在 TaskExecutor 之上按方案顺序驱动 onetime 任务。

不动框架的执行循环——只做编排：
1. 记录各任务原有 enabled 状态，启动时禁用全部 onetime 任务（防止框架按
   自己的顺序抢跑）；
2. 按队列逐项 enable + enqueue_onetime_task，轮询等待该轮结束（框架跑完
   onetime 任务会自动 disable）；
3. 失败判定订阅 communicate.notification（框架异常时第 3 个参数为 True、
   第 2 个参数是任务名）；失败后该项结束，按 on_fail 决定继续/中止；
4. 结束后恢复原有 enabled 状态。

串流/远程链路相关注意：任务暂停走 executor.paused，按键释放看护与点击
时序放宽在 stealthfw 层实现，本模块不重复处理。
"""
import threading
import time

from ok.core.events import communicate

PENDING = 'pending'
RUNNING = 'running'
SUCCESS = 'success'
FAILED = 'failed'
SKIPPED = 'skipped'
STOPPED = 'stopped'

POLL_INTERVAL = 0.3
# 单轮硬超时：任务卡死时(截图冻结/等待条件永不满足)不至于让队列永远等它。
# 框架自身的 start_timeout 也会兜底，这里是更外层的保险。
MAX_LOOP_SECONDS = 40 * 60


class QueueRunner:
    def __init__(self):
        self.executor = None
        self.items = []
        self.statuses = []       # 与 items 等长: PENDING/RUNNING/...
        self.current_index = None
        self.running = False
        self._stop = threading.Event()
        self._skip = threading.Event()
        self._thread = None
        self._failures = set()   # 本轮报告过异常的任务名
        self._lock = threading.Lock()
        self.on_update = None    # UI 回调(线程内调用, UI 层自行转回主线程)
        self._subscribed = False
        communicate.notification.connect(self._on_notification)
        self._subscribed = True

    # ---- notification 订阅 -------------------------------------------------
    def _on_notification(self, message, name, error, *rest):
        if error and name:
            with self._lock:
                self._failures.add(str(name))

    # ---- 对外控制 ----------------------------------------------------------
    def start(self, items, executor):
        if self.running:
            return False
        self.executor = executor
        self.items = list(items)
        self.statuses = [PENDING] * len(self.items)
        self._stop.clear()
        self._skip.clear()
        self.running = True
        self._thread = threading.Thread(target=self._run, name='TaskQueueRunner', daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        self._skip.clear()

    def skip_current(self):
        self._skip.set()

    def pause(self):
        if self.executor is not None:
            self.executor.paused = True

    def resume(self):
        if self.executor is not None:
            self.executor.paused = False

    def is_paused(self):
        return bool(self.executor is not None and getattr(self.executor, 'paused', False))

    def _notify(self):
        if self.on_update:
            try:
                self.on_update()
            except Exception:
                pass

    # ---- 主流程 ------------------------------------------------------------
    def _run(self):
        executor = self.executor
        saved_enabled = {}
        try:
            for task in list(executor.onetime_tasks):
                saved_enabled[task.__class__.__name__] = task.enabled
                task.disable()
            for index, item in enumerate(self.items):
                if self._stop.is_set():
                    self.statuses[index] = STOPPED
                    self._notify()
                    continue
                ok = self._run_item(index, item)
                if not ok and self._stop.is_set():
                    self.statuses[index] = STOPPED
                elif not ok and item.on_fail == 'stop':
                    self.statuses[index] = FAILED
                    self._notify()
                    for rest in range(index + 1, len(self.items)):
                        self.statuses[rest] = STOPPED
                    break
                self._notify()
        finally:
            for name, was_enabled in saved_enabled.items():
                task = executor.get_task_by_class_name(name)
                if task is not None:
                    (task.enable if was_enabled else task.disable)()
            self.running = False
            self.current_index = None
            self._notify()

    def _run_item(self, index, item):
        executor = self.executor
        task = executor.get_task_by_class_name(item.task)
        if task is None:
            self.statuses[index] = SKIPPED
            self._notify()
            return True   # 任务不存在不算队列失败, 跳过继续
        if item.requires:
            require_ok = any(
                self.items[i].task == item.requires and self.statuses[i] == SUCCESS
                for i in range(index)
            )
            if not require_ok:
                self.statuses[index] = SKIPPED
                self._notify()
                return True
        self.statuses[index] = RUNNING
        self.current_index = index
        self._notify()
        outcome = self._run_loops(task, item)
        if self._stop.is_set():
            self.statuses[index] = STOPPED
        else:
            self.statuses[index] = SUCCESS if outcome else FAILED
        self.current_index = None
        self._notify()
        return outcome

    def _run_loops(self, task, item):
        executor = self.executor
        for loop in range(max(1, item.loops)):
            if self._stop.is_set():
                return False
            self._skip.clear()
            with self._lock:
                self._failures.discard(item.task)
            task.enable()
            executor.enqueue_onetime_task(task)
            deadline = time.time() + MAX_LOOP_SECONDS
            # 等待本轮结束: 框架跑完/异常后都会 disable
            while task.enabled and not self._stop.is_set():
                if self._skip.is_set():
                    task.disable()
                    break
                if time.time() > deadline:
                    task.disable()
                    with self._lock:
                        self._failures.add(item.task)
                    break
                time.sleep(POLL_INTERVAL)
            failed = item.task in self._failures
            if self._stop.is_set():
                return False
            if self._skip.is_set():
                self._skip.clear()
                return False  # 跳过按失败论处(该项未完成), 失败策略决定是否继续
            if failed:
                return False
        return True
