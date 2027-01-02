"""OKWW-GB rule-patch regression tests for the built-in ok-cube-duel plugin.

Vectors are based on the in-game score panel (BV12WSxzxEE7 p34/p35) and the
special-effect rule text; the patch itself is an independent rewrite on top of
upstream v1.2.5 (see ok-cube-duel/README.md "OKWW-GB 规则补丁").
"""
import sys
import unittest
from pathlib import Path

PLUGIN_DIR = (
    Path(__file__).resolve().parents[2]
    / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "ok_import" / "ok_cube_duel"
)
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from engine.battle_solver import (  # noqa: E402
    BattleSolver,
    reroll_pool_for_decision,
    weather_with_enemy_hp_cap,
)
from engine.dp_solver import DpTableBank, die_face_distribution  # noqa: E402
from engine.models import (  # noqa: E402
    ActionType,
    BattlePhase,
    BattleState,
    CoreBadgeArchetype as B,
    RolledDie,
    TurnTrackers,
    WeatherModifiers,
)
from engine.rules_loader import RulesRepository  # noqa: E402
from engine.scoring import ScoringEngine  # noqa: E402
from engine.weather_parser import parse_weather  # noqa: E402


def _die(pip, index=0, dice_id=None):
    return RolledDie(index=index, pip=pip, center=(0.0, 0.0), dice_id=dice_id)


class CubeDuelRulePatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ScoringEngine()
        cls.rules = RulesRepository()

    # ---- scoring tables -------------------------------------------------
    def test_resonance_pair_scores(self):
        expected = {1: 350, 2: 100, 3: 120, 4: 150, 5: 200, 6: 250}
        for pip, score in expected.items():
            got = self.engine.score_exact_subset(
                (pip, pip), core_badge=B.RESONANCE, core_badge_level=1
            )
            self.assertEqual(got[0], score, f"对子{pip}")
            self.assertEqual(got[1], (f"对子{pip}",))

    def test_dance_straight_scores_by_length_only(self):
        cases = {
            (1, 2, 3): 600, (2, 3, 4): 600, (3, 4, 5): 600, (4, 5, 6): 600,
            (1, 2, 3, 4): 750, (2, 3, 4, 5): 750, (3, 4, 5, 6): 750,
            (1, 2, 3, 4, 5): 900, (2, 3, 4, 5, 6): 900,
            (1, 2, 3, 4, 5, 6): 1250,
        }
        for pips, score in cases.items():
            got = self.engine.score_exact_subset(pips, core_badge=B.DANCE, core_badge_level=1)
            self.assertEqual(got[0], score, f"共舞顺子 {pips}")
        # 命运徽记 6 连顺子仍走通用表 1500
        self.assertEqual(
            self.engine.score_exact_subset((1, 2, 3, 4, 5, 6), core_badge=B.FATE, core_badge_level=1)[0],
            1500,
        )

    def test_resonance_l2_bonus_only_counts_pairs(self):
        # 对子3 120 + 对子4 150 + 单1 100 = 370；L2 只给两个对子各 +10% → +27
        l2 = self.engine.score_exact_subset(
            (1, 3, 3, 4, 4), core_badge=B.RESONANCE, core_badge_level=2
        )
        self.assertEqual(l2[0], 397)
        # 两个对子：297 = 270 + 27；L3 全对子再 +50
        self.assertEqual(
            self.engine.score_exact_subset((3, 3, 4, 4), core_badge=B.RESONANCE, core_badge_level=2)[0],
            297,
        )
        self.assertEqual(
            self.engine.score_exact_subset((3, 3, 4, 4), core_badge=B.RESONANCE, core_badge_level=3)[0],
            347,
        )

    # ---- special dice only count the die in its own group ----------------
    def test_cast_iron_bonus_only_for_die_in_pair_group(self):
        # 铸铁方块·一 是 1 点，处于单 1 组：不给 +75（旧实现整手含对子就 +75）
        dice = [
            _die(1, 0, 80893011), _die(3, 1), _die(3, 2), _die(4, 3), _die(4, 4),
        ]
        got = self.engine._apply_special_dice_bonus(
            dice, (0, 1, 2, 3, 4), ("对子3", "对子4", "单1"), 320, player_hp=3000
        )
        self.assertEqual(got, 320)
        # 铸铁 3 点处于对子3：+75
        dice2 = [_die(3, 0, 80893011), _die(3, 1), _die(4, 2), _die(4, 3)]
        got2 = self.engine._apply_special_dice_bonus(
            dice2, (0, 1, 2, 3), ("对子3", "对子4"), 270, player_hp=3000
        )
        self.assertEqual(got2, 345)

    def test_deep_space_bonus_uses_own_group(self):
        # 深空 4 点在 对子4 组，旁边的 对子1 含 1 不影响它 → +100
        dice = [_die(4, 0, 80893004), _die(4, 1), _die(1, 2), _die(1, 3)]
        got = self.engine._apply_special_dice_bonus(
            dice, (0, 1, 2, 3), ("对子4", "对子1"), 250, player_hp=3000
        )
        self.assertEqual(got, 350)

    def test_guiyan_bonus_only_in_straight_or_single_group(self):
        # 瑰盐 3 点在 对子3 组（整手另一组是单1）：不给 +75
        dice = [_die(3, 0, 80893016), _die(3, 1), _die(1, 2)]
        got = self.engine._apply_special_dice_bonus(
            dice, (0, 1, 2), ("对子3", "单1"), 200, player_hp=3000
        )
        self.assertEqual(got, 200)
        # 处于顺子组：+75
        dice2 = [_die(1, 0), _die(2, 1, 80893016), _die(3, 2)]
        got2 = self.engine._apply_special_dice_bonus(
            dice2, (0, 1, 2), ("顺子1-3",), 600, player_hp=3000
        )
        self.assertEqual(got2, 675)

    # ---- weather ---------------------------------------------------------
    def test_hengping_x_uses_rule_text_percentage(self):
        self.assertAlmostEqual(
            parse_weather("衡平·Ⅹ", "包含1点和5点的所有分数组合基础分数降低20%").penalized_mult, 0.80
        )
        self.assertAlmostEqual(
            parse_weather("衡平·Ⅹ", "包含1点和5点的所有分数组合基础分数降低").penalized_mult, 0.80
        )
        self.assertAlmostEqual(
            parse_weather("衡平·Ⅹ", "包含1点和5点的所有分数组合基础分数降低35%").penalized_mult, 0.65
        )

    def test_law7_uses_configurable_damage_limit(self):
        self.assertEqual(WeatherModifiers().damage_limit, 1600)
        w = WeatherModifiers(damage_cap_active=True, damage_limit=800)
        solver = BattleSolver()
        # 达到自定义上限 → 封顶结算
        action = solver.evaluate_reroll_vs_settle(900, 2, B.FATE, enemy_hp=3000, weather=w)[0]
        self.assertEqual(action, ActionType.SETTLE)
        # 敌方 700 <= 上限 800：可斩杀
        action2 = solver.evaluate_reroll_vs_settle(700, 2, B.FATE, enemy_hp=700, weather=w)[0]
        self.assertEqual(action2, ActionType.SETTLE)

    def test_weather_with_enemy_hp_cap(self):
        base = WeatherModifiers(name="律令·VII", damage_cap_active=True)
        self.assertEqual(weather_with_enemy_hp_cap(base, 4000).damage_limit, 1000)
        self.assertEqual(weather_with_enemy_hp_cap(base, 2000).damage_limit, 500)
        # 无血量 / 非封顶效果 → 原样返回
        self.assertEqual(weather_with_enemy_hp_cap(base, None).damage_limit, 1600)
        plain = WeatherModifiers(name="衡平·Ⅹ")
        self.assertEqual(weather_with_enemy_hp_cap(plain, 4000).damage_limit, 1600)

    # ---- dice reroll distributions --------------------------------------
    def test_deep_yellow_and_orange_red_reroll_probs(self):
        dy = die_face_distribution(_die(2, 0, 80893035), self.rules)
        self.assertEqual(dy, (0.0, 1.0, 0.0, 0.0, 0.0, 0.0))
        or_ = die_face_distribution(_die(3, 0, 80893036), self.rules)
        self.assertEqual(or_, (0.2, 0.2, 0.0, 0.2, 0.2, 0.2))
        plain = die_face_distribution(_die(4, 0, 80893001), self.rules)
        self.assertTrue(all(abs(p - 1.0 / 6.0) < 1e-9 for p in plain))

    def test_deep_yellow_downgraded_after_first_select(self):
        dice = [_die(2, 0, 80893035), _die(4, 1, 80893035)]
        first = reroll_pool_for_decision(dice, TurnTrackers())
        self.assertEqual([d.dice_id for d in first], [80893035, 80893035])
        later = reroll_pool_for_decision(dice, TurnTrackers(is_first_roll_of_turn=False))
        self.assertEqual([d.dice_id for d in later], [80893001, 80893001])

    # ---- solver decisions ------------------------------------------------
    def test_decide_damage_cap_hard_rule(self):
        w = WeatherModifiers(damage_cap_active=True, damage_limit=1000)
        state = BattleState(
            phase=BattlePhase.PLAYER_SELECT,
            turn_score=1000,
            enemy_hp=4000,
            player_hp=3000,
            weather=w,
            active_dice=[_die(1, 0), _die(1, 1), _die(2, 2), _die(3, 3), _die(4, 4), _die(5, 5)],
        )
        decision = BattleSolver().decide(state)
        self.assertEqual(decision.action, ActionType.SETTLE)
        self.assertIn("上限", decision.reason)

    def test_decide_lethal_settle_beats_higher_reroll_ev(self):
        # 单1+单5 正好 300 斩杀；单1 重投估值 385 更高，旧排序会选重投。
        state = BattleState(
            phase=BattlePhase.PLAYER_SELECT,
            turn_score=150,
            enemy_hp=300,
            player_hp=3000,
            active_dice=[_die(1, 0), _die(2, 1), _die(2, 2), _die(4, 3), _die(5, 4)],
        )
        decision = BattleSolver().decide(state)
        self.assertEqual(decision.action, ActionType.SETTLE)
        self.assertEqual(tuple(decision.select_indices), (0, 4))
        self.assertIn("斩杀结算", decision.reason)
        self.assertIn("优先斩杀", decision.alternatives_summary)

    # ---- rebuilt DP tables ----------------------------------------------
    def test_dp_tables_rebuilt_for_new_scoring(self):
        bank = DpTableBank.get_default()
        self.assertTrue(bank.loaded)
        # 重建后（仅聚响/共舞两套表变化）的取值；旧表为 188.47 / 276.41（score 0, 1 die）
        self.assertAlmostEqual(bank.roll_ev(0, 1, B.DANCE), 343.3758544921875, places=3)
        self.assertAlmostEqual(bank.roll_ev(0, 1, B.RESONANCE), 301.452880859375, places=3)


if __name__ == "__main__":
    unittest.main()
