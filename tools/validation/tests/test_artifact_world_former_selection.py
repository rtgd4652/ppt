"""复用现有造境账本，核对定向大陆入口不会消费别处平台或失效旧窗口。"""
from copy import deepcopy
import unittest

import test_aemusa_world_former_climates as climate
from check_mod import scalar

shared, child = climate.shared, climate.child
DECISION = shared.load('mod/common/decisions/artifact_postcrisis_world_former_decisions.txt')[
    'decision_artifact_select_world_former']
EVENT = shared.calibration.events('mod/events/artifact_postcrisis_world_former_events.txt')[
    'artifact_world_former.1']


def public_world():
    world = climate.World(None)
    world.histories = {}
    world.a['techs'].difference_update({climate.personal.TECH, climate.TECH})
    return world


def quote(world, target):
    world.native_from = world.a
    world.local = {}
    if not world.condition(child(DECISION, 'potential'), [target]):
        return None
    world.execute(child(DECISION, 'effect'), [target])
    event, actor, targets = world.issued.pop()
    assert event == 'artifact_world_former.1'
    assert world.condition(child(EVENT, 'trigger'), [actor])
    return actor, targets


def choose(world, quoted, option='confirm'):
    actor, world.local = quoted
    button = next(e.value for e in EVENT if e.key == 'option'
                  and scalar(e.value, 'name') == 'apm.selected.' + option)
    if not world.condition(child(button, 'allow', []), [actor]):
        return False
    world.execute(child(button, 'hidden_effect', []), [actor])
    return True


class SelectedWorldFormerTests(unittest.TestCase):
    def test_public_quote_is_free_cancelable_and_binds_second_planet(self):
        world = public_world()
        second, platform = world.add_second_platform()
        before = deepcopy(world.a['resources'])
        selected = quote(world, second)
        self.assertIsNotNone(selected)
        self.assertIs(selected[1]['apm_selected_planet'], second)
        self.assertIs(selected[1]['apm_selected_platform'], platform)
        self.assertTrue(choose(world, selected, 'close'))
        self.assertEqual(second['pc'], 'pc_barren')
        self.assertEqual(world.a['resources'], before)
        self.assertTrue(choose(world, quote(world, second)))
        self.assertEqual(second['pc'], 'pc_continental')
        self.assertEqual(second['deposits'], {'d_rushing_waterfalls', 'd_rich_mountain', 'd_fertile_lands'})
        self.assertEqual(world.target['pc'], 'pc_barren')
        self.assertEqual(world.a['resources'], before)
        self.assertFalse(choose(world, selected))

    def test_occupation_transfer_replacement_and_lost_knowledge_invalidate_original_quote(self):
        for change in ('occupation', 'transfer', 'replacement', 'knowledge'):
            with self.subTest(change=change):
                world = public_world()
                second, _ = world.add_second_platform()
                selected = quote(world, world.target)
                if change == 'occupation':
                    world.systems['T']['starbase']['controller'] = world.countries['B']
                elif change == 'transfer':
                    world.mega['owner'] = world.countries['B']
                elif change == 'replacement':
                    world.megas[0] = dict(world.mega, flags=set())
                else:
                    world.a['techs'].remove(shared.TECH)
                self.assertFalse(choose(world, selected))
                world.execute(shared.EFFECTS['artifact_postcrisis_world_former_activate_selected'], [world.a])
                self.assertEqual((world.target['pc'], second['pc']), ('pc_barren', 'pc_barren'))
                self.assertEqual(world.mega['flags'], set())

    def test_legacy_edict_and_selected_entry_share_one_use_and_preview_is_guarded(self):
        world = public_world()
        selection = child(child(child(child(child(DECISION, 'effect'), 'hidden_effect'), 'if'),
                                'from'), 'random_owned_megastructure')
        self.assertFalse(world.condition(child(selection, 'limit'), [world.target, world.a, world.mega]))
        selected = quote(world, world.target)
        self.assertTrue(world.use())
        def receipts():
            return deepcopy((world.target['pc'], world.target['flags'], world.target['deposits'],
                             world.mega['flags'], world.a['resources']))
        before = receipts()
        self.assertFalse(choose(world, selected))
        self.assertEqual(receipts(), before)


if __name__ == '__main__':
    unittest.main()
