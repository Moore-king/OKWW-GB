"""任务队列的方案持久化与顺序消毒。

队列项只存编排参数（次数/失败策略/前置条件/开关），复杂游戏参数仍在各任务
自己的配置页里改。持久化到 configs/TaskQueue.json（用户数据区，不进更新清单）。

顺序消毒借鉴 March7thAssistant 的 order_units 思路：保存的用户顺序必须能
在"任务清单变化/参数越界/旧方案导入"下安全还原——认不出的任务丢弃、重复
任务合并次数、参数越界纠正、前置条件只在合法且不指向自身时保留。
"""
import json
import os
from dataclasses import dataclass
from pathlib import Path

QUEUE_FILE = Path(__file__).resolve().parents[2] / 'configs' / 'TaskQueue.json'
VALID_ON_FAIL = ('continue', 'stop')
MIN_LOOPS, MAX_LOOPS = 1, 99
ON_FAIL_LABELS = {'continue': '继续下一项', 'stop': '停止队列'}


@dataclass
class QueueItem:
    task: str
    loops: int = 1
    on_fail: str = 'continue'
    requires: str = ''
    enabled: bool = True

    def to_dict(self):
        return {'task': self.task, 'loops': self.loops, 'on_fail': self.on_fail,
                'requires': self.requires, 'enabled': self.enabled}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get('task'), str):
            return None
        try:
            loops = int(data.get('loops', 1))
        except (TypeError, ValueError):
            loops = 1
        on_fail = data.get('on_fail') if data.get('on_fail') in VALID_ON_FAIL else 'continue'
        requires = data.get('requires') if isinstance(data.get('requires'), str) else ''
        return cls(task=data['task'], loops=loops, on_fail=on_fail,
                   requires=requires, enabled=bool(data.get('enabled', True)))

    def sanitized(self, valid_tasks):
        loops = max(MIN_LOOPS, min(MAX_LOOPS, self.loops))
        requires = self.requires if (self.requires in valid_tasks and self.requires != self.task) else ''
        return QueueItem(self.task, loops, self.on_fail, requires, self.enabled)


def sanitize_queue(items, valid_tasks):
    """消毒队列：未知任务丢弃、重复任务合并次数、逐项参数纠正。"""
    out, seen = [], set()
    for item in items or ():
        if item.task not in valid_tasks:
            continue
        if item.task in seen:
            for prev in out:
                if prev.task == item.task:
                    prev.loops = min(MAX_LOOPS, prev.loops + item.loops)
                    break
            continue
        seen.add(item.task)
        out.append(item.sanitized(valid_tasks))
    return out


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def _write_json(path: Path, data):
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, path)


def load_plan():
    """读 {queue: [QueueItem], plans: {方案名: [QueueItem]}}；文件缺失/损坏给默认。"""
    raw = _read_json(QUEUE_FILE) or {}
    raw_queue = raw.get('queue') if isinstance(raw.get('queue'), list) else []
    plans_raw = raw.get('plans') if isinstance(raw.get('plans'), dict) else {}
    queue = [it for it in (QueueItem.from_dict(d) for d in raw_queue) if it]
    plans = {}
    for name, items in plans_raw.items():
        if isinstance(name, str) and isinstance(items, list):
            converted = [it for it in (QueueItem.from_dict(d) for d in items) if it]
            if converted:
                plans[name] = converted
    return {'queue': queue, 'plans': plans}


def save_plan(queue_items, plans):
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    _write_json(QUEUE_FILE, {
        'queue': [it.to_dict() for it in queue_items],
        'plans': {name: [it.to_dict() for it in items] for name, items in (plans or {}).items()},
    })
