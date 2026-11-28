"""核对工坊定位读旧目标、允许定位占领现场，并在目标失效时返回既有流程。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
from check_mod import parse, scalar

ROOT = engineering.ROOT
EVENTS = {scalar(e.value, 'id'): e.value for e in parse(
    (ROOT/'mod/events/artifact_engineering_events.txt').read_text(encoding='utf-8'))
    if e.key == 'country_event'}


def child(entries, key):
    return next((e.value for e in entries if e.key == key and isinstance(e.value, list)), [])


def entry(event_id):
    return next(e.value for e in EVENTS[event_id] if e.key == 'option'
                and scalar(e.value, 'name') == 'artifact_engineering.inspect_site')


class EngineeringSiteTests(unittest.TestCase):
    def test_moved_capital_and_occupied_original_site_keep_original_location(self):
        ledger = engineering.Ledger()
        ledger.effect('artifact_engineering_start_li_an')
        original = ledger.capital
        ledger.capital = deepcopy(original)
        ledger.capital['flags'].clear()
        original.update(controlled=False, bombarded=True)
        snapshot = deepcopy((ledger.flags, ledger.resources, ledger.variables, original))
        for event_id in ('artifact_engineering.10', 'artifact_engineering.40'):
            self.assertTrue(ledger.condition(child(entry(event_id), 'trigger')))
        self.assertTrue(ledger.condition(child(EVENTS['artifact_engineering.60'], 'trigger')))
        ledger.execute(child(EVENTS['artifact_engineering.59'], 'immediate'))
        self.assertEqual(ledger.events[-1], 'artifact_engineering.60')
        self.assertIs(ledger.targets['ae_eng_target'], original)
        self.assertEqual(scalar(EVENTS['artifact_engineering.60'], 'location'), 'event_target:ae_eng_target@root')
        self.assertFalse(any(e.key == 'immediate' for e in EVENTS['artifact_engineering.60']))
        self.assertEqual((ledger.flags, ledger.resources, ledger.variables, original), snapshot)

    def test_missing_or_invalid_original_target_hides_entry_and_routes_back(self):
        for change in ('missing', 'ownership', 'colony', 'marker'):
            with self.subTest(change=change):
                ledger = engineering.Ledger()
                ledger.effect('artifact_engineering_start_li')
                if change == 'missing':
                    ledger.targets.clear()
                elif change == 'ownership':
                    ledger.capital['owned'] = False
                elif change == 'colony':
                    ledger.capital['colony'] = False
                else:
                    ledger.capital['flags'].clear()
                for event_id in ('artifact_engineering.10', 'artifact_engineering.20', 'artifact_engineering.40'):
                    self.assertFalse(ledger.condition(child(entry(event_id), 'trigger')))
                self.assertFalse(ledger.condition(child(EVENTS['artifact_engineering.60'], 'trigger')))
                before = deepcopy((ledger.flags, ledger.resources, ledger.variables))
                ledger.execute(child(EVENTS['artifact_engineering.59'], 'immediate'))
                self.assertEqual(ledger.events[-1], 'artifact_engineering.10')
                self.assertEqual((ledger.flags, ledger.resources, ledger.variables), before)

    def test_completed_unclaimed_project_can_locate_without_awarding_again(self):
        ledger = engineering.Ledger()
        ledger.effect('artifact_engineering_start_li_an')
        ledger.finish()
        self.assertTrue(ledger.condition(child(entry('artifact_engineering.20'), 'trigger')))
        before = deepcopy((ledger.flags, ledger.resources, ledger.variables, ledger.leaders))
        ledger.execute(child(EVENTS['artifact_engineering.59'], 'immediate'))
        self.assertEqual(ledger.events[-1], 'artifact_engineering.60')
        self.assertEqual((ledger.flags, ledger.resources, ledger.variables, ledger.leaders), before)
        research = next(e.value for e in EVENTS['artifact_engineering.60'] if e.key == 'option'
                        and scalar(e.value, 'name') == 'artifact_engineering.choose_research')
        self.assertTrue(ledger.condition(child(research, 'trigger')))
        self.assertEqual(scalar(child(child(research, 'hidden_effect'), 'country_event'), 'id'), 'artifact_engineering.20')


if __name__ == '__main__':
    unittest.main()
