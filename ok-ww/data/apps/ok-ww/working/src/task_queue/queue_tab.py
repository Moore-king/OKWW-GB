"""任务队列页: 拖拽排序 + 每项编排参数 + 方案保存/加载 + 运行状态面板。

经 config['custom_tabs'] 注册, 零框架文件改动。布局风格对齐 okwwgb 现有
设置页 (ok.ui.qt.kit 组件), 文案直接写中文(不走 i18n, 键即显示)。
"""
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ok import og
from ok.core.icons import Icon
from ok.ui.qt.widget.CustomTab import CustomTab

from .plan import (MAX_LOOPS, ON_FAIL_LABELS, QueueItem, load_plan, sanitize_queue,
                   save_plan)
from .runner import FAILED, PENDING, RUNNING, SKIPPED, SUCCESS, STOPPED, QueueRunner

STATUS_LABELS = {
    PENDING: '等待中', RUNNING: '运行中', SUCCESS: '已完成',
    FAILED: '失败', SKIPPED: '已跳过', STOPPED: '未运行',
}


def _task_display_name(executor, task_id):
    task = executor.get_task_by_class_name(task_id) if executor else None
    if task is None:
        return task_id
    return getattr(task, 'name', None) or task_id


class TaskQueueTab(CustomTab):
    @property
    def name(self):
        return '任务队列'

    @property
    def icon(self):
        from ok.ui.qt.kit.icons import icon as kit_icon
        return kit_icon('tasks')

    def __init__(self):
        super().__init__()
        self.runner = QueueRunner()
        self.plans = {}
        self._building = False

        root = self.vBoxLayout
        root.setSpacing(10)

        # 方案栏
        plan_bar = QHBoxLayout()
        plan_bar.addWidget(QLabel('方案'))
        self.plan_combo = QComboBox()
        self.plan_combo.setMinimumWidth(160)
        plan_bar.addWidget(self.plan_combo)
        for text, handler in (('保存方案', self.save_plan_as), ('加载方案', self.apply_selected_plan),
                              ('删除方案', self.delete_selected_plan), ('导出', self.export_plan),
                              ('导入', self.import_plan)):
            button = QPushButton(text)
            button.clicked.connect(handler)
            plan_bar.addWidget(button)
        plan_bar.addStretch(1)
        root.addLayout(plan_bar)

        # 中段: 队列列表 + 参数编辑
        body = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel('执行顺序（拖拽排序，双击行可勾选启用）'))
        self.queue_list = QListWidget()
        self.queue_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.queue_list.setDragDropMode(QAbstractItemView.InternalMove)
        self.queue_list.model().rowsMoved.connect(self.sync_from_list)
        left.addWidget(self.queue_list, 1)
        body.addLayout(left, 3)

        editor = QGroupBox('选中项设置')
        form = QFormLayout(editor)
        self.detail_task = QLabel('-')
        self.detail_loops = QSpinBox()
        self.detail_loops.setRange(1, MAX_LOOPS)
        self.detail_fail = QComboBox()
        for key, label in ON_FAIL_LABELS.items():
            self.detail_fail.addItem(label, key)
        self.detail_requires = QComboBox()
        self.detail_enabled = QCheckBox('加入执行')
        for row in (('任务', self.detail_task), ('循环次数', self.detail_loops),
                    ('失败后', self.detail_fail), ('前置条件', self.detail_requires),
                    ('', self.detail_enabled)):
            form.addRow(*row)
        editor.setLayout(form)
        body.addWidget(editor, 2)
        root.addLayout(body, 1)

        # 控制栏
        control = QHBoxLayout()
        self.start_button = QPushButton('开始队列')
        self.start_button.clicked.connect(self.start_queue)
        self.pause_button = QPushButton('暂停')
        self.pause_button.clicked.connect(self.toggle_pause)
        self.skip_button = QPushButton('跳过当前')
        self.skip_button.clicked.connect(self.runner.skip_current)
        self.stop_button = QPushButton('停止')
        self.stop_button.clicked.connect(self.runner.stop)
        for button in (self.start_button, self.pause_button, self.skip_button, self.stop_button):
            control.addWidget(button)
        control.addStretch(1)
        self.counter_label = QLabel('')
        control.addWidget(self.counter_label)
        root.addLayout(control)

        self.detail_loops.valueChanged.connect(self.apply_detail)
        self.detail_fail.currentIndexChanged.connect(self.apply_detail)
        self.detail_requires.currentIndexChanged.connect(self.apply_detail)
        self.detail_enabled.toggled.connect(self.apply_detail)
        self.queue_list.itemSelectionChanged.connect(self.load_detail)

        self.runner.on_update = self.refresh_statuses
        self.status_timer = QTimer(self)
        self.status_timer.setInterval(700)
        self.status_timer.timeout.connect(self.refresh_statuses)
        self.status_timer.start()

        self.reload_plan()

    # ---- 数据绑定 ----------------------------------------------------------
    @property
    def valid_tasks(self):
        executor = self.executor
        if executor is None:
            return []  # MainWindow 构造页时才注入 executor, 注入前列表为空
        return [task.__class__.__name__ for task in executor.onetime_tasks]

    def showEvent(self, event):
        # executor 在构造后才注入; 首次显示时任务清单已就绪, 再加载方案
        if not getattr(self, '_loaded_once', False):
            self._loaded_once = True
            try:
                self.reload_plan()
            except Exception:
                self.logger.exception('task queue reload failed on first show')
        super().showEvent(event)

    def reload_plan(self):
        data = load_plan()
        valid = self.valid_tasks
        self.items = sanitize_queue(data['queue'], valid)
        if not self.items:
            # 没有保存过方案时默认预填充全部 onetime 任务(顺序=任务页默认顺序),
            # 页面不出现空队列; 用户改过并保存后以保存的方案为准
            self.items = [QueueItem(task, 1) for task in valid]
        self.plans = {name: sanitize_queue(items, valid) for name, items in data['plans'].items()}
        self.plan_combo.clear()
        self.plan_combo.addItem('(当前队列)')
        for name in self.plans:
            self.plan_combo.addItem(name)
        self.rebuild_list()
        self.refresh_statuses()

    def rebuild_list(self):
        self._building = True
        self.queue_list.clear()
        for item in self.items:
            widget_item = QListWidgetItem(_task_display_name(self.executor, item.task))
            widget_item.setFlags(widget_item.flags() | Qt.ItemIsUserCheckable)
            widget_item.setCheckState(Qt.Checked if item.enabled else Qt.Unchecked)
            widget_item.setData(Qt.UserRole, item.task)
            self.queue_list.addItem(widget_item)
        self._building = False
        self.load_detail()

    def sync_from_list(self, *args):
        """拖拽排序后按 UI 行序重排 items（每行以 UserRole 里的任务类名回查）。"""
        if self._building:
            return
        by_task = {it.task: it for it in self.items}
        new_items = []
        for row in range(self.queue_list.count()):
            widget_item = self.queue_list.item(row)
            item = by_task.get(widget_item.data(Qt.UserRole))
            if item is not None:
                item.enabled = widget_item.checkState() == Qt.Checked
                new_items.append(item)
        self.items = new_items
        self.persist()
        self.refresh_statuses()

    def selected_item(self):
        row = self.queue_list.currentRow()
        if 0 <= row < len(self.items):
            return row, self.items[row]
        return None, None

    def load_detail(self):
        row, item = self.selected_item()
        self._building = True
        try:
            if item is None:
                self.detail_task.setText('-')
                return
            self.detail_task.setText(_task_display_name(self.executor, item.task))
            self.detail_loops.setValue(item.loops)
            index = self.detail_fail.findData(item.on_fail)
            self.detail_fail.setCurrentIndex(max(0, index))
            self.detail_requires.clear()
            self.detail_requires.addItem('无')
            for other in self.items:
                if other.task != item.task:
                    self.detail_requires.addItem(_task_display_name(self.executor, other.task), other.task)
            pos = self.detail_requires.findData(item.requires)
            self.detail_requires.setCurrentIndex(pos if pos >= 0 else 0)
            self.detail_enabled.setChecked(item.enabled)
        finally:
            self._building = False

    def apply_detail(self):
        if self._building:
            return
        row, item = self.selected_item()
        if item is None:
            return
        item.loops = self.detail_loops.value()
        item.on_fail = self.detail_fail.currentData() or 'continue'
        item.requires = self.detail_requires.currentData() or ''
        item.enabled = self.detail_enabled.isChecked()
        self.persist()
        self.refresh_row(row)

    def refresh_row(self, row):
        if 0 <= row < self.queue_list.count():
            item = self.items[row]
            widget_item = self.queue_list.item(row)
            widget_item.setCheckState(Qt.Checked if item.enabled else Qt.Unchecked)

    # ---- 方案操作 ----------------------------------------------------------
    def persist(self):
        save_plan(self.items, self.plans)

    def save_plan_as(self):
        text, ok = QInputDialog.getText(self, '保存方案', '方案名')
        if not ok or not (text := text.strip()):
            return
        self.plans[text] = [QueueItem(**it.to_dict()) for it in self.items]
        self.persist()
        self.plan_combo.blockSignals(True)
        self.plan_combo.clear()
        self.plan_combo.addItem('(当前队列)')
        for name in self.plans:
            self.plan_combo.addItem(name)
        self.plan_combo.setCurrentText(text)
        self.plan_combo.blockSignals(False)

    def apply_selected_plan(self):
        name = self.plan_combo.currentText()
        if name in self.plans:
            self.items = [QueueItem(**it.to_dict()) for it in self.plans[name]]
            self.items = sanitize_queue(self.items, self.valid_tasks)
            self.persist()
            self.rebuild_list()

    def delete_selected_plan(self):
        name = self.plan_combo.currentText()
        if name in self.plans:
            self.plans.pop(name)
            self.persist()
            self.reload_plan()

    def export_plan(self):
        path, _ = QFileDialog.getSaveFileName(self, '导出方案', 'task_queue.json', 'JSON (*.json)')
        if path:
            try:
                import json
                target = path if path.endswith('.json') else path + '.json'
                Path(target).write_text(
                    json.dumps({'queue': [it.to_dict() for it in self.items]},
                               ensure_ascii=False, indent=2), encoding='utf-8')
            except OSError as error:
                QMessageBox.warning(self, '导出失败', str(error))

    def import_plan(self):
        path, _ = QFileDialog.getOpenFileName(self, '导入方案', '', 'JSON (*.json)')
        if not path:
            return
        try:
            import json
            raw = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, '导入失败', str(error))
            return
        items = [QueueItem.from_dict(d) for d in (raw.get('queue') or []) if d]
        if not items:
            QMessageBox.information(self, '导入', '文件里没有可识别的队列项')
            return
        self.items = sanitize_queue(items, self.valid_tasks)
        self.persist()
        self.rebuild_list()

    # ---- 运行控制 ----------------------------------------------------------
    def start_queue(self):
        if self.runner.running:
            return
        if not self.items:
            QMessageBox.information(self, '任务队列', '队列为空，先把任务加入队列')
            return
        self.items = sanitize_queue(self.items, self.valid_tasks)
        self.persist()
        self.runner.start([it for it in self.items if it.enabled], self.executor)
        self.refresh_statuses()

    def toggle_pause(self):
        if self.runner.is_paused():
            self.runner.resume()
            self.pause_button.setText('暂停')
        else:
            self.runner.pause()
            self.pause_button.setText('继续')

    # ---- 状态刷新 ----------------------------------------------------------
    def refresh_statuses(self):
        runner = self.runner
        counters = {key: 0 for key in (RUNNING, PENDING, SUCCESS, FAILED, SKIPPED, STOPPED)}
        if runner.running or runner.statuses:
            for status in runner.statuses:
                counters[status] = counters.get(status, 0) + 1
        else:
            counters[PENDING] = sum(1 for it in self.items if it.enabled)
        self.counter_label.setText(
            f"运行中 {counters[RUNNING]} / 等待中 {counters[PENDING]} / "
            f"已完成 {counters[SUCCESS]} / 失败 {counters[FAILED]}"
        )
        for row in range(self.queue_list.count()):
            if row < len(runner.statuses):
                status = runner.statuses[row]
                if row == runner.current_index and status == RUNNING:
                    suffix = '(运行中)'
                elif status != PENDING:
                    suffix = f"({STATUS_LABELS.get(status, status)})"
                else:
                    suffix = None
            else:
                suffix = None
            item = self.items[row] if row < len(self.items) else None
            text = _task_display_name(self.executor, item.task) if item else ''
            widget_item = self.queue_list.item(row)
            base = text
            if suffix:
                base = f'{text}  {suffix}'
            widget_item.setText(base)
        self.start_button.setEnabled(not runner.running)
