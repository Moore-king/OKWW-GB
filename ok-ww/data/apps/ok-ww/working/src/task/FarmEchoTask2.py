import re
import time

from ok import Logger, TaskDisabledException
from src.task.BaseCombatTask import CharDeadException, CharRevivedException
from src.task.FarmEchoTask import FarmEchoTask

logger = Logger.get_logger(__name__)


class FarmEchoTask2(FarmEchoTask):
    """4C 声骸和高级技能材料（移植自 ok-ww-enhanced FarmEchoTask2）。

    在本项目较新的 FarmEchoTask（含奶妈切人/梦魇传送/死亡恢复计时修复等上游改进）
    之上叠加"高级技能材料模式"：
    - 前提: "Teleport to Boss" 必须选 "Weekly Challenge"(周挑战), 否则直接跳过;
    - 次数不再看 "Repeat Farm Count", 而由 OCR 周挑战剩余领取次数与当前体力共同决定;
    - 每轮战斗后领宝箱并点"继续挑战", 全部次数完成后退出副本回大世界。
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '⭐ 4C Echo and Advanced Skill Material'
        self.default_config.update({'Advanced Skill Material Mode': False})
        self.config_description.update({
            'Advanced Skill Material Mode': 'If enabled, execute ONLY when all of the following conditions are met: (1) option "Teleport to Boss" is set to "Weekly Challenge"; (2) Advanced Skill Material claim count has not reached the weekly limit; (3) stamina is sufficient to farm once. At this time, option "Repeat Farm Count" will be ignored and total count will be determined by weekly limit and stamina remaining.',
        })
        self.total_weekly_number = 9

    def domain_to_world(self):
        """从副本退回大世界（esc -> 确认退出按钮 -> 等回队伍界面）。"""
        if self.in_realm():
            self.send_key('esc', after_sleep=1)
            self.wait_click_feature('gray_confirm_exit_button', relative_x=-1, raise_if_not_found=False,
                                    time_out=3, click_after_delay=0.5, threshold=0.7, after_sleep=1)
            self.wait_in_team_and_world(time_out=120)

    def get_advanced_skill_material_weekly_count(self):
        """OCR 周挑战剩余领取次数, 结合当前体力返回 (剩余次数, 本次可刷次数)。"""
        self.openF2Book('gray_book_boss')
        self.open_boss_book('zhange')
        count_re = re.compile(r'(\d)\s*/\s*(\d)')
        count_boxes = self.ocr(0.36, 0.12, 0.96, 0.18, match=count_re)
        remaining = 0
        for count_box in count_boxes:
            if match := count_re.search(count_box.name):
                remaining = int(match.group(1))
                break
        current, _, _ = self.get_stamina()
        can_farm = min(remaining, current // self.stamina_once)
        self.ensure_main()
        return remaining, can_farm

    def do_run(self, max_recovery_retries=3):
        advanced_skill_material_mode = self.config.get('Advanced Skill Material Mode', False)
        total_count = self.config.get("Repeat Farm Count", 0)
        if advanced_skill_material_mode:
            self.domain_to_world()
            if self.config.get('Teleport to Boss', 'No') != 'Weekly Challenge':
                self.log_info('advanced skill material mode: STOPPED since option "Teleport to Boss" is not "Weekly Challenge"')
                return
            r, c = self.get_advanced_skill_material_weekly_count()
            if c > 0:
                total_count = c
                self.log_info(f'advanced skill material mode: will execute {total_count} time(s) and use {total_count * self.stamina_once} stamina')
                self.info_set('Advanced Skill Material Mode', f'{c}')
            else:
                if r > 0:
                    self.log_info(f'advanced skill material mode: STOPPED since not enough stamina even {r} time(s) available, please retry with at least {self.stamina_once} stamina')
                else:
                    self.log_info(f'advanced skill material mode: STOPPED since {r} time(s) available, please retry next week')
                return
        try:
            count = 0
            recovery_retries = 0
            self.realm_entry_at_heal_point = False
            self._in_realm = self.in_realm()
            self.manage_boss_parameters()
            self.log_info(self.tr('in_realm: {_in_realm}').format(_in_realm=self._in_realm))
            self._farm_start_time = time.time()
            self._has_treasure = False
            self.is_revived = False
            self.init_parameters()
            if self.teleport_to_boss_enabled():
                self.teleport_to_configured_boss_and_prepare()
            while count < total_count:
                round_start_count = count
                try:
                    self.in_realm_check(60)
                    self.log_debug(f'start farming {count} {self._in_realm}')
                    if not self.is_revived:
                        self.manage_boss_interactions()
                    else:
                        self.is_revived = False
                    if self._just_entered_boss_realm:
                        self._just_entered_boss_realm = False
                    elif not self.in_combat():
                        if self._in_realm and not self.in_world():
                            self.send_key('esc', after_sleep=0.5)
                            self.wait_click_feature('claim_cancel_button_hcenter_vcenter', relative_x=2,
                                                    raise_if_not_found=True,
                                                    post_action=lambda: self.send_key('esc', after_sleep=1),
                                                    settle_time=1)
                            self.wait_in_team_and_world(time_out=120)
                            self.sleep(0.1)
                        else:
                            if self._has_treasure:
                                self.wait_until(
                                    lambda: self.find_treasure_icon() or self.in_combat(
                                        target=True) or self.find_f_with_text(),
                                    time_out=5, raise_if_not_found=False)
                            if not self.in_combat():
                                self.log_info(self.tr('not in combat try click restart'))
                                if self.walk_to_treasure_and_restart():
                                    self.handle_boss_restart_after_treasure()
                                else:
                                    self.scroll_and_click_buttons()

                    count += 1
                    self.log_info(self.tr('start wait in combat'))
                    if not self._in_realm and not self._has_treasure and not self.in_combat():
                        self.go_to_boss_minimap()
                        self.execute_treasure_hunt()

                    self.sleep(self.combat_wait_time)
                    self.log_info(self.tr('combat_wait_time: {combat_wait_time}').format(combat_wait_time=self.combat_wait_time))
                    self.check_boss_name()

                    self.combat_once(wait_combat_time=5, raise_if_not_found=False)

                    if self.pick_echo():
                        logger.info(f'farm echo on the face')
                        dropped = True
                    else:
                        self.middle_click(after_sleep=0.2)
                        if self.config.get('Echo Pickup Method', "Yolo") == "Yolo":
                            dropped = \
                                self.yolo_find_echo(turn=self._in_realm, use_color=False, time_out=self.yolo_time_out,
                                                    threshold=self.yolo_threshold)[0]
                            logger.info(f'farm echo yolo find {dropped}')
                        elif self.config.get('Echo Pickup Method', "Yolo") == "Run in Circle":
                            dropped = self.run_in_circle_to_find_echo(circle_count=2)
                            logger.info(f'farm echo walk_circle_find_echo {dropped}')
                        else:
                            dropped = self.walk_find_echo()
                            logger.info(f'farm echo walk_find_echo {dropped}')
                    self.incr_drop(dropped)
                    if not self.bypass_end_wait:
                        if dropped and not self._has_treasure:
                            self.wait_until(self.in_combat, raise_if_not_found=False, time_out=5)
                        else:
                            self.wait_until(self.in_combat, raise_if_not_found=False, time_out=1)
                    if advanced_skill_material_mode:
                        # 走到宝箱处领取, 点确认退出结算, 再继续下一轮挑战
                        self.walk_to_treasure()
                        self.pick_f(handle_claim=False)
                        self.sleep(1)
                        if not self.wait_click_feature('gray_confirm_exit_button', relative_x=-1, raise_if_not_found=False, time_out=3, click_after_delay=0.5, threshold=0.7):
                            # 上一步 pick_f 可能捡到的是声骸而不是宝箱, 再走一次
                            self.walk_to_treasure()
                            self.pick_f(handle_claim=False)
                            if not self.wait_click_feature('gray_confirm_exit_button', relative_x=-1, raise_if_not_found=False, time_out=3, click_after_delay=0.5, threshold=0.7):
                                raise Exception("cannot find button to continue")
                        self.sleep(4)
                        if self._in_realm:  # 副本
                            if count < total_count:
                                self.click(x=0.63, y=0.85, after_sleep=1)  # 右侧按钮"继续挑战"
                            else:
                                self.click(x=0.37, y=0.85, after_sleep=1)  # 左侧按钮"退出"
                        else:  # 大世界
                            self.click(x=0.5, y=0.85, after_sleep=1)  # 中间按钮"确认"
                except CharRevivedException:
                    if not self.is_revived and not self.teleport_to_boss_enabled():
                        raise
                    recovery_retries += 1
                    if recovery_retries >= max_recovery_retries:
                        self.log_info(self.tr('farm 4c: exceeded recovery retries ({max_recovery_retries}), stop farming').format(max_recovery_retries=max_recovery_retries),
                                      notify=True)
                        return
                    count = round_start_count  # 死亡那一轮不计入刷取次数
                    if self.is_revived:
                        continue
                    self.log_info(self.tr('farm 4c: death recovered, teleport to boss again'))
                    self.realm_entry_at_heal_point = True  # 恢复后站在信标上; 走大世界进本时会被重置
                    self.teleport_to_configured_boss_and_prepare()
                    continue
                except (TaskDisabledException, CharDeadException):
                    raise
                except Exception as e:
                    if self.should_reteleport_after_farm_exception():
                        self.log_error(self.tr('Farm failed after walking into boss combat, teleporting again'), e)
                        self.is_revived = False
                        self.teleport_to_configured_boss_and_prepare()
                        continue
                    raise
        finally:
            if advanced_skill_material_mode:
                self.domain_to_world()
