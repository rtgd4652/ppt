"""在途自由协作读取正式工坊脚本；不模拟原生日历、窗口或存档读写。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering


class CollaborationStateTests(unittest.TestCase):
    def test_join_and_withdraw_keep_paid_work_and_monthly_lock(self):
        for lead, helper in (('li', 'an'), ('an', 'li')):
            with self.subTest(lead=lead):
                x = engineering.Ledger()
                x.effect('artifact_engineering_start_' + lead)
                x.month()
                paid, target = deepcopy(x.resources), x.targets['ae_eng_target']
                self.assertEqual(x.variables['ae_eng_progress'], 20)
                x.effect('artifact_engineering_join_' + helper)
                x.effect('artifact_engineering_join_' + helper)
                self.assertAlmostEqual(x.variables['ae_eng_monthly_work'], 22)
                self.assertFalse(x.condition(engineering.TRIGGERS['ar_' + helper + '_idle']))
                x.effect('artifact_engineering_monthly')
                self.assertEqual(x.variables['ae_eng_progress'], 20)
                x.month()
                self.assertEqual(x.variables['ae_eng_progress'], 42)
                x.effect('artifact_engineering_withdraw_' + helper)
                for _ in range(3):
                    x.effect('artifact_engineering_join_' + helper)
                    x.effect('artifact_engineering_withdraw_' + helper)
                    x.effect('artifact_engineering_monthly')
                self.assertEqual(x.variables['ae_eng_progress'], 42)
                self.assertEqual(x.variables['ae_eng_monthly_work'], 20)
                self.assertEqual(x.resources, paid)
                self.assertIs(x.targets['ae_eng_target'], target)
                self.assertIn('ae_eng_lead_' + lead, x.flags)
                self.assertNotIn('ae_eng_lead_' + helper, x.flags)
                self.assertTrue(x.condition(engineering.TRIGGERS['ar_' + helper + '_idle']))

    def test_join_rechecks_person_and_site_without_stealing_core_tasks(self):
        for fault in ('busy', 'cooldown', 'no_record', 'wrong_class', 'missing', 'occupied', 'bombarded'):
            with self.subTest(fault=fault):
                x = engineering.Ledger()
                x.effect('artifact_engineering_start_li')
                if fault == 'busy': x.flags.add('ar_an_active')
                elif fault == 'cooldown': x.flags.add('ar_an_cooldown')
                elif fault == 'no_record': x.variables['ar_an_completed_count'] = 0
                elif fault == 'wrong_class': x.leaders['an']['class'] = 'commander'
                elif fault == 'missing': del x.leaders['an']
                elif fault == 'occupied': x.capital['controlled'] = False
                elif fault == 'bombarded': x.capital['bombarded'] = True
                before = deepcopy((x.flags, x.resources, x.variables))
                x.effect('artifact_engineering_join_an')
                self.assertEqual((x.flags, x.resources, x.variables), before)

    def test_withdraw_missing_helper_releases_reservation_and_resumes_lead(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li_an')
        x.month()
        paid, progress = deepcopy(x.resources), x.variables['ae_eng_progress']
        del x.leaders['an']
        x.effect('artifact_engineering_refresh')
        self.assertEqual(x.variables['ae_eng_monthly_work'], 0)
        x.effect('artifact_engineering_withdraw_an')
        self.assertEqual(x.variables['ae_eng_monthly_work'], 20)
        self.assertEqual(x.variables['ae_eng_progress'], progress)
        self.assertEqual(x.resources, paid)
        self.assertNotIn('ae_eng_an_committed', x.flags)
        self.assertIn('ae_eng_li_committed', x.flags)

    def test_lead_loss_completion_and_old_window_cannot_redirect_or_reward(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li_an')
        before = deepcopy((x.flags, x.resources, x.variables))
        x.effect('artifact_engineering_withdraw_li')  # 主导者不能作为协作者被撤回。
        self.assertEqual((x.flags, x.resources, x.variables), before)
        x.effect('artifact_engineering_withdraw_an')
        x.finish()
        self.assertEqual(x.leaders['li']['xp'], 200)
        self.assertEqual(x.leaders['an']['xp'], 0)
        before = deepcopy((x.flags, x.resources, x.variables, x.leaders))
        x.effect('artifact_engineering_join_an')
        x.effect('artifact_engineering_withdraw_an')
        self.assertEqual((x.flags, x.resources, x.variables, x.leaders), before)
        y = engineering.Ledger()
        y.effect('artifact_engineering_start_li_an')
        y.capital['owned'] = False
        y.effect('artifact_engineering_withdraw_an')
        self.assertIn('ae_eng_an_committed', y.flags)  # 失去现场交由既有中止清理。
        y.month()
        self.assertNotIn('ae_eng_active', y.flags)
        self.assertNotIn('ae_eng_an_committed', y.flags)
        self.assertNotIn('ae_eng_li_committed', y.flags)

    def test_committed_helper_can_replace_unavailable_lead_without_repaying_or_advancing(self):
        for incoming, outgoing in (('an', 'li'), ('li', 'an')):
            with self.subTest(incoming=incoming):
                x = engineering.Ledger()
                x.leaders[incoming]['level'] = 11
                x.leaders[outgoing]['level'] = 21
                x.effect('artifact_engineering_start_' + outgoing + '_' + incoming)
                x.month()
                paid, progress = deepcopy(x.resources), x.variables['ae_eng_progress']
                target = x.targets['ae_eng_target']
                self.assertEqual(progress, 36)
                x.leaders[outgoing]['class'] = 'commander'
                x.effect('artifact_engineering_refresh')
                self.assertEqual(x.variables['ae_eng_monthly_work'], 0)
                x.effect('artifact_engineering_takeover_' + incoming)
                self.assertIn('ae_eng_lead_' + incoming, x.flags)
                self.assertIn('ae_eng_' + incoming + '_committed', x.flags)
                self.assertNotIn('ae_eng_lead_' + outgoing, x.flags)
                self.assertNotIn('ae_eng_' + outgoing + '_committed', x.flags)
                self.assertEqual(x.variables['ae_eng_monthly_work'], 25)
                self.assertEqual(x.resources, paid)
                self.assertIs(x.targets['ae_eng_target'], target)
                x.effect('artifact_engineering_takeover_' + incoming)  # 旧按钮重复提交。
                x.effect('artifact_engineering_monthly')
                self.assertEqual(x.variables['ae_eng_progress'], progress)
                x.month()
                self.assertEqual(x.variables['ae_eng_progress'], progress + 25)
                x.finish()
                self.assertEqual(x.leaders[incoming]['xp'], 200)
                self.assertEqual(x.leaders[outgoing]['xp'], 0)

    def test_takeover_rejects_healthy_lead_unqualified_helper_and_closed_project(self):
        for fault in ('healthy_lead', 'absent', 'busy', 'no_record', 'wrong_class', 'lost_target', 'completed'):
            with self.subTest(fault=fault):
                x = engineering.Ledger()
                x.effect('artifact_engineering_start_li_an')
                if fault == 'completed': x.finish()
                if fault != 'healthy_lead': x.leaders['li']['class'] = 'commander'
                if fault == 'absent': del x.leaders['an']
                elif fault == 'busy': x.flags.add('ar_an_active')
                elif fault == 'no_record': x.variables['ar_an_completed_count'] = 0
                elif fault == 'wrong_class': x.leaders['an']['class'] = 'commander'
                elif fault == 'lost_target': x.capital['owned'] = False
                before = deepcopy((x.flags, x.resources, x.variables, x.leaders))
                x.effect('artifact_engineering_takeover_an')
                self.assertEqual((x.flags, x.resources, x.variables, x.leaders), before)
        # 人员交接不解除现场占领，不凭一次按钮推进工程。
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li_an')
        x.capital['controlled'] = False
        del x.leaders['li']
        x.effect('artifact_engineering_takeover_an')
        self.assertIn('ae_eng_lead_an', x.flags)
        self.assertEqual(x.variables['ae_eng_monthly_work'], 0)
        self.assertEqual(x.variables['ae_eng_progress'], 0)
        self.assertFalse(x.capital['controlled'])

    def test_qualified_newcomer_explicitly_recovers_failed_solo_project(self):
        for outgoing, incoming in (('li', 'an'), ('an', 'li')):
            with self.subTest(outgoing=outgoing):
                x = engineering.Ledger()
                x.leaders[incoming]['level'] = 11
                x.effect('artifact_engineering_start_' + outgoing)
                x.month()
                progress = x.variables['ae_eng_progress']
                paid = dict(x.resources)
                costs = {k: v for k, v in x.variables.items() if k.startswith('ae_eng_cost_')}
                target = x.targets['ae_eng_target']
                x.flags.add('cc_analysis_collecting')  # 未参与工坊的第三人工作不得被交接清掉。
                x.leaders[outgoing]['class'] = 'commander'
                x.effect('artifact_engineering_refresh')
                self.assertNotIn('ae_eng_' + incoming + '_committed', x.flags)
                self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_join_' + incoming + '_available']))
                self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_takeover_' + incoming + '_available']))
                x.effect('artifact_engineering_takeover_' + incoming)
                self.assertIn('ae_eng_lead_' + incoming, x.flags)
                self.assertIn('ae_eng_' + incoming + '_committed', x.flags)
                self.assertNotIn('ae_eng_' + outgoing + '_committed', x.flags)
                self.assertIn('cc_analysis_collecting', x.flags)
                self.assertFalse(x.condition(engineering.TRIGGERS['ar_' + incoming + '_idle']))
                self.assertEqual(x.resources, paid)
                self.assertEqual({k: v for k, v in x.variables.items() if k.startswith('ae_eng_cost_')}, costs)
                self.assertIs(x.targets['ae_eng_target'], target)
                self.assertEqual(x.variables['ae_eng_progress'], progress)
                self.assertEqual(x.variables['ae_eng_monthly_work'], 25)
                x.effect('artifact_engineering_takeover_' + incoming)
                x.effect('artifact_engineering_monthly')
                self.assertEqual(x.variables['ae_eng_progress'], progress)
                x.month()
                self.assertEqual(x.variables['ae_eng_progress'], progress + 25)
                x.finish()
                self.assertEqual(x.leaders[incoming]['xp'], 200)
                self.assertEqual(x.leaders[outgoing]['xp'], 0)
                self.assertIn('cc_analysis_collecting', x.flags)

    def test_yanhua_is_not_auto_removed_and_can_withdraw_when_lead_and_site_are_unavailable(self):
        x = engineering.Ledger()
        x.leaders['yanhua'] = {'flags': {'cc_yanhua_unique'}, 'class': 'official', 'level': 11, 'xp': 0}
        x.flags.add('cc_analysis_finished')
        x.effect('artifact_engineering_start_li_yanhua')
        x.month()
        paid, progress = dict(x.resources), x.variables['ae_eng_progress']
        x.leaders['li']['class'] = 'commander'
        x.leaders['yanhua']['class'] = 'commander'
        x.capital['controlled'] = False
        before = deepcopy((x.flags, x.resources, x.variables))
        x.effect('artifact_engineering_takeover_an')
        self.assertEqual((x.flags, x.resources, x.variables), before)
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_withdraw_yanhua_available']))
        x.effect('artifact_engineering_withdraw_yanhua')
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)
        self.assertIn('cc_analysis_finished', x.flags)
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_takeover_an_available']))
        x.effect('artifact_engineering_takeover_an')
        self.assertIn('ae_eng_an_committed', x.flags)
        self.assertNotIn('ae_eng_li_committed', x.flags)
        self.assertFalse(x.capital['controlled'])
        self.assertEqual(x.variables['ae_eng_monthly_work'], 0)
        self.assertEqual(x.variables['ae_eng_progress'], progress)
        self.assertEqual(x.resources, paid)
        x.capital['controlled'] = True
        x.month()
        self.assertEqual(x.variables['ae_eng_progress'], progress + 20)
        x.finish()
        self.assertEqual({k: v['xp'] for k, v in x.leaders.items()}, {'an': 200, 'li': 0, 'yanhua': 0})


if __name__ == '__main__':
    unittest.main()
