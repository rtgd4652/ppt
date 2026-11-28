"""核对完工后的原址记录与活动工单分离；对象和修正状态由夹具提供，不代表实机定位。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
from test_artifact_engineering_site import EVENTS, child
from check_mod import parse, scalar

HISTORY = 'ae_eng_completed_site'
HISTORY_PAGE = EVENTS['artifact_engineering.61']
HISTORY_ENTRY = next(e.value for e in EVENTS['artifact_engineering.10'] if e.key == 'option'
                     and scalar(e.value, 'name') == 'artifact_engineering.inspect_history_site')
STATE = next(e.value for e in parse((engineering.ROOT /
    'mod/common/scripted_loc/artifact_collaboration_loc.txt').read_text(encoding='utf-8'))
    if scalar(e.value, 'name') == 'GetArtifactEngineeringHistoricalSiteState')


class Ledger(engineering.Ledger):
    def term(self, entry, obj=None):
        if entry.key == 'has_modifier':
            return entry.value in obj['modifiers']
        return super().term(entry, obj)

    def site_state(self):
        for entry in STATE:
            if entry.key == 'text' and self.condition(child(entry.value, 'trigger')):
                return scalar(entry.value, 'localization_key')
        return scalar(STATE, 'default')

    def route_site(self):
        self.execute(child(EVENTS['artifact_engineering.59'], 'immediate'))
        return self.events[-1]


class EngineeringSiteHistoryTests(unittest.TestCase):
    def test_all_four_result_endings_retain_site_without_repeating_rewards(self):
        for ending in ('claim_manufacturing', 'claim_energy', 'claim_trade', 'archive'):
            with self.subTest(ending=ending):
                ledger = Ledger()
                ledger.effect('artifact_engineering_start_li_an')
                original = ledger.capital
                self.assertNotIn(HISTORY, ledger.targets)
                ledger.finish()
                self.assertIs(ledger.targets[HISTORY], original)
                self.assertFalse(ledger.condition(child(HISTORY_ENTRY, 'trigger')))
                self.assertEqual(ledger.route_site(), 'artifact_engineering.60')
                ledger.effect('artifact_engineering_' + ending)
                self.assertNotIn('ae_eng_target', ledger.targets)
                self.assertNotIn('ae_eng_target@root', original['flags'])
                self.assertIs(ledger.targets[HISTORY], original)
                self.assertTrue(ledger.condition(child(HISTORY_ENTRY, 'trigger')))
                self.assertTrue(ledger.condition(child(HISTORY_PAGE, 'trigger')))
                before = deepcopy((ledger.flags, ledger.resources, ledger.variables,
                                   ledger.leaders, ledger.options, original))
                for _ in range(2):
                    self.assertEqual(ledger.route_site(), 'artifact_engineering.61')
                    self.assertEqual(ledger.site_state(),
                                     'artifact_engineering.history_site_modifier_present')
                    ledger.effect('artifact_engineering_complete')
                    ledger.effect('artifact_engineering_' + ending)
                self.assertEqual((ledger.flags, ledger.resources, ledger.variables,
                                  ledger.leaders, ledger.options, original), before)

    def test_incomplete_aborted_and_legacy_projects_never_invent_history(self):
        for ending in ('manual_abort', 'lost_site'):
            with self.subTest(ending=ending):
                ledger = Ledger()
                ledger.effect('artifact_engineering_start_li')
                ledger.effect('artifact_engineering_complete')  # 工时不足不写历史。
                self.assertNotIn(HISTORY, ledger.targets)
                if ending == 'manual_abort':
                    ledger.effect('artifact_engineering_abort')
                else:
                    ledger.capital['owned'] = False
                    ledger.month()
                self.assertNotIn(HISTORY, ledger.targets)
                self.assertEqual(ledger.route_site(), 'artifact_engineering.10')
        ledger = Ledger()
        ledger.effect('artifact_engineering_start_li')
        ledger.finish()
        del ledger.targets[HISTORY]  # 外部提供旧已完工档缺历史记录，不模拟存档迁移。
        ledger.capital = deepcopy(ledger.capital)
        ledger.effect('artifact_engineering_refresh')
        ledger.effect('artifact_engineering_complete')
        ledger.effect('artifact_engineering_archive')
        ledger.effect('artifact_engineering_rebind')
        self.assertNotIn(HISTORY, ledger.targets)
        self.assertFalse(ledger.condition(child(HISTORY_ENTRY, 'trigger')))
        self.assertEqual(ledger.site_state(), 'artifact_engineering.history_site_unknown')

    def test_history_survives_capital_change_but_reports_current_site_facts(self):
        ledger = Ledger()
        ledger.effect('artifact_engineering_start_an')
        ledger.finish()
        original = ledger.capital
        ledger.effect('artifact_engineering_archive')
        ledger.capital = deepcopy(original)
        ledger.capital['modifiers'].clear()
        self.assertIs(ledger.targets[HISTORY], original)
        self.assertEqual(scalar(HISTORY_PAGE, 'location'), 'event_target:ae_eng_completed_site@root')
        self.assertFalse(child(HISTORY_PAGE, 'immediate'))
        original['modifiers'].clear()
        self.assertEqual(ledger.site_state(), 'artifact_engineering.history_site_modifier_absent')
        original['owned'] = False
        self.assertEqual(ledger.site_state(), 'artifact_engineering.history_site_not_owned')
        self.assertEqual(ledger.route_site(), 'artifact_engineering.61')
        ledger.targets.pop(HISTORY)  # 原天体被移除时，引擎不再提供有效对象。
        self.assertFalse(ledger.condition(child(HISTORY_ENTRY, 'trigger')))
        self.assertFalse(ledger.condition(child(HISTORY_PAGE, 'trigger')))
        self.assertEqual(ledger.route_site(), 'artifact_engineering.10')
        self.assertEqual(ledger.site_state(), 'artifact_engineering.history_site_unknown')
        self.assertEqual(original['modifiers'], [])
        self.assertEqual(ledger.capital['modifiers'], [])


if __name__ == '__main__':
    unittest.main()
