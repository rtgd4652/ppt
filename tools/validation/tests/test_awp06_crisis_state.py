"""回放真实危机脚本的账本保护，不模拟舰队、项目、巨构或引擎回调。

仅提供明确的外部接口夹具和一个行星矿藏集合，核对要求移除的 key、
一次性结算与权限边界。这里的通过不能替代游戏内损失或存读档验证。
"""

from copy import deepcopy
import operator
import re
import unittest

from test_awp02_state import ROOT, PREFIX, child, expand, scalar
from test_awp04_entry_state import CrisisLedger
from check_mod import parse


CRISIS = "aemusa_ms_crisis_"
HOST = "event_target:aemusa_ms_current_anchor_target"
OWNER = "event_target:aemusa_ms_crisis_route_owner"
BRIEFING = "event_target:aemusa_ms_linked_briefing_target"


def read_crisis_script(relative):
    """局部保留新代码的数字比较，不放宽旧解释器的未知语法检查。"""
    source = (ROOT / relative).read_text(encoding="utf-8")
    names = {">=": "ge", "<=": "le", ">": "gt", "<": "lt"}
    source = re.sub(
        r"\b(value|amount)\s*(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)",
        lambda match: f"{match[1]}_{names[match[2]]} = {match[3]}", source,
    )
    if re.search(r"[<>!]", re.sub(r"#[^\n]*", "", source)):
        raise AssertionError("危机账本测试遇到未支持的比较运算符")
    return parse(source)


TRIGGERS = {item.key: item.value for item in read_crisis_script(
    "mod/common/scripted_triggers/aemusa_ms_exclusive_triggers.txt")}
EFFECTS = {item.key: item.value for item in read_crisis_script(
    "mod/common/scripted_effects/aemusa_ms_exclusive_effects.txt")}
EVENTS = {scalar(item.value, "id"): item.value for item in read_crisis_script(
    "mod/events/aemusa_ms_exclusive_events.txt") if item.key == "country_event"}


class ExclusiveLedger(CrisisLedger):
    # 只提供已在外部确认的接口结果，不实现真实到场、控制权与巨构状态。
    EXTERNAL_CONDITIONS = {
        "aemusa_ms_anchor_controlled", "aemusa_ms_flagship_at_current_anchor",
        "aemusa_ms_baseline_operational", "aemusa_ms_has_anchor_candidate",
        "aemusa_ms_anchor_reachable", "aemusa_ms_has_operational_flagship",
        "artifact_crisis_intelligence_identified",
    }
    EXTERNAL_EFFECTS = {
        "aemusa_ms_flagship_ensure_present", "aemusa_ms_flagship_monthly_update",
        "aemusa_ms_baseline_monthly_update", "random_system_within_border",
    }

    def __init__(self):
        super().__init__()
        self.events.update(EVENTS)
        self.variables.update({PREFIX + "chapter_index": 11, PREFIX + "act_index": 4})
        self.flags.update(PREFIX + key for key in (
            "chapter_10_completed", "history_vanilla_crisis_settled",
            "investigation_joint_response_authorized",
        ))
        self.scope = "country"
        self.targets = {HOST, OWNER}
        self.host_number = 1
        self.briefing_host = None
        self.planet_flags = {"aemusa_ms_anchor_active", "aemusa_ms_anchor_minerals_2"}
        self.deposits = {"d_minerals_2", "d_energy_5"}
        self.removed_deposits = []
        self.external_conditions = {name: True for name in self.EXTERNAL_CONDITIONS}
        self.external_conditions["artifact_crisis_intelligence_identified"] = False
        self.external_requests = []
        self.projects = set()

    def snapshot(self):
        return deepcopy((super().snapshot(), self.targets, self.planet_flags,
                         self.deposits, self.removed_deposits, self.external_requests, self.projects,
                         self.host_number, self.briefing_host))

    def in_scope(self, target, operation, entries):
        if target not in self.targets:
            raise AssertionError(f"夹具中不存在目标：{target}")
        previous = self.scope
        self.scope = {HOST: "planet", OWNER: "country", BRIEFING: "briefing_planet"}[target]
        try:
            return operation(entries)
        finally:
            self.scope = previous

    def term(self, entry):
        key, value = entry.key, entry.value
        if key in self.EXTERNAL_CONDITIONS:
            result = self.external_conditions[key]
            return result if value == "yes" else not result
        if key in TRIGGERS:
            return self.condition(TRIGGERS[key]) == (value == "yes")
        if key in (HOST, OWNER, BRIEFING):
            return self.in_scope(key, self.condition, value)
        if key == "exists" and value in (HOST, OWNER, BRIEFING):
            return value in self.targets
        if key == "is_same_value" and value == HOST:
            assert self.scope == "briefing_planet"
            return HOST in self.targets and self.briefing_host == self.host_number
        if key == "is_colony":
            assert self.scope == "planet"
            return value == "no"
        if key == "has_planet_flag":
            assert self.scope == "planet"
            return value in self.planet_flags
        if key == "has_deposit":
            assert self.scope == "planet"
            return value in self.deposits
        if key == "has_special_project":
            assert self.scope == "country"
            return value in self.projects
        if key in ("check_variable", "has_resource"):
            if key == "check_variable":
                assert self.scope == "country"
                current = self.variables.get(scalar(value, "which"), 0)
                field = "value"
            else:
                current = self.resources[scalar(value, "type")]
                field = "amount"
            for suffix, comparison in (("ge", operator.ge), ("le", operator.le),
                                       ("gt", operator.gt), ("lt", operator.lt)):
                expected = scalar(value, field + "_" + suffix)
                if expected is not None:
                    return comparison(current, float(expected))
            if key == "has_resource":
                return current == float(scalar(value, field))
        return super().term(entry)

    def execute_extra(self, entry):
        key, value = entry.key, entry.value
        if key in EFFECTS:
            arguments = {item.key: item.value for item in value} if isinstance(value, list) else {}
            self.execute(expand(EFFECTS[key], arguments))
        elif key in self.EXTERNAL_EFFECTS:
            self.external_requests.append(key)
        elif key == "change_variable":
            name = scalar(value, "which")
            delta = scalar(value, "value")
            amount = self.variables[delta] if delta in self.variables else float(delta)
            self.variables[name] = self.variables.get(name, 0) + amount
        elif key == "save_event_target_as" and "event_target:" + value == BRIEFING:
            assert self.scope == "planet"
            self.briefing_host = self.host_number
            self.targets.add(BRIEFING)
        elif key == "save_global_event_target_as":
            self.targets.add("event_target:" + value)
        elif key == "clear_global_event_target":
            self.targets.discard("event_target:" + value)
        elif key == "abort_special_project":
            # 只核对请求取消哪项现有项目；不模拟引擎项目与科研船调度。
            self.projects.discard(scalar(value, "type"))
        elif key in (HOST, OWNER):
            self.in_scope(key, self.execute, value)
        elif key == "remove_deposit":
            assert self.scope == "planet"
            self.deposits.remove(value)
            self.removed_deposits.append(value)
        elif key == "set_planet_flag":
            assert self.scope == "planet"
            self.planet_flags.add(value)
        elif key == "remove_planet_flag":
            assert self.scope == "planet"
            self.planet_flags.discard(value)
        else:
            super().execute_extra(entry)

    def effect(self, name):
        self.execute(EFFECTS[name])


def active_anchor():
    ledger = ExclusiveLedger()
    ledger.effect("aemusa_ms_exclusive_initialize")
    ledger.variables.update({
        PREFIX + "chapter_index": 12,
        PREFIX + "anchor_stage": 30,
        PREFIX + "anchor_result": 0,
        PREFIX + "anchor_pressure": 12,
        PREFIX + "anchor_analysis_ticks": 0,
    })
    ledger.flags.update({PREFIX + "chapter_11_completed", PREFIX + "anchor_projection_spawned"})
    return ledger


class Awp06CrisisStateTests(unittest.TestCase):
    def test_locate_stays_visible_and_rechecks_candidates_without_resetting_history(self):
        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.variables.update({PREFIX + "anchors_archived": 1, PREFIX + "anchor_losses": 1,
                                 PREFIX + "anchor_pressure": 5})
        ledger.flags.update(PREFIX + name for name in (
            "exclusive_laboratory_verified", "exclusive_public_response_ready"))
        ledger.external_conditions["aemusa_ms_has_anchor_candidate"] = False
        self.assertTrue(ledger.open("aemusa_exclusive.20"))
        option = ledger.option("aemusa_exclusive.20", "locate")
        self.assertTrue(ledger.condition(child(option, "trigger")))
        self.assertFalse(ledger.condition(child(option, "allow")))
        before = ledger.snapshot()
        ledger.choose("aemusa_exclusive.20", "locate")
        self.assertEqual(ledger.snapshot(), before)

        # 外部候选条件恢复后，重开页面即重查；不缓存失败或清空已有进度。
        ledger.external_conditions["aemusa_ms_has_anchor_candidate"] = True
        self.assertTrue(ledger.open("aemusa_exclusive.20"))
        self.assertTrue(ledger.condition(child(option, "trigger")))
        self.assertTrue(ledger.condition(child(option, "allow")))
        self.assertEqual(ledger.snapshot(), before)

        # 窗口打开后再次失去候选，旧选项也不能越过实际写入守卫。
        ledger.external_conditions["aemusa_ms_has_anchor_candidate"] = False
        ledger.choose("aemusa_exclusive.20", "locate")
        self.assertEqual(ledger.snapshot(), before)

    def test_unreachable_pre_warning_target_can_relocate_but_recovery_cannot(self):
        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.variables[PREFIX + "anchor_stage"] = 10
        ledger.flags.update(PREFIX + name for name in (
            "anchor_baseline_recorded", "exclusive_laboratory_verified",
            "exclusive_public_response_ready"))
        ledger.external_conditions["aemusa_ms_anchor_reachable"] = False
        ledger.open("aemusa_exclusive.20")
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_anchor_confirm")
        self.assertEqual(ledger.snapshot(), before)
        recovering = deepcopy(ledger)
        recovering.external_conditions["aemusa_ms_has_operational_flagship"] = False
        before = recovering.snapshot()
        recovering.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(recovering.snapshot(), before)
        warned = deepcopy(ledger)
        warned.variables[PREFIX + "anchor_stage"] = 20
        warned.flags.add(PREFIX + "anchor_warning_active")
        before = warned.snapshot()
        warned.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(warned.snapshot(), before)
        ledger.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 0)
        self.assertNotIn(PREFIX + "anchor_baseline_recorded", ledger.flags)
        self.assertIn(PREFIX + "exclusive_laboratory_verified", ledger.flags)
        self.assertIn(PREFIX + "exclusive_public_response_ready", ledger.flags)

    def test_preparation_actions_stay_visible_but_cannot_spend_missing_resources(self):
        for action, energy, minerals, pending in (
            ("laboratory", 150, 50, "exclusive_laboratory_pending"),
            ("response", 200, 150, "exclusive_public_response_pending"),
        ):
            with self.subTest(action=action):
                ledger = ExclusiveLedger()
                ledger.effect("aemusa_ms_exclusive_initialize")
                ledger.variables[PREFIX + "anchor_stage"] = 10
                option = ledger.option("aemusa_exclusive.20", action)
                ledger.resources = {"energy": energy - 1, "minerals": minerals}
                self.assertTrue(ledger.condition(child(option, "trigger")))
                self.assertFalse(ledger.condition(child(option, "allow")))
                before = ledger.snapshot()
                ledger.choose("aemusa_exclusive.20", action)
                self.assertEqual(ledger.snapshot(), before)
                ledger.resources["energy"] += 1
                self.assertTrue(ledger.condition(child(option, "allow")))
                ledger.choose("aemusa_exclusive.20", action)
                self.assertEqual(ledger.resources, {"energy": 0, "minerals": 0})
                self.assertIn(PREFIX + pending, ledger.flags)
                self.assertFalse(ledger.condition(child(option, "trigger")))
                before = ledger.snapshot()
                ledger.choose("aemusa_exclusive.20", action)
                self.assertEqual(ledger.snapshot(), before)

    def test_only_invalid_pre_warning_target_can_be_released_without_resetting_progress(self):
        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.variables[PREFIX + "anchor_stage"] = 10
        ledger.variables[PREFIX + "anchor_losses"] = 1
        ledger.flags.update(PREFIX + key for key in (
            "exclusive_laboratory_verified", "exclusive_public_response_pending",
            "loss_has_permanent_losses", "anchor_baseline_recorded",
        ))
        ledger.flags.add(PREFIX + "exclusive_public_response_timer")
        ledger.timers[PREFIX + "exclusive_public_response_timer"] = 12
        ledger.planet_flags.add("aemusa_ms_anchor_used")
        ledger.projects.add("AEMUSA_MS_ANCHOR_SURVEY")

        # 有效目标不能靠旧选项重选；公开预警后的失效目标也不能重置计时。
        ledger.open("aemusa_exclusive.20")
        before = ledger.snapshot()
        ledger.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(ledger.snapshot(), before)
        ledger.deposits.remove("d_minerals_2")
        warned = deepcopy(ledger)
        warned.variables[PREFIX + "anchor_stage"] = 20
        warned.flags.add(PREFIX + "anchor_warning_active")
        before = warned.snapshot()
        warned.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(warned.snapshot(), before)

        ledger.choose("aemusa_exclusive.20", "relocate")
        self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 0)
        self.assertNotIn(HOST, ledger.targets)
        self.assertNotIn("aemusa_ms_anchor_active", ledger.planet_flags)
        self.assertIn("aemusa_ms_anchor_used", ledger.planet_flags)
        self.assertNotIn("AEMUSA_MS_ANCHOR_SURVEY", ledger.projects)
        self.assertNotIn(PREFIX + "anchor_baseline_recorded", ledger.flags)
        self.assertIn(PREFIX + "exclusive_laboratory_verified", ledger.flags)
        self.assertIn(PREFIX + "exclusive_public_response_pending", ledger.flags)
        self.assertEqual(ledger.timers[PREFIX + "exclusive_public_response_timer"], 12)
        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)
        self.assertEqual(ledger.queue[-1], ("aemusa_exclusive.1", 0))

    def test_initialization_requires_current_authority_and_never_resets_history(self):
        blocked = ExclusiveLedger()
        blocked.flags.discard(PREFIX + "investigation_joint_response_authorized")
        before = blocked.snapshot()
        blocked.choose("aemusa_exclusive.10", "begin")
        self.assertEqual(blocked.snapshot(), before)

        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        self.assertIn(CRISIS + "exclusive_initialized", ledger.flags)
        self.assertIn(PREFIX + "flagship_commissioned", ledger.flags)
        self.assertIn(PREFIX + "baseline_authorized", ledger.flags)
        ledger.variables[PREFIX + "anchor_losses"] = 1
        ledger.flags.add(PREFIX + "loss_has_permanent_losses")
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.choose("aemusa_exclusive.10", "begin")
        self.assertEqual(ledger.snapshot(), before)
        self.assertEqual(ledger.external_requests.count("aemusa_ms_flagship_ensure_present"), 1)

    def test_battle_record_counts_only_once_and_not_before_projection(self):
        ledger = active_anchor()
        ledger.flags.discard(PREFIX + "anchor_projection_spawned")
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_anchor_record_battle")
        self.assertEqual(ledger.snapshot(), before)
        ledger.flags.add(PREFIX + "anchor_projection_spawned")
        ledger.effect("aemusa_ms_anchor_record_battle")
        self.assertEqual(ledger.variables[PREFIX + "projections_defeated"], 1)
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_anchor_record_battle")
        self.assertEqual(ledger.snapshot(), before)

    def test_destroy_removes_only_locked_deposit_once_and_failure_can_archive(self):
        ledger = active_anchor()
        ledger.effect("aemusa_ms_anchor_destroy_host")
        self.assertEqual(ledger.removed_deposits, ["d_minerals_2"])
        self.assertEqual(ledger.deposits, {"d_energy_5"})
        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)
        self.assertIn(PREFIX + "loss_has_permanent_losses", ledger.flags)
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_anchor_destroy_host")
        ledger.effect("aemusa_ms_anchor_liberate")
        self.assertEqual(ledger.snapshot(), before)
        self.assertEqual(ledger.variables[PREFIX + "anchors_liberated"], 0)

        # 提供外部行动完成事实；并不在 Python 中模拟战斗或勘查。
        ledger.effect("aemusa_ms_anchor_record_battle")
        ledger.flags.update(PREFIX + name for name in (
            "anchor_field_evidence", "anchor_stabilization_recorded", "anchor_stabilization_window",
        ))
        self.assertTrue(ledger.condition(TRIGGERS["aemusa_ms_anchor_analysis_ready"]))
        ledger.external_conditions["aemusa_ms_baseline_operational"] = False
        self.assertFalse(ledger.condition(TRIGGERS["aemusa_ms_anchor_analysis_ready"]))
        ledger.external_conditions["aemusa_ms_baseline_operational"] = True
        ledger.variables[PREFIX + "anchor_analysis_ticks"] = 3
        ledger.effect("aemusa_ms_anchor_archive")
        self.assertEqual(ledger.variables[PREFIX + "anchors_archived"], 1)
        self.assertIn(PREFIX + "anchor_1_destroyed", ledger.flags)
        self.assertNotIn(PREFIX + "anchor_1_liberated", ledger.flags)
        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_anchor_archive")
        self.assertEqual(ledger.snapshot(), before)

    def test_external_resource_change_is_not_claimed_as_new_crisis_loss(self):
        ledger = active_anchor()
        ledger.deposits.remove("d_minerals_2")
        ledger.variables[PREFIX + "anchor_losses"] = 1
        ledger.flags.add(PREFIX + "loss_has_permanent_losses")
        ledger.effect("aemusa_ms_anchor_destroy_host")
        self.assertEqual(ledger.removed_deposits, [])
        self.assertEqual(ledger.variables[PREFIX + "anchor_result"], 2)
        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)
        self.assertIn(PREFIX + "anchor_external_change_recorded", ledger.flags)

    def test_final_settlement_requires_both_counts_and_separate_future_action(self):
        ledger = active_anchor()
        ledger.variables.update({PREFIX + "chapter_index": 13, PREFIX + "anchor_stage": 40,
                                 PREFIX + "anchors_archived": 3, PREFIX + "projections_defeated": 3})
        ledger.flags.add(CRISIS + "weakness_verified")
        for absent in ("anchors_archived", "projections_defeated", "future"):
            with self.subTest(absent=absent):
                trial = deepcopy(ledger)
                trial.flags.add(PREFIX + "exclusive_future_reopened")
                if absent == "future":
                    trial.flags.discard(PREFIX + "exclusive_future_reopened")
                else:
                    trial.variables[PREFIX + absent] = 2
                before = trial.snapshot()
                trial.choose("aemusa_exclusive.60", "settle")
                self.assertEqual(trial.snapshot(), before)

        ledger.effect("aemusa_ms_exclusive_reopen_future")
        self.assertIn(PREFIX + "exclusive_future_reopened", ledger.flags)
        self.assertNotIn(CRISIS + "exclusive_completed", ledger.flags)
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_exclusive_reopen_future")
        self.assertEqual(ledger.snapshot(), before)
        ledger.effect("aemusa_ms_exclusive_settle")
        self.assertIn(CRISIS + "exclusive_completed", ledger.flags)
        self.assertEqual(ledger.variables[CRISIS + "exclusive_phase_index"], 60)
        self.assertEqual(ledger.variables[PREFIX + "chapter_index"], 13)
        before = ledger.snapshot()
        ledger.effect("aemusa_ms_exclusive_settle")
        self.assertEqual(ledger.snapshot(), before)

        ledger.choose("aemusa_exclusive.80", "record")
        self.assertEqual(ledger.variables[PREFIX + "chapter_index"], 14)
        self.assertIn(PREFIX + "chapter_13_completed", ledger.flags)
        self.assertNotIn(PREFIX + "chapter_14_completed", ledger.flags)
        self.assertNotIn("aemusa_ms_decision_player_authorized", ledger.flags)
        self.assertNotIn("aemusa_ms_decision_aemusa_accepted", ledger.flags)
        self.assertNotIn(PREFIX + "final_gate_level_30_met", ledger.flags)


class LinkedCoreAnchorTests(unittest.TestCase):
    @staticmethod
    def confirmed(archived=1, losses=0):
        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.variables.update({PREFIX + "anchor_stage": 10, PREFIX + "anchor_result": 0,
                                 PREFIX + "anchor_pressure": 0, PREFIX + "anchors_archived": archived,
                                 PREFIX + "anchor_losses": losses})
        ledger.flags.update(PREFIX + name for name in (
            "anchor_baseline_recorded", "exclusive_laboratory_verified", "exclusive_public_response_ready",
        ))
        ledger.open("aemusa_exclusive.20")
        ledger.choose("aemusa_exclusive.20", "confirm")
        ledger.execute(child(EVENTS["aemusa_exclusive.1"], "immediate"))
        return ledger

    @staticmethod
    def combat(ledger):
        # 成锚生成舰队由引擎负责。夹具提供已生成事实，随后执行实际月检及战果接口。
        ledger.variables[PREFIX + "anchor_stage"] = 30
        ledger.flags.add(PREFIX + "anchor_projection_spawned")
        ledger.execute(child(EVENTS["aemusa_exclusive.1"], "immediate"))

    def test_confirmation_binds_only_future_core_nodes_and_copies_real_losses_once(self):
        for archived, losses in ((0, 0), (1, 0), (1, 1), (2, 2)):
            with self.subTest(archived=archived, losses=losses):
                ledger = self.confirmed(archived, losses)
                self.assertEqual(PREFIX + "anchor_linked" in ledger.flags, archived > 0)
                self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], losses)
                self.assertIn(BRIEFING, ledger.targets)  # 窗口目标现覆盖首节点；关联资格仍由前一条断言核对。
                self.assertEqual(ledger.timers[PREFIX + "anchor_warning_active"], 90)
                ledger.elapse(20)
                again = deepcopy(ledger)
                before = again.snapshot()
                again.choose("aemusa_exclusive.20", "confirm")
                self.assertEqual(again.snapshot(), before)
                self.assertEqual(again.timers[PREFIX + "anchor_warning_active"], 70)

        old = active_anchor()
        old.variables.update({PREFIX + "anchors_archived": 2, PREFIX + "anchor_losses": 1,
                              PREFIX + "anchor_pressure": 5})
        old.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(old.variables[PREFIX + "anchor_pressure"], 6)
        self.assertNotIn(PREFIX + "anchor_linked", old.flags)
        self.assertNotIn(("aemusa_exclusive.32", 0), old.queue)

    def test_stale_briefing_missing_resources_and_hub_shutdown_cannot_consume(self):
        for event in ("aemusa_exclusive.25", "aemusa_exclusive.30"):
            initial = self.confirmed()
            if event.endswith(".30"):
                self.combat(initial)
            for block in ("old_host", "missing_target", "energy", "minerals", "hub", "battle", "settled"):
                with self.subTest(event=event, block=block):
                    ledger = deepcopy(initial)
                    if block == "old_host":
                        ledger.host_number += 1
                    elif block == "missing_target":
                        ledger.targets.remove(BRIEFING)
                    elif block in ("energy", "minerals"):
                        ledger.resources[block] = 299 if block == "energy" else 149
                    elif block == "hub":
                        ledger.external_conditions["aemusa_ms_baseline_operational"] = False
                    elif block == "battle":
                        ledger.flags.add(PREFIX + "anchor_battle_won")
                    else:
                        ledger.variables[PREFIX + "anchor_result"] = 2
                    self.assertFalse(ledger.condition(child(ledger.option(event, "isolate"), "allow")))
                    before = ledger.snapshot()
                    ledger.choose(event, "isolate")
                    self.assertEqual(ledger.snapshot(), before)

    def test_next_node_resets_local_response_and_preserves_costs_and_actual_losses(self):
        ledger = self.confirmed(archived=1, losses=1)
        ledger.choose("aemusa_exclusive.25", "isolate")
        ledger.flags.add(PREFIX + "anchor_pressure_warning_sent")
        ledger.variables.update({PREFIX + "anchor_pressure": 9, PREFIX + "anchor_stage": 0,
                                 PREFIX + "anchors_archived": 2, PREFIX + "anchor_isolation_ticks": 2})
        # 提供星系搜索已找到下一个真实宿主的结果，执行选中后与预警确认的源码。
        old_briefing_host = ledger.briefing_host
        ledger.host_number += 1
        ledger.effect("aemusa_ms_anchor_select")
        self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 10)
        for flag in ("anchor_linked", "anchor_isolation_ordered", "anchor_pressure_warning_sent"):
            self.assertNotIn(PREFIX + flag, ledger.flags)
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 0)
        ledger.flags.add(PREFIX + "anchor_baseline_recorded")
        ledger.open("aemusa_exclusive.20")
        ledger.choose("aemusa_exclusive.20", "confirm")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 1)
        self.assertEqual(ledger.variables[PREFIX + "anchor_isolation_ticks"], 0)
        ledger.briefing_host = old_briefing_host  # 重新切回旧隔离窗口保存的上下文。
        before = ledger.snapshot()
        ledger.choose("aemusa_exclusive.25", "isolate")
        self.assertEqual(ledger.snapshot(), before)
        ledger.execute(child(EVENTS["aemusa_exclusive.1"], "immediate"))
        ledger.choose("aemusa_exclusive.25", "isolate")
        self.assertEqual(ledger.resources, {"energy": 400, "minerals": 700})
        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)

    def test_warning_isolation_charges_once_and_uses_only_operating_months(self):
        for identified in (False, True):
            with self.subTest(identified=identified):
                ledger = self.confirmed()
                ledger.external_conditions["artifact_crisis_intelligence_identified"] = identified
                ledger.choose("aemusa_exclusive.25", "isolate")
                self.assertEqual(ledger.resources, {"energy": 700, "minerals": 850})
                self.assertEqual(ledger.variables[PREFIX + "anchor_isolation_ticks"], int(identified))
                interrupted = deepcopy(ledger)
                interrupted.external_conditions["aemusa_ms_baseline_operational"] = False
                interrupted.effect("aemusa_ms_exclusive_monthly_update")
                self.assertEqual(interrupted.variables[PREFIX + "anchor_isolation_ticks"], int(identified))
                before = interrupted.snapshot()
                interrupted.choose("aemusa_exclusive.25", "isolate")
                self.assertEqual(interrupted.snapshot(), before)
                interrupted.external_conditions["aemusa_ms_baseline_operational"] = True
                for _ in range(2 - int(identified)):
                    interrupted.effect("aemusa_ms_exclusive_monthly_update")
                self.assertEqual(interrupted.variables[PREFIX + "anchor_isolation_ticks"], 2)
                self.combat(interrupted)
                interrupted.effect("aemusa_ms_exclusive_monthly_update")
                self.assertEqual(interrupted.variables[PREFIX + "anchor_pressure"], 1)
                self.assertEqual(interrupted.variables[PREFIX + "anchor_isolation_ticks"], 2)
                self.assertNotIn(PREFIX + "anchor_battle_won", interrupted.flags)
                self.assertEqual(interrupted.variables[PREFIX + "projections_defeated"], 0)

    def test_briefing_reports_current_isolation_state_and_settled_result(self):
        definition = read_crisis_script("mod/common/scripted_loc/aemusa_exclusive_anchor_loc.txt")[0].value
        self.assertEqual(scalar(definition, "random"), "no")
        ledger = self.confirmed()

        def status():
            for entry in definition:
                if entry.key == "text" and ledger.condition(child(entry.value, "trigger")):
                    return scalar(entry.value, "localization_key")
            return scalar(definition, "default")

        self.assertEqual(status(), "aemusa_exclusive_link_open")
        ledger.choose("aemusa_exclusive.25", "isolate")
        self.assertEqual(status(), "aemusa_exclusive_link_ordered")
        # 本地化只显示委托账本；真实停运不会撤销委托，是否推进仍由月检判断。
        ledger.external_conditions["aemusa_ms_baseline_operational"] = False
        self.assertEqual(status(), "aemusa_exclusive_link_ordered")
        ledger.external_conditions["aemusa_ms_baseline_operational"] = True
        for _ in range(2):
            ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(status(), "aemusa_exclusive_link_isolated")
        self.combat(ledger)
        ledger.effect("aemusa_ms_anchor_record_battle")
        self.assertEqual(status(), "aemusa_exclusive_link_defeated")
        for result, label in enumerate(("linked", "liberated", "lost")):
            ledger.variables[PREFIX + "anchor_result"] = result
            descriptions = [scalar(item.value, "text") for item in EVENTS["aemusa_exclusive.30"]
                            if item.key == "desc" and ledger.condition(child(item.value, "trigger"))]
            self.assertEqual(descriptions, ["aemusa_exclusive.30." + label + "_desc"])

    def test_local_window_fleet_victory_and_wartime_isolation_change_different_pressure(self):
        ledger = self.confirmed()
        self.combat(ledger)
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 2)
        ledger.effect("aemusa_ms_anchor_stabilize")
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 2)
        ledger.external_conditions["aemusa_ms_flagship_at_current_anchor"] = False
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 4)
        ledger.choose("aemusa_exclusive.30", "isolate")
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 6)
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 7)
        self.assertFalse(ledger.condition(TRIGGERS["aemusa_ms_anchor_can_engineer"]))

        battle = self.confirmed()
        self.combat(battle)
        battle.effect("aemusa_ms_anchor_record_battle")
        battle.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(battle.variables[PREFIX + "anchor_pressure"], 1)
        self.assertEqual(battle.variables[PREFIX + "projections_defeated"], 1)
        self.assertNotIn(PREFIX + "anchor_field_evidence", battle.flags)

    @staticmethod
    def target_action_ready(page, action, result=0):
        ledger = ExclusiveLedger() if page == 20 else active_anchor()
        if page == 20:
            ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.variables.update({PREFIX + "anchor_stage": 10 if page == 20 else 30,
                                 PREFIX + "anchor_result": result,
                                 PREFIX + "anchor_pressure": 3,
                                 PREFIX + "anchor_analysis_ticks": 3})
        ledger.flags.update(PREFIX + k for k in (
            "anchor_baseline_recorded", "exclusive_laboratory_verified", "exclusive_public_response_ready",
            "anchor_battle_won", "anchor_field_evidence", "anchor_stabilization_recorded",
            "anchor_stabilization_window", "anchor_engineering_completed"))
        if action == "survey": ledger.flags.discard(PREFIX + "anchor_baseline_recorded")
        elif action == "field": ledger.flags.discard(PREFIX + "anchor_field_evidence")
        elif action == "engineer": ledger.flags.discard(PREFIX + "anchor_engineering_completed")
        elif action == "relocate": ledger.external_conditions["aemusa_ms_anchor_reachable"] = False
        if result == 2:
            ledger.deposits.clear()
            ledger.variables[PREFIX + "anchor_losses"] = 1
        ledger.open(f"aemusa_exclusive.{page}")
        return ledger

    def test_remaining_target_actions_reject_other_node_and_reopen_recovers(self):
        cases = [(20, "relocate", 0), (20, "survey", 0), (20, "confirm", 0),
                 (30, "field", 0), (30, "engineer", 0), (30, "liberate", 0),
                 (30, "archive", 1), (30, "archive", 2)]
        for page, action, result in cases:
            with self.subTest(page=page, action=action, result=result):
                ledger = self.target_action_ready(page, action, result)
                event = f"aemusa_exclusive.{page}"
                option = ledger.option(event, action)
                self.assertTrue(ledger.condition(child(option, "trigger")))
                self.assertTrue(ledger.condition(child(option, "allow")))
                ledger.host_number += 1
                for missing in (False, True):
                    if missing: ledger.targets.discard(BRIEFING)
                    self.assertFalse(ledger.condition(child(option, "allow")))
                    before = ledger.snapshot()
                    ledger.execute(child(option, "hidden_effect"))
                    self.assertEqual(ledger.snapshot(), before)
                ledger.open(event)
                self.assertTrue(ledger.condition(child(option, "allow")))
                self.assertEqual(ledger.briefing_host, ledger.host_number)
                if action in ("survey", "field", "engineer"):
                    # 原生项目创建不在此夹具模拟；其主体与原代码的结构比较由本轮只读核对覆盖。
                    continue
                ledger.choose(event, action)
                if action == "relocate":
                    self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 0)
                elif action == "confirm":
                    self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 20)
                    self.assertEqual(ledger.timers[PREFIX + "anchor_warning_active"], 90)
                elif action == "liberate":
                    self.assertEqual(ledger.variables[PREFIX + "anchor_result"], 1)
                    self.assertEqual(ledger.variables[PREFIX + "anchors_liberated"], 1)
                else:
                    self.assertEqual(ledger.variables[PREFIX + "anchor_stage"], 40)
                    self.assertEqual(ledger.variables[PREFIX + "anchors_archived"], 1)
                    if result == 2:
                        self.assertEqual(ledger.variables[PREFIX + "anchor_losses"], 1)

    def test_initial_locate_and_country_preparation_do_not_need_window_target(self):
        ledger = ExclusiveLedger()
        ledger.effect("aemusa_ms_exclusive_initialize")
        ledger.targets.discard(HOST)
        ledger.targets.discard(BRIEFING)
        ledger.open("aemusa_exclusive.20")
        for action in ("locate", "laboratory", "response"):
            option = ledger.option("aemusa_exclusive.20", action)
            self.assertTrue(ledger.condition(child(option, "trigger")), action)
            self.assertTrue(ledger.condition(child(option, "allow")), action)
        # 同目标旧窗口仍须满足原阶段条件，绑定一致不等于允许跳步。
        for page, action, result in ((20, "confirm", 0), (30, "liberate", 0), (30, "archive", 1)):
            ledger = self.target_action_ready(page, action, result)
            option = ledger.option(f"aemusa_exclusive.{page}", action)
            ledger.variables[PREFIX + "anchor_stage"] = 20 if page == 20 else 40
            self.assertFalse(ledger.condition(child(option, "trigger")))
            before = ledger.snapshot()
            ledger.execute(child(option, "hidden_effect"))
            self.assertEqual(ledger.snapshot(), before)

    def test_stabilization_window_rejects_other_node_and_legacy_missing_snapshot(self):
        for archived in (0, 1):
            for result in (0, 2):
                with self.subTest(archived=archived, result=result):
                    ledger = self.confirmed(archived=archived, losses=0)
                    self.combat(ledger)
                    ledger.variables[PREFIX + "anchor_result"] = result
                    if result == 2:
                        ledger.deposits.clear()
                    self.assertTrue(ledger.open("aemusa_exclusive.30"))
                    self.assertEqual(ledger.briefing_host, ledger.host_number)
                    old_option = ledger.option("aemusa_exclusive.30", "stabilize")
                    ledger.host_number += 1
                    self.assertFalse(ledger.condition(child(old_option, "allow")))
                    before = ledger.snapshot()
                    ledger.execute(child(old_option, "hidden_effect"))  # 旧窗口即使提交也不能替新节点付款。
                    self.assertEqual(ledger.snapshot(), before)
                    ledger.targets.discard(BRIEFING)
                    before = ledger.snapshot()
                    ledger.execute(child(old_option, "hidden_effect"))
                    self.assertEqual(ledger.snapshot(), before)
                    self.assertTrue(ledger.open("aemusa_exclusive.30"))
                    self.assertEqual(ledger.briefing_host, ledger.host_number)
                    self.assertTrue(ledger.condition(child(old_option, "allow")))
                    resources, pressure = dict(ledger.resources), ledger.variables[PREFIX + "anchor_pressure"]
                    ledger.choose("aemusa_exclusive.30", "stabilize")
                    self.assertEqual(ledger.resources["energy"], resources["energy"] - 200)
                    self.assertEqual(ledger.resources["minerals"], resources["minerals"] - 100)
                    self.assertEqual(ledger.timers[PREFIX + "anchor_stabilization_window"], 180)
                    self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], pressure)
                    self.assertEqual(ledger.variables[PREFIX + "anchor_result"], result)
        # 原节点选择禁止重新使用已有宿主，所以物理目标身份足以区分各次合法节点。
        used_guard = next(e for e in TRIGGERS["aemusa_ms_anchor_host_eligible"]
                          if e.key == "NOT" and any(v.key == "has_planet_flag" and v.value == "aemusa_ms_anchor_used" for v in e.value))
        ledger.planet_flags.add("aemusa_ms_anchor_used")
        self.assertFalse(ledger.in_scope(HOST, ledger.condition, [used_guard]))

    def test_first_node_warning_uses_same_threshold_without_link_pressure(self):
        ledger = self.confirmed(archived=0, losses=0)
        self.combat(ledger)
        ledger.variables[PREFIX + "anchor_pressure"] = 6
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 7)
        self.assertNotIn(("aemusa_exclusive.32", 0), ledger.queue)
        ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 8)
        self.assertEqual(ledger.queue.count(("aemusa_exclusive.32", 0)), 1)
        self.assertTrue(ledger.condition(child(EVENTS["aemusa_exclusive.32"], "trigger")))
        self.assertNotIn(PREFIX + "anchor_linked", ledger.flags)
        descs = [scalar(e.value, "text") for e in EVENTS["aemusa_exclusive.32"]
                 if e.key == "desc" and ledger.condition(child(e.value, "trigger"))]
        self.assertEqual(descs, ["aemusa_exclusive.32.unlinked_desc"])
        restored = deepcopy(ledger)  # 仅复制账本，不声称真实引擎读档。
        for _ in range(6):
            restored.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(restored.queue.count(("aemusa_exclusive.32", 0)), 1)
        self.assertEqual(restored.queue.count(("aemusa_exclusive.35", 0)), 1)
        self.assertEqual(restored.variables[PREFIX + "anchor_pressure"], 12)
        self.assertEqual(restored.variables[PREFIX + "anchor_result"], 2)
        self.assertEqual(restored.variables[PREFIX + "anchor_losses"], 1)
        self.assertEqual(restored.removed_deposits, ["d_minerals_2"])
        self.assertFalse(restored.condition(child(EVENTS["aemusa_exclusive.32"], "trigger")))
        # 老档若已直接到达失控门槛，应走失控通知，不再追加过期的危险区间告警。
        terminal = self.confirmed(archived=0, losses=0)
        self.combat(terminal)
        terminal.variables[PREFIX + "anchor_pressure"] = 11
        terminal.effect("aemusa_ms_exclusive_monthly_update")
        self.assertNotIn(("aemusa_exclusive.32", 0), terminal.queue)
        self.assertEqual(terminal.queue.count(("aemusa_exclusive.35", 0)), 1)

    def test_pressure_warning_and_actual_loss_remain_single_through_reload(self):
        ledger = self.confirmed(archived=1, losses=1)
        self.combat(ledger)
        for _ in range(4):
            ledger.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(ledger.variables[PREFIX + "anchor_pressure"], 9)
        self.assertEqual(ledger.queue.count(("aemusa_exclusive.32", 0)), 1)
        self.assertEqual(ledger.removed_deposits, [])
        restored = deepcopy(ledger)
        for _ in range(5):
            restored.effect("aemusa_ms_exclusive_monthly_update")
        self.assertEqual(restored.queue.count(("aemusa_exclusive.32", 0)), 1)
        self.assertEqual(restored.queue.count(("aemusa_exclusive.35", 0)), 1)
        self.assertEqual(restored.variables[PREFIX + "anchor_pressure"], 12)
        self.assertEqual(restored.removed_deposits, ["d_minerals_2"])
        self.assertEqual(restored.variables[PREFIX + "anchor_losses"], 2)
        self.assertEqual(restored.variables[PREFIX + "projections_defeated"], 0)


if __name__ == "__main__":
    unittest.main()
