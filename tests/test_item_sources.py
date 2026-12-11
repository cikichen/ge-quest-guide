import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('item_sources', ROOT / 'scripts/extract_item_sources.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ItemSourceTests(unittest.TestCase):
    def test_explicit_relationships_do_not_turn_materials_or_requirements_into_rewards(self):
        records = [dict(kind='item', id=i, code=code, name=name, key=code, table='datatable_item.ies')
                   for i, code, name in [(1, 'potion', '药水'), (2, 'box', '礼包'), (3, 'recipe', '卷轴'),
                                         (4, 'sword', '剑'), (5, 'ore', '矿石')]]
        records += [dict(kind='mission', id=1, code='mission', name='副本', key='mission', table='datatable_missionlist.ies',
                         fields=dict(DropItem='potion', Item_Enter='ore', Rulletlist='UNKNOWN_SERVER_POOL'))]
        recipe = dict(_row_id=1, Recipe=3, Target=4, **{f'Stuff{n}Num': 0 for n in range(1, 8)})
        recipe.update(Stuff1=5, Stuff1Num=2)
        bundle = dict(_row_id=999, itemID=2, **{f'Count{n}': 0 for n in range(1, 11)})
        bundle.update(itemID1=1, Count1=3)
        tables = {'datatable_itemmake.ies': [recipe], 'datatable_itembundle.ies': [bundle],
                  'datatable_questcheckup.ies': [dict(_row_id=1, QuestName='Quest_1', DropItemCount1=1, DropItem1='ore', DropMonster1='monster')],
                  'datatable_shop.ies': [dict(_row_id=1, GroupName='FESO_ITEMSHOP', ItemID=1)]}
        result = MODULE.extract(dict(records=records), tables, {})
        self.assertEqual({r['type'] for r in result['potion']}, {'mission', 'bundle', 'shop'})
        self.assertEqual(result['sword'][0]['type'], 'craft')
        self.assertEqual(result['sword'][0]['target'], 'recipe')
        self.assertIn('矿石 × 2', result['sword'][0]['detail'])
        self.assertEqual([r['type'] for r in result['ore']], ['quest-drop'])
        self.assertIn('server=steam&q=Quest_1', result['ore'][0]['url'])
        self.assertNotIn('box', result)
        self.assertNotIn('recipe', result)

    def test_conflicting_id_and_code_do_not_create_a_wrong_drop_source(self):
        records = [dict(kind='item', id=1, code='potion', name='药水', key='potion', table='datatable_item.ies')]
        monster = dict(_row_id=1, Name='怪物', Drop1ID=1, Drop1Name='different_item', Drop1Per=100)
        conflicts = []
        result = MODULE.extract(dict(records=records), {'datatable_monster.ies': [monster]}, {}, conflicts)
        self.assertFalse(result)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]['current_code'], 'potion')


if __name__ == '__main__':
    unittest.main()
