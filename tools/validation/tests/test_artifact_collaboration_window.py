"""旧协作页不得跨工单操作；原生窗口状态由夹具提供，不模拟真实窗口或时间。"""
from copy import deepcopy
import unittest

import test_artifact_engineering_state as engineering
import test_artifact_engineering_preparation as preparation


def saved(x):
    return deepcopy((x.flags, x.variables, x.resources, x.leaders, x.targets))


class CollaborationWindowTests(unittest.TestCase):
    def test_current_project_can_collaborate_and_work_while_its_page_is_open(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li')
        x.active_events.add('artifact_engineering.40')
        paid = dict(x.resources)
        x.effect('artifact_engineering_join_an')
        self.assertIn('ae_eng_an_committed', x.flags)
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_work_ready']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_active')
        x.month()
        self.assertEqual(x.variables['ae_eng_progress'], 22)
        x.effect('artifact_engineering_withdraw_an')
        self.assertNotIn('ae_eng_an_committed', x.flags)
        self.assertEqual(x.resources, paid)

    def test_stale_collaboration_blocks_new_orders_until_close_then_new_work_is_normal(self):
        x = engineering.Ledger()
        x.effect('artifact_engineering_start_li')
        x.month()
        x.active_events.add('artifact_engineering.40')
        x.effect('artifact_engineering_abort')
        # 外部夹具提供90日已过，同时28日月检锁也已过去；不会伪造游戏时间证据。
        x.flags.difference_update({'ae_eng_cooldown', 'ae_eng_month_checked'})
        x.capital = deepcopy(x.capital)
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_idle']))
        self.assertFalse(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_collaboration_window')
        before = saved(x)
        for scheme in ('an', 'li', 'an_li', 'li_an', 'li_yanhua'):
            x.effect('artifact_engineering_start_' + scheme)
        for action in ('join_an', 'join_li', 'join_yanhua', 'withdraw_an', 'withdraw_li',
                       'withdraw_yanhua', 'takeover_an', 'takeover_li'):
            x.effect('artifact_engineering_' + action)
        self.assertEqual(saved(x), before)
        x.active_events.clear()  # 关闭旧页后，该旧UI不能再提交；新的开工与协作仍走原流程。
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_can_start')
        x.effect('artifact_engineering_start_li')
        self.assertEqual(x.resources['energy'], before[2]['energy'] - 500)
        self.assertIs(x.targets['ae_eng_target'], x.capital)
        x.active_events.add('artifact_engineering.40')
        x.effect('artifact_engineering_join_an')
        x.month()
        self.assertEqual(x.variables['ae_eng_progress'], 22)

    def test_readonly_preparation_and_location_pages_do_not_block_start(self):
        x = engineering.Ledger()
        x.active_events.update({'artifact_engineering.50', 'artifact_engineering.60'})
        self.assertTrue(x.condition(engineering.TRIGGERS['artifact_engineering_start_available']))
        self.assertEqual(preparation.reason(x), 'artifact_engineering.prep_can_start')
        x.effect('artifact_engineering_start_an')
        self.assertIn('ae_eng_active', x.flags)
        self.assertEqual(x.resources['energy'], 9500)


if __name__ == '__main__':
    unittest.main()
