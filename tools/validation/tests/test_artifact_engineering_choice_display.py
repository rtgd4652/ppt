"""领取等待页显示三研究方向的原因；只读原门槛，不改领取或归档。"""
from copy import deepcopy
import re
import unittest

import test_artifact_engineering_state as engineering
from check_mod import parse, scalar

ROOT = engineering.ROOT
TEXTS = {scalar(e.value, 'name'): e.value for e in parse(
    (ROOT/'mod/common/scripted_loc/artifact_collaboration_loc.txt').read_text(encoding='utf-8'))
    if e.key == 'defined_text'}
CASES = (
    ('Manufacturing', 'manufacturing', 'tech_artifact_resonance_manufacturing', 'tech_artifact_relic_fabrication'),
    ('Energy', 'energy', 'tech_artifact_phase_energy', 'tech_artifact_tarot_economy'),
    ('Trade', 'trade', 'tech_artifact_crossing_trade', 'tech_artifact_central_court_protocols'),
)


def shown(ledger, name):
    text = TEXTS['GetArtifactEngineering' + name + 'Choice']
    for e in text:
        if e.key == 'text':
            trigger = next(v.value for v in e.value if v.key == 'trigger')
            if ledger.condition(trigger):
                return scalar(e.value, 'localization_key')
    return scalar(text, 'default')


class ResearchChoiceDisplayTests(unittest.TestCase):
    def test_priority_and_availability_match_all_three_original_guards(self):
        for name, choice, tech, prerequisite in CASES:
            with self.subTest(choice=choice):
                ledger = engineering.Ledger()
                ledger.techs.discard(prerequisite)
                ledger.techs.add(tech)
                ledger.researching.add(tech)
                ledger.options.append(tech)
                sequence = [
                    ('choice_known', lambda: ledger.techs.discard(tech)),
                    ('choice_researching', lambda: ledger.researching.clear()),
                    ('choice_registered', lambda: ledger.options.clear()),
                    ('choice_requires_' + choice, lambda: ledger.techs.add(prerequisite)),
                    ('choice_available', lambda: None),
                ]
                for expected, step in sequence:
                    before = deepcopy((ledger.flags, ledger.techs, ledger.researching, ledger.options,
                                       ledger.resources, ledger.variables, ledger.leaders))
                    self.assertEqual(shown(ledger, name), 'artifact_engineering.' + expected)
                    self.assertEqual(ledger.condition(engineering.TRIGGERS['artifact_engineering_' + choice + '_available']),
                                     expected == 'choice_available')
                    self.assertEqual((ledger.flags, ledger.techs, ledger.researching, ledger.options,
                                      ledger.resources, ledger.variables, ledger.leaders), before)
                    step()

    def test_list_is_only_used_in_the_existing_waiting_result_page(self):
        events = {scalar(e.value, 'id'): e.value for e in parse(
            (ROOT/'mod/events/artifact_engineering_events.txt').read_text(encoding='utf-8')) if e.key == 'country_event'}
        consumers = [key for key, value in events.items() if scalar(value, 'desc') == 'artifact_engineering.result.desc']
        self.assertEqual(consumers, ['artifact_engineering.20'])
        trigger = next(e.value for e in events[consumers[0]] if e.key == 'trigger')
        self.assertTrue({'ae_eng_ready', 'ae_eng_completed'} <= {e.value for e in trigger if e.key == 'has_country_flag'})
        text = (ROOT/'mod/localisation/simp_chinese/artifact_engineering_l_simp_chinese.yml').read_text(encoding='utf-8-sig')
        usages = re.findall(r'^ ([^\s:]+):0 "[^\n]*\$artifact_engineering\.result\.choices\$[^\n]*"$', text, re.M)
        self.assertEqual(usages, ['artifact_engineering.result.desc'])


if __name__ == '__main__':
    unittest.main()
