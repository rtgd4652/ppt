"""执行手动旧档恢复的实际脚本，外部提供地点／项目集合；不模拟原生情报日志和回调。"""
from copy import deepcopy
import unittest

import test_awp06_crisis_state as crisis
from test_crisis_archived_projects import LocatedProjects, TYPES
from check_mod import scalar

SITE = 'event_target:aemusa_ms_archived_cleanup_site'


class RecoveryLedger(LocatedProjects):
    def __init__(self):
        super().__init__()
        self.effect('aemusa_ms_exclusive_initialize')
        self.variables.update({crisis.PREFIX + 'anchor_stage': 30,
                               crisis.PREFIX + 'anchors_archived': 1,
                               crisis.PREFIX + 'anchor_result': 0,
                               crisis.PREFIX + 'anchor_analysis_ticks': 3})
        self.flags.update(crisis.PREFIX + name for name in ('anchor_battle_won', 'anchor_field_evidence',
            'anchor_stabilization_recorded', 'anchor_stabilization_window'))
        self.galaxy_flags = {1: self.planet_flags, 2: {'aemusa_ms_anchor_used', 'aemusa_ms_anchor_destroyed'}}
        self.loop_planet = None
        self.cleanup_site = None
        self.route_owner = True
        self.scans = 0

    def snapshot(self):
        return deepcopy((super().snapshot(), self.galaxy_flags, self.loop_planet, self.cleanup_site, self.route_owner, self.scans))

    def term(self, entry):
        if entry.key == 'is_same_value' and entry.value == crisis.OWNER:
            assert self.scope == 'country'
            return self.route_owner
        if self.scope == 'legacy_planet':
            if entry.key == 'has_planet_flag':
                return entry.value in self.galaxy_flags[self.loop_planet]
            if entry.key == 'is_same_value' and entry.value == crisis.HOST:
                return crisis.HOST in self.targets and self.loop_planet == self.host_number
        return super().term(entry)

    def execute_extra(self, entry):
        if entry.key == 'every_galaxy_planet':
            self.scans += 1
            old_scope, old_planet = self.scope, self.loop_planet
            try:
                for planet in tuple(self.galaxy_flags):
                    self.scope, self.loop_planet = 'legacy_planet', planet
                    if self.condition(crisis.child(entry.value, 'limit')):
                        self.execute([e for e in entry.value if e.key != 'limit'])
            finally:
                self.scope, self.loop_planet = old_scope, old_planet
            return
        if entry.key == 'save_event_target_as' and entry.value == SITE[13:]:
            assert self.scope == 'legacy_planet'
            self.cleanup_site = self.loop_planet
            return
        if entry.key == 'abort_special_project' and scalar(entry.value, 'location') == SITE:
            assert self.scope == 'country'
            assert self.route_owner
            kind = scalar(entry.value, 'type')
            locations = self.project_locations.get(kind, set())
            locations.discard(self.cleanup_site)
            if not locations:
                self.project_locations.pop(kind, None)
                self.projects.discard(kind)
            return
        super().execute_extra(entry)


class LegacyRecoveryTests(unittest.TestCase):
    def test_recovery_unblocks_a_later_node_without_rewriting_its_records(self):
        x = RecoveryLedger()
        x.put(TYPES[2], 2)
        self.assertFalse(x.condition(crisis.TRIGGERS['aemusa_ms_anchor_can_engineer']))
        records = deepcopy((x.flags, x.variables, x.resources, x.planet_flags, x.host_number))
        x.effect('aemusa_ms_anchor_cleanup_legacy_projects')
        self.assertNotIn(TYPES[2], x.projects)
        self.assertTrue(x.condition(crisis.TRIGGERS['aemusa_ms_anchor_can_engineer']))
        self.assertEqual((x.flags, x.variables, x.resources, x.planet_flags, x.host_number), records)
        self.assertEqual(x.foreign_project_locations[TYPES[2]], {1})
        self.assertEqual(x.scans, 1)

    def test_current_active_unknown_and_foreign_projects_survive(self):
        x = RecoveryLedger()
        # 即便当前目标遗留归档标记且活动标记缺失，也必须按当前目标身份排除。
        x.galaxy_flags = {
            1: {'aemusa_ms_anchor_used', 'aemusa_ms_anchor_destroyed'},
            2: {'aemusa_ms_anchor_used', 'aemusa_ms_anchor_destroyed'},
            3: {'aemusa_ms_anchor_used'},
            4: {'aemusa_ms_anchor_used', 'aemusa_ms_anchor_liberated', 'aemusa_ms_anchor_active'},
            5: {'aemusa_ms_anchor_destroyed'},
            6: {'aemusa_ms_anchor_used', 'aemusa_ms_anchor_liberated'},
        }
        for kind in TYPES: x.put(kind, 1, 2, 3, 4, 5, 6)
        x.put('UNRELATED_PROJECT', 2, 6)
        world_flags, foreign = deepcopy((x.galaxy_flags, x.foreign_project_locations))
        records = deepcopy((x.flags, x.variables, x.resources))
        x.effect('aemusa_ms_anchor_cleanup_legacy_projects')
        for kind in TYPES: self.assertEqual(x.project_locations[kind], {1, 3, 4, 5})
        self.assertEqual(x.project_locations['UNRELATED_PROJECT'], {2, 6})
        self.assertEqual(x.galaxy_flags, world_flags)
        self.assertEqual(x.foreign_project_locations, foreign)
        self.assertEqual((x.flags, x.variables, x.resources), records)
        projects = deepcopy(x.project_locations)
        x.effect('aemusa_ms_anchor_cleanup_legacy_projects')
        self.assertEqual(x.project_locations, projects)
        self.assertEqual((x.flags, x.variables, x.resources), records)

    def test_invalid_authority_or_no_history_never_scans(self):
        for fault in ('other_country', 'missing_owner', 'no_archive', 'completed', 'no_private_projects'):
            with self.subTest(fault=fault):
                x = RecoveryLedger()
                x.put('UNRELATED_PROJECT' if fault == 'no_private_projects' else TYPES[2], 2)
                if fault == 'other_country': x.route_owner = False
                elif fault == 'missing_owner': x.targets.discard(crisis.OWNER)
                elif fault == 'no_archive': x.variables[crisis.PREFIX + 'anchors_archived'] = 0
                elif fault == 'completed': x.flags.add(crisis.CRISIS + 'exclusive_completed')
                before = x.snapshot()
                x.effect('aemusa_ms_anchor_cleanup_legacy_projects')
                self.assertEqual(x.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
