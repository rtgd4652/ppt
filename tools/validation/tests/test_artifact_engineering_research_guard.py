"""工坊一次性研究选择排除当前在研项目；候选、研究中和已知状态由原生叶夹具分别提供。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
import test_artifact_engineering_preparation as preparation
from check_mod import parse, scalar

CHOICES = {'manufacturing': 'tech_artifact_resonance_manufacturing',
           'energy': 'tech_artifact_phase_energy', 'trade': 'tech_artifact_crossing_trade'}
RESULT = next(e.value for e in parse(
    (engineering.ROOT/'mod/events/artifact_engineering_events.txt').read_text(encoding='utf-8'))
    if e.key == 'country_event' and scalar(e.value, 'id') == 'artifact_engineering.20')


def state(x):
    return deepcopy((x.flags, x.variables, x.resources, x.leaders, x.options))


class ResearchGuardTests(unittest.TestCase):
    def test_each_research_in_progress_blocks_old_button_and_claim_but_keeps_other_choice(self):
        for choice, tech in CHOICES.items():
            with self.subTest(choice=choice):
                x = engineering.Ledger()
                x.effect('artifact_engineering_start_li')
                x.finish()
                x.researching.add(tech)
                self.assertNotIn(tech, x.options)
                self.assertNotIn(tech, x.techs)
                self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_' + choice + '_available']))
                option = next(e.value for e in RESULT if e.key == 'option'
                              and scalar(e.value, 'name') == 'artifact_engineering.research_' + choice)
                trigger = next(e.value for e in option if e.key == 'trigger')
                self.assertFalse(x.condition(trigger))
                before = state(x)
                x.effect('artifact_engineering_claim_' + choice)
                self.assertEqual(state(x), before)
                self.assertIn('ae_eng_ready', x.flags)
                other = next(name for name in CHOICES if name != choice)
                self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_' + other + '_available']))
                x.effect('artifact_engineering_claim_' + other)
                self.assertNotIn('ae_eng_ready', x.flags)
                self.assertIn('ae_eng_selected_' + other, x.flags)
                self.assertNotIn('ae_eng_selected_' + choice, x.flags)
                self.assertEqual(x.options, [CHOICES[other]])
                self.assertEqual(x.resources, before[2])
                self.assertEqual(x.leaders, before[3])

    def test_all_directions_researching_prevent_new_fee_and_one_remaining_direction_restores_start(self):
        x = engineering.Ledger()
        x.researching.update(CHOICES.values())
        self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_research_needed']))
        self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_research')
        before = state(x)
        x.effect('artifact_engineering_start_an')
        self.assertEqual(state(x), before)
        x.researching.remove(CHOICES['energy'])
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_research_needed']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_can_start')
        x.effect('artifact_engineering_start_an')
        self.assertIn('ae_eng_active', x.flags)
        self.assertEqual(x.resources['energy'], before[2]['energy'] - 500)
        paid = dict(x.resources)
        x.researching.update(CHOICES.values())
        x.finish()  # 开工后科研状态改变不撤销已付工单或剥夺原工坊成果。
        self.assertIn('ae_eng_completed', x.flags)
        self.assertIn('ae_eng_ready', x.flags)
        self.assertEqual(x.resources, paid)
        self.assertEqual(x.leaders['an']['xp'], 200)
        before_claim = state(x)
        x.effect('artifact_engineering_claim_energy')
        self.assertEqual(state(x), before_claim)


if __name__ == '__main__':
    unittest.main()
