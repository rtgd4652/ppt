"""工坊结算回执只读既有方向旗与科技状态，不把候选或旧档未知写成完成。"""
from copy import deepcopy
from itertools import combinations
import unittest

import test_artifact_engineering_state as engineering
from check_mod import parse, scalar

ROOT = engineering.ROOT
TEXTS = {scalar(e.value, 'name'): e.value for e in parse(
    (ROOT/'mod/common/scripted_loc/artifact_collaboration_loc.txt').read_text(encoding='utf-8'))
    if e.key == 'defined_text'}
CHOICES = {'manufacturing': 'tech_artifact_resonance_manufacturing',
           'energy': 'tech_artifact_phase_energy', 'trade': 'tech_artifact_crossing_trade'}


class Ledger(engineering.Ledger):
    def __init__(self):
        super().__init__()
        self.researching = set()

    def term(self, entry, obj=None):
        if entry.key == 'is_researching_technology':
            return entry.value in self.researching
        return super().term(entry, obj)


def displayed(name, ledger):
    for e in TEXTS[name]:
        if e.key == 'text':
            trigger = next(v.value for v in e.value if v.key == 'trigger')
            if ledger.condition(trigger):
                return scalar(e.value, 'localization_key')
    return scalar(TEXTS[name], 'default')


def snapshot(x):
    return deepcopy((x.flags, x.resources, x.variables, x.leaders, x.options, x.techs, x.researching))


class EngineeringOutcomeTests(unittest.TestCase):
    def test_three_actual_claims_keep_history_while_research_state_changes(self):
        for choice, tech in CHOICES.items():
            with self.subTest(choice=choice):
                x = Ledger()
                x.effect('artifact_engineering_start_li')
                x.finish()
                x.effect('artifact_engineering_claim_' + choice)
                self.assertIn('ae_eng_selected_' + choice, x.flags)
                self.assertNotIn(tech, x.techs)
                self.assertEqual(displayed('GetArtifactEngineeringResearchOutcome', x),
                                 'artifact_engineering.outcome_' + choice)
                before = snapshot(x)
                self.assertEqual(displayed('GetArtifactEngineeringSelectedResearchState', x),
                                 'artifact_engineering.outcome_option')
                self.assertEqual(snapshot(x), before)
                x.researching.add(tech)
                self.assertEqual(displayed('GetArtifactEngineeringSelectedResearchState', x),
                                 'artifact_engineering.outcome_researching')
                x.techs.add(tech)  # 已研究优先，即使夹具仍保留在研和候选叶状态。
                self.assertEqual(displayed('GetArtifactEngineeringSelectedResearchState', x),
                                 'artifact_engineering.outcome_researched')
                x.techs.remove(tech)
                x.researching.clear()
                x.options.remove(tech)
                before = snapshot(x)
                self.assertEqual(displayed('GetArtifactEngineeringSelectedResearchState', x),
                                 'artifact_engineering.outcome_status_unknown')
                self.assertEqual(snapshot(x), before)

    def test_archived_or_legacy_unmarked_records_are_not_assigned_a_direction(self):
        x = Ledger()
        x.effect('artifact_engineering_start_an')
        x.finish()
        x.effect('artifact_engineering_archive')
        before = snapshot(x)
        self.assertEqual(displayed('GetArtifactEngineeringResearchOutcome', x),
                         'artifact_engineering.outcome_unmarked')
        self.assertEqual(snapshot(x), before)

    def test_conflicting_two_or_three_receipts_never_guess_or_repair(self):
        for size in (2, 3):
            for choices in combinations(CHOICES, size):
                with self.subTest(choices=choices):
                    x = Ledger()
                    x.flags.update('ae_eng_selected_' + choice for choice in choices)
                    x.techs.add(CHOICES[choices[0]])
                    before = snapshot(x)
                    self.assertEqual(displayed('GetArtifactEngineeringResearchOutcome', x),
                                     'artifact_engineering.outcome_conflict')
                    self.assertEqual(snapshot(x), before)


if __name__ == '__main__':
    unittest.main()
