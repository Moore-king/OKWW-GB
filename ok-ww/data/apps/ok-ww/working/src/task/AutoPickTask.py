import time

from ok import Logger
from ok import TriggerTask
from src.task.AutoCombatTask import AutoCombatTask
from src.task.BaseWWTask import BaseWWTask, f_white_color
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)


class AutoPickTask(TriggerTask, BaseWWTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "🌸 Auto Pick"
        self.icon = task_icon('pickup')
        self.description = "Auto Pick Flowers in Game World"
        self.default_config.update({
            '_enabled': True,
            'Pick Up White List': ['吸收', 'Absorb'],
            'Pick Up Black List': ['开始合成', '领取奖励', 'Claim', '合成台', '开始烹饪']
        })

    def send_fs(self):
        self.scene.reset_abyss_start()
        # if self.debug:
        #     self.screenshot('pick_up', show_box=True)
        self.send_key('f')
        self.sleep(0.2)
        self.send_key('f')
        self.sleep(0.2)
        self.send_key('f')
        self.sleep(0.2)

    def combat_task(self):
        """找自动战斗任务实例。v4.0.1.13 起自动战斗由 ok_coco_battle 的 coco 任务接管（战斗提供者把宿主
        原生 AutoCombatTask 原地换成 coco_src.combat_tasks.AutoCombatTask，类对象不同）：按类找不到时
        退回按类名找执行器里的任务，插件启用/停用两种状态都可用。"""
        combat = self.get_task_by_class(AutoCombatTask)
        if combat is None:
            finder = getattr(self.executor, 'get_task_by_class_name', None)
            if finder is not None:
                combat = finder('AutoCombatTask')
        return combat

    @staticmethod
    def _check_abyss_start(combat, has_f):
        # 没找到自动战斗任务时不能抛 AttributeError：触发器任务异常会被执行器 disable（自动拾取被自动关掉）
        if combat is None:
            return False
        return combat.check_abyss_start(has_f)

    def run(self):
        if not self.scene.in_team(self.in_team_and_world):
            self.scene.reset_abyss_start()
            return
        combat = self.combat_task()
        start = time.time()
        while time.time() - start < 1:
            f = self.find_one('pick_up_f_hcenter_vcenter', box=self.f_search_box,
                              threshold=0.8)
            if not f:
                return self._check_abyss_start(combat, False)
            percent = self.calculate_color_percentage(f_white_color, f)
            if percent < 0.5:
                self._check_abyss_start(combat, True)
                self.log_debug(f'f white color percent: {percent} wait')
                self.next_frame()
                continue
            # Match only the selected interaction's icon, independent of its text.
            icon_search = f.copy(x_offset=f.width * 2, width_offset=f.width * 4,
                                 height_offset=f.height * 2, y_offset=-f.height)
            if self.find_one('pick_up_xinyao_icon', box=icon_search, threshold=0.8):
                self._check_abyss_start(combat, True)
                return False
            dialog_search = f.copy(x_offset=f.width * 3, width_offset=f.width * 2, height_offset=f.height * 2,
                                   y_offset=-f.height,
                                   name='search_dialog')

            text_area = dialog_search.copy(x_offset=dialog_search.width, width_offset=f.width * 6,
                                           height_offset=0,
                                           y_offset=0)
            dialog_3_dots = self.find_feature('dialog_3_dots', box=dialog_search,
                                              threshold=0.6)

            if dialog_3_dots:
                if self.config.get('Pick Up White List'):
                    f = self.find_f_with_text(self.config.get('Pick Up White List'))
                    if f:
                        logger.info(f'found Pick Up White List {f}')
                        self.send_fs()
                        return True
            else:
                if self.config.get('Pick Up Black List'):
                    f = self.find_f_with_text(self.config.get('Pick Up Black List'))
                    if f:
                        logger.info(f'found Pick Up Black List: {f}')
                        self._check_abyss_start(combat, True)
                        return False
                self.send_fs()
                return True
            self._check_abyss_start(combat, True)
            self.next_frame()
