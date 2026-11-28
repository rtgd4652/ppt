"""止损清单与旧窗口互斥；原生窗口在场由夹具提供，不模拟真实UI或日期经过。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
from check_mod import parse, scalar

ROOT = engineering.ROOT
EVENTS = {scalar(e.value, 'id'): e.value for e in parse(
    (ROOT/'mod/events/artifact_engineering_events.txt').read_text(encoding='utf-8'))
    if e.key == 'country_event'}


def child(entries, name):
    return next((e.value for e in entries if e.key == name and isinstance(e.value, list)), [])


def button(event, name):
    return next(e.value for e in EVENTS[event] if e.key == 'option' and scalar(e.value, 'name') == name)


def saved(x):
    return deepcopy((x.flags, x.variables, x.resources, x.leaders))


def open_review(x):
    x.execute(child(button('artifact_engineering.10', 'artifact_engineering.stop'), 'hidden_effect'))
    assert x.events[-1] == 'artifact_engineering.70'
    x.active_events.add('artifact_engineering.70')


class StopReviewTests(unittest.TestCase):
    def test_open_duplicate_open_and_cancel_do_not_stop_or_pay(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li_an')
        before = saved(x)
        open_review(x)
        self.assertEqual(saved(x), before)
        self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_stop_review_available']))
        x.execute(child(button('artifact_engineering.10', 'artifact_engineering.stop'), 'hidden_effect'))
        self.assertEqual(x.events[-1], 'artifact_engineering.10')
        self.assertEqual(x.events.count('artifact_engineering.70'), 1)
        x.active_events.clear()  # 原生窗口关闭后不再处于活动事件集合。
        x.execute(child(button('artifact_engineering.70', 'artifact_engineering.stop_cancel'), 'hidden_effect'))
        self.assertEqual(saved(x), before)

    def test_confirm_uses_original_no_refund_abort_exactly_once(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li_an')
        x.month()
        progress, paid = x.variables['ae_eng_progress'], dict(x.resources)
        open_review(x)
        x.active_events.clear()
        confirm = child(button('artifact_engineering.70', 'artifact_engineering.stop_confirm'), 'hidden_effect')
        x.execute(confirm)
        self.assertEqual(x.resources, paid)
        self.assertEqual(x.variables['ae_eng_last_progress'], progress)
        self.assertEqual(x.variables['ae_eng_failed_count'], 1)
        self.assertIn('ae_eng_cooldown', x.flags)
        self.assertFalse({'ae_eng_active', 'ae_eng_an_committed', 'ae_eng_li_committed'} & x.flags)
        after = saved(x)
        x.execute(confirm)
        self.assertEqual(saved(x), after)

    def test_old_open_window_blocks_all_new_orders_even_after_previous_abort_and_cooldown(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li')
        open_review(x)
        x.effect('artifact_engineering_abort')  # 外部现场失效可走原中止，而旧窗口仍在。
        x.flags.discard('ae_eng_cooldown')  # 夹具明确提供90日已过，不在这里伪造时间验收。
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_idle']))
        self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        before = saved(x)
        for scheme in ('an', 'li', 'an_li', 'li_an', 'li_yanhua'):
            x.effect('artifact_engineering_start_' + scheme)
        self.assertEqual(saved(x), before)
        self.assertFalse(x.condition(child(button('artifact_engineering.70', 'artifact_engineering.stop_confirm'), 'allow')))
        x.active_events.clear()  # 旧确认已被关闭，不能再通过其UI提交；此后才放行新工单。
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        x.effect('artifact_engineering_start_an')
        self.assertIn('ae_eng_active', x.flags)
        self.assertEqual(x.resources['energy'], before[2]['energy'] - 500)

    def test_completion_while_review_open_cannot_be_turned_into_abort(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_an')
        open_review(x)
        x.finish()
        before = saved(x)
        self.assertFalse(x.condition(child(button('artifact_engineering.70', 'artifact_engineering.stop_confirm'), 'allow')))
        x.active_events.clear()
        x.execute(child(button('artifact_engineering.70', 'artifact_engineering.stop_confirm'), 'hidden_effect'))
        self.assertEqual(saved(x), before)
        self.assertIn('ae_eng_ready', x.flags)
        self.assertNotIn('ae_eng_cooldown', x.flags)


if __name__ == '__main__':
    unittest.main()
