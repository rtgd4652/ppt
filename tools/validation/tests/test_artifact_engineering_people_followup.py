"""完工后的人员页面往返保留研究机会和工程结果，不重新占用人物或开工。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
import test_artifact_engineering_preparation as preparation
from check_mod import scalar

EVENTS, child, option = preparation.EVENTS, preparation.child, preparation.option


class HumanLedger(engineering.Ledger):
    def term(self, entry, obj=None):
        if entry.key == 'is_ai':
            return entry.value == 'no'  # 原生玩家类别作为外部事实供给。
        return super().term(entry, obj)


def state(x):
    return deepcopy((x.flags, x.variables, x.resources, x.leaders, x.options, x.techs))


def description(x):
    return [scalar(e.value, 'text') for e in EVENTS['artifact_engineering.50']
            if e.key == 'desc' and x.condition(child(e.value, 'trigger'))]


class PeopleFollowupTests(unittest.TestCase):
    def test_waiting_result_can_visit_freed_people_and_return_without_consuming_choice(self):
        x = HumanLedger()
        x.effect('artifact_engineering_start_li_an')
        x.finish()
        self.assertTrue(x.condition(engineering.TRIGGERS['ar_an_idle']))
        self.assertTrue(x.condition(engineering.TRIGGERS['ar_li_idle']))
        before = state(x)
        for page in ('artifact_engineering.10', 'artifact_engineering.20'):
            entry = option(EVENTS[page], 'artifact_engineering.prepare_people')
            self.assertTrue(x.condition(child(entry, 'trigger')))
            x.execute(child(entry, 'hidden_effect'))
            self.assertEqual(x.events[-1], 'artifact_engineering.50')
        self.assertEqual(description(x), ['artifact_engineering.people_followup_body'])
        back = option(EVENTS['artifact_engineering.50'], 'artifact_engineering.choose_research')
        self.assertEqual(preparation.normalized(child(back, 'trigger')),
                         preparation.normalized(child(EVENTS['artifact_engineering.20'], 'trigger')))
        self.assertTrue(x.condition(child(back, 'trigger')))
        x.execute(child(back, 'hidden_effect'))
        self.assertEqual(x.events[-1], 'artifact_engineering.20')
        self.assertEqual(state(x), before)
        self.assertIn('ae_eng_ready', x.flags)

    def test_claimed_or_archived_result_keeps_people_entry_but_old_return_falls_back(self):
        for action in ('claim_manufacturing', 'archive'):
            with self.subTest(action=action):
                x = HumanLedger()
                x.effect('artifact_engineering_start_an')
                x.finish()
                x.effect('artifact_engineering_' + action)
                entry = option(EVENTS['artifact_engineering.10'], 'artifact_engineering.prepare_people')
                self.assertTrue(x.condition(child(entry, 'trigger')))
                self.assertEqual(description(x), ['artifact_engineering.people_followup_body'])
                back = option(EVENTS['artifact_engineering.50'], 'artifact_engineering.choose_research')
                self.assertFalse(x.condition(child(back, 'trigger')))
                before = state(x)
                x.execute(child(back, 'hidden_effect'))
                self.assertEqual(x.events[-1], 'artifact_engineering.10')
                x.effect('artifact_engineering_start_an')
                self.assertEqual(state(x), before)
                self.assertNotIn('ae_eng_ready', x.flags)

    def test_unstarted_and_active_project_keep_the_existing_preparation_and_collaboration_paths(self):
        x = HumanLedger()
        entry = option(EVENTS['artifact_engineering.10'], 'artifact_engineering.prepare_people')
        self.assertTrue(x.condition(child(entry, 'trigger')))
        self.assertEqual(description(x), ['artifact_engineering.preparation_body'])
        x.effect('artifact_engineering_start_li')
        self.assertFalse(x.condition(child(entry, 'trigger')))
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_collaboration_editable']))
        self.assertEqual(description(x), ['artifact_engineering.preparation_body'])
        self.assertFalse(any(e.key == 'immediate' for e in EVENTS['artifact_engineering.50']))


if __name__ == '__main__':
    unittest.main()
