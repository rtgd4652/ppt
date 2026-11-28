"""按国家与地点记录原生项目请求，检查归档清理边界；不模拟科研船或on_fail引擎回调。"""
from copy import deepcopy
import unittest

import test_awp06_crisis_state as crisis
from check_mod import scalar

TYPES = tuple('AEMUSA_MS_ANCHOR_' + suffix for suffix in ('SURVEY', 'FIELD', 'ENGINEERING'))


class LocatedProjects(crisis.ExclusiveLedger):
    def __init__(self):
        super().__init__()
        self.project_locations = {}
        self.foreign_project_locations = {TYPES[2]: {1}}

    def put(self, kind, *locations):
        self.project_locations[kind] = set(locations)
        self.projects.add(kind)

    def snapshot(self):
        return deepcopy((super().snapshot(), self.project_locations, self.foreign_project_locations))

    def execute_extra(self, entry):
        if entry.key == 'abort_special_project' and scalar(entry.value, 'location'):
            self.assert_country_and_host(entry.value)
            kind = scalar(entry.value, 'type')
            locations = self.project_locations.get(kind, set())
            locations.discard(self.host_number)
            if not locations:
                self.project_locations.pop(kind, None)
                self.projects.discard(kind)
            return
        super().execute_extra(entry)

    def assert_country_and_host(self, entries):
        assert self.scope == 'country'
        assert scalar(entries, 'location') == crisis.HOST


def ready(result=2):
    x = LocatedProjects()
    x.effect('aemusa_ms_exclusive_initialize')
    x.variables.update({crisis.PREFIX + 'anchor_stage': 30,
                        crisis.PREFIX + 'anchor_result': result,
                        crisis.PREFIX + 'anchor_analysis_ticks': 3,
                        crisis.PREFIX + 'anchor_losses': int(result == 2)})
    x.flags.update(crisis.PREFIX + name for name in (
        'anchor_battle_won', 'anchor_field_evidence', 'anchor_stabilization_recorded',
        'anchor_stabilization_window'))
    if result == 2:
        x.deposits.clear()
    return x


class ArchivedProjectTests(unittest.TestCase):
    def test_failed_archive_clears_old_project_and_unblocks_next_node(self):
        x = ready()
        for kind in TYPES: x.put(kind, 1)
        x.put('UNRELATED_PROJECT', 1, 9)
        foreign = deepcopy(x.foreign_project_locations)
        x.effect('aemusa_ms_anchor_archive')
        self.assertEqual(x.project_locations, {'UNRELATED_PROJECT': {1, 9}})
        self.assertEqual(x.foreign_project_locations, foreign)
        self.assertEqual(x.variables[crisis.PREFIX + 'anchors_archived'], 1)
        self.assertEqual(x.variables[crisis.PREFIX + 'anchor_losses'], 1)
        before = x.snapshot()
        x.effect('aemusa_ms_anchor_archive')
        self.assertEqual(x.snapshot(), before)
        # 外部提供下一节点的真实准备完成态，不把旧节点记录迁移当成游戏验收。
        x.host_number = 2
        x.planet_flags = {'aemusa_ms_anchor_active', 'aemusa_ms_anchor_minerals_2'}
        x.deposits = {'d_minerals_2'}
        x.variables.update({crisis.PREFIX + 'anchor_stage': 30, crisis.PREFIX + 'anchor_result': 0})
        self.assertTrue(x.condition(crisis.TRIGGERS['aemusa_ms_anchor_can_engineer']))

    def test_same_type_elsewhere_other_types_and_other_countries_are_preserved(self):
        x = ready(1)
        x.put(TYPES[2], 1, 9)
        x.put('UNRELATED_PROJECT', 1)
        before_foreign = deepcopy(x.foreign_project_locations)
        x.effect('aemusa_ms_anchor_archive')
        self.assertEqual(x.project_locations[TYPES[2]], {9})
        self.assertEqual(x.project_locations['UNRELATED_PROJECT'], {1})
        self.assertEqual(x.foreign_project_locations, before_foreign)

    def test_unfinished_or_unknown_target_cannot_cancel_projects(self):
        for fault in ('unsettled', 'no_battle', 'no_field', 'analysis_short', 'missing_target'):
            with self.subTest(fault=fault):
                x = ready(0 if fault == 'unsettled' else 2)
                x.put(TYPES[2], 1)
                if fault == 'no_battle': x.flags.discard(crisis.PREFIX + 'anchor_battle_won')
                elif fault == 'no_field': x.flags.discard(crisis.PREFIX + 'anchor_field_evidence')
                elif fault == 'analysis_short': x.variables[crisis.PREFIX + 'anchor_analysis_ticks'] = 2
                elif fault == 'missing_target': x.targets.discard(crisis.HOST)
                before = x.snapshot()
                x.effect('aemusa_ms_anchor_clear_archived_projects')
                self.assertEqual(x.snapshot(), before)
                if fault != 'missing_target':
                    x.effect('aemusa_ms_anchor_archive')
                    self.assertEqual(x.snapshot(), before)

    def test_legacy_between_nodes_cleanup_happens_before_selecting_a_new_host(self):
        x = ready()
        x.variables.update({crisis.PREFIX + 'anchor_stage': 0, crisis.PREFIX + 'anchors_archived': 1})
        x.planet_flags.discard('aemusa_ms_anchor_active')
        x.planet_flags.add('aemusa_ms_anchor_destroyed')
        x.put(TYPES[2], 1)
        x.effect('aemusa_ms_anchor_select')
        self.assertNotIn(TYPES[2], x.projects)
        self.assertIn('random_system_within_border', x.external_requests)
        self.assertEqual(x.variables[crisis.PREFIX + 'anchor_losses'], 1)
        self.assertEqual(x.foreign_project_locations[TYPES[2]], {1})


if __name__ == '__main__':
    unittest.main()
