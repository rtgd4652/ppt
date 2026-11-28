"""丽／晏华自由协作的工程贡献与个人研判占用；只读真实脚本，不模拟引擎。"""
from copy import deepcopy
from unittest.mock import patch
import unittest

import test_artifact_engineering_state as engineering

COURT = engineering.load('mod/common/scripted_triggers/central_court_triggers.txt')


def prepared():
    x = engineering.Ledger()
    x.leaders['yanhua'] = {'flags': {'cc_yanhua_unique'}, 'class': 'official', 'level': 11, 'xp': 0}
    x.flags.add('cc_analysis_finished')
    return x


class YanhuaCollaborationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(engineering.TRIGGERS,
            {key: COURT[key] for key in ('cc_yanhua_available', 'cc_analysis_idle')}))

    def test_paid_pair_uses_existing_growth_and_pays_only_present_participants_once(self):
        x = prepared()
        x.effect('artifact_engineering_start_li_yanhua')
        self.assertEqual(x.resources, dict(energy=9500, minerals=9000, alloys=9700, unity=9800))
        self.assertEqual(x.variables['ae_eng_monthly_work'], 24)
        self.assertFalse(x.condition(COURT['cc_analysis_idle']))
        self.assertTrue(x.condition(engineering.TRIGGERS['ar_an_idle']))
        paid = deepcopy(x.resources)
        x.effect('artifact_engineering_start_li_yanhua')
        x.finish()
        x.effect('artifact_engineering_complete')
        self.assertEqual(x.resources, paid)
        self.assertEqual({k: v['xp'] for k, v in x.leaders.items()}, {'an': 0, 'li': 200, 'yanhua': 200})
        self.assertEqual(x.capital['modifiers'], ['artifact_engineering_calibrated_workshop'])
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)
        self.assertTrue(x.condition(COURT['cc_analysis_idle']))
        x.effect('artifact_engineering_start_li_yanhua')
        self.assertEqual(x.resources, paid)

    def test_single_helper_slot_exchanges_without_progress_or_cost_reset(self):
        x = prepared()
        x.effect('artifact_engineering_start_li_an')
        x.month()
        progress, paid = x.variables['ae_eng_progress'], deepcopy(x.resources)
        x.effect('artifact_engineering_join_yanhua')
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)
        x.effect('artifact_engineering_withdraw_an')
        x.effect('artifact_engineering_join_yanhua')
        self.assertIn('ae_eng_yanhua_committed', x.flags)
        self.assertNotIn('ae_eng_an_committed', x.flags)
        self.assertEqual(x.variables['ae_eng_monthly_work'], 24)
        x.effect('artifact_engineering_join_an')
        x.effect('artifact_engineering_monthly')
        self.assertNotIn('ae_eng_an_committed', x.flags)
        self.assertEqual(x.variables['ae_eng_progress'], progress)
        self.assertEqual(x.resources, paid)
        x.effect('artifact_engineering_withdraw_yanhua')
        self.assertTrue(x.condition(COURT['cc_analysis_idle']))
        x.effect('artifact_engineering_join_an')
        self.assertIn('ae_eng_an_committed', x.flags)
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)
        self.assertEqual(x.resources, paid)

    def test_true_record_role_and_finished_personal_work_are_required(self):
        for fault in ('absent', 'commander', 'no_record', 'collecting', 'conclusion', 'cooldown'):
            with self.subTest(fault=fault):
                x = prepared()
                if fault == 'absent': del x.leaders['yanhua']
                elif fault == 'commander': x.leaders['yanhua']['class'] = 'commander'
                elif fault == 'no_record': x.flags.remove('cc_analysis_finished')
                else: x.flags.add('cc_analysis_' + fault)
                before = deepcopy((x.flags, x.resources, x.variables))
                x.effect('artifact_engineering_start_li_yanhua')
                self.assertEqual((x.flags, x.resources, x.variables), before)
        x = prepared()
        x.effect('artifact_engineering_start_an')
        x.effect('artifact_engineering_join_yanhua')
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)

    def test_pause_withdraw_and_loss_release_without_touching_analysis_history(self):
        x = prepared()
        x.effect('artifact_engineering_start_li_yanhua')
        x.month()
        progress, paid = x.variables['ae_eng_progress'], deepcopy(x.resources)
        x.leaders['yanhua']['class'] = 'commander'
        x.month()
        self.assertEqual(x.variables['ae_eng_progress'], progress)
        self.assertIn('ae_eng_yanhua_committed', x.flags)
        x.effect('artifact_engineering_withdraw_yanhua')
        self.assertEqual(x.variables['ae_eng_monthly_work'], 20)
        self.assertEqual(x.resources, paid)
        self.assertIn('cc_analysis_finished', x.flags)
        x.leaders['yanhua']['class'] = 'official'
        x.effect('artifact_engineering_join_yanhua')
        x.capital['owned'] = False
        x.month()
        self.assertNotIn('ae_eng_yanhua_committed', x.flags)
        self.assertIn('cc_analysis_finished', x.flags)
        self.assertTrue(x.condition(COURT['cc_analysis_idle']))
        self.assertEqual(x.resources, paid)
        self.assertEqual(x.leaders['yanhua']['xp'], 0)


if __name__ == '__main__':
    unittest.main()
