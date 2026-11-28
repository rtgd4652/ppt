"""开工前只读筹备入口：无需已付项目，复用个人通讯，不改工程账本。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
from check_mod import parse, scalar

ROOT = engineering.ROOT


def child(entries, key, default=None):
    return next((e.value for e in entries if e.key == key and isinstance(e.value, list)),
                [] if default is None else default)


EVENTS = {scalar(e.value, 'id'): e.value for e in parse(
    (ROOT/'mod/events/artifact_engineering_events.txt').read_text(encoding='utf-8'))
    if e.key == 'country_event'}
PREPARATION = next(e.value for e in parse(
    (ROOT/'mod/common/scripted_loc/artifact_collaboration_loc.txt').read_text(encoding='utf-8'))
    if scalar(e.value, 'name') == 'GetArtifactEngineeringPreparation')


def option(event, name):
    return next(e.value for e in event if e.key == 'option' and scalar(e.value, 'name') == name)


def reason(ledger):
    for e in PREPARATION:
        if e.key == 'text' and ledger.condition(child(e.value, 'trigger')):
            return scalar(e.value, 'localization_key')
    return scalar(PREPARATION, 'default')


def normalized(entries):
    return [(e.key, normalized(e.value) if isinstance(e.value, list) else e.value) for e in entries]


def navigation_only(entries):
    for entry in entries:
        if entry.key == 'country_event':
            if not all(e.key in ('id', 'days') for e in entry.value):
                return False
        elif entry.key in ('if', 'else_if', 'else'):
            if not navigation_only([e for e in entry.value if e.key != 'limit']):
                return False
        else:
            return False
    return True


class EngineeringPreparationTests(unittest.TestCase):
    def test_unpaid_unqualified_player_can_open_without_reserving_people_or_money(self):
        ledger = engineering.Ledger()
        ledger.resources = {k: 0 for k in ledger.resources}
        ledger.techs.clear()
        ledger.leaders.clear()
        before = deepcopy((ledger.flags, ledger.resources, ledger.variables, ledger.targets))
        entry = option(EVENTS['artifact_engineering.10'], 'artifact_engineering.prepare_people')
        self.assertTrue(ledger.condition(child(entry, 'trigger')))
        self.assertTrue(ledger.condition(child(EVENTS['artifact_engineering.50'], 'trigger')))
        self.assertEqual(reason(ledger), 'artifact_engineering.prep_technology')
        self.assertFalse(any(e.key == 'immediate' for e in EVENTS['artifact_engineering.50']))
        for item in EVENTS['artifact_engineering.50']:
            if item.key == 'option':
                self.assertTrue(navigation_only(child(item.value, 'hidden_effect')))
        self.assertEqual((ledger.flags, ledger.resources, ledger.variables, ledger.targets), before)

    def test_existing_unpaid_guards_and_project_states_produce_specific_next_steps(self):
        cases = ('active', 'ready', 'completed', 'cooldown', 'capital', 'research', 'resources', 'lead', 'can_start')
        for case in cases:
            with self.subTest(case=case):
                ledger = engineering.Ledger()
                if case in ('active', 'ready', 'completed', 'cooldown'):
                    ledger.flags.add('ae_eng_' + case)
                elif case == 'capital':
                    ledger.capital['controlled'] = False
                elif case == 'research':
                    ledger.options = ['tech_artifact_resonance_manufacturing', 'tech_artifact_phase_energy',
                                      'tech_artifact_crossing_trade']
                elif case == 'resources':
                    ledger.resources['energy'] = 499
                elif case == 'lead':
                    # 晏华具备记录与职业也不能取代未具备资格的安/丽主导。
                    ledger.leaders = {'yanhua': {'flags': {'cc_yanhua_unique'}, 'class': 'official', 'level': 11, 'xp': 0}}
                    ledger.flags.add('cc_analysis_finished')
                before = deepcopy((ledger.flags, ledger.resources, ledger.variables, ledger.leaders))
                self.assertEqual(reason(ledger), 'artifact_engineering.prep_' + case)
                self.assertEqual((ledger.flags, ledger.resources, ledger.variables, ledger.leaders), before)

    def test_all_three_contacts_reuse_guarded_delayed_routes_and_return_to_original_workshop(self):
        preparation = EVENTS['artifact_engineering.50']
        for person in ('an', 'li', 'yanhua'):
            name = 'artifact_engineering.contact_' + person
            self.assertEqual(normalized(option(preparation, name)), normalized(option(EVENTS['artifact_engineering.40'], name)))
            event = child(child(option(preparation, name), 'hidden_effect'), 'country_event')
            self.assertEqual(scalar(event, 'days'), '1')
        back = option(preparation, 'artifact_engineering.back_to_project')
        self.assertEqual(scalar(child(child(back, 'hidden_effect'), 'country_event'), 'id'), 'artifact_engineering.10')


if __name__ == '__main__':
    unittest.main()
