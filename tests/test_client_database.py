import collections
import gzip
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('client_database', ROOT / 'scripts/build_client_database.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ClientDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(gzip.decompress((ROOT / 'data/client-database/steam.json.gz').read_bytes()))
        cls.records = cls.data['records']
        cls.outputs = MODULE.build(cls.data)
        cls.index = json.loads(cls.outputs['assets/client-database/index.json'])

    def test_snapshot_coverage_and_generated_records(self):
        self.assertEqual(collections.Counter(r['kind'] for r in self.records), self.data['counts'])
        self.assertEqual(len(self.index), len(self.records))
        self.assertFalse(self.data['missing_dictionary_ids'])
        self.assertEqual(len(self.data['sources']), 8)
        self.assertTrue(self.data['information_center_ui_sources'])
        self.assertFalse(any('<$>' in item['s'] or '\ufffd' in item['s'] for item in self.index))
        self.assertEqual(sum(t['rows'] for t in self.data['tables'] if t['table'] != 'datatable_npclist.ies'), len(self.records))

    def test_regional_item_is_separate_and_preferred_in_search(self):
        candidates = [r for r in self.records if r['kind'] == 'item' and r['code'] == 'HealingAmpul']
        self.assertEqual(len(candidates), 2)
        indexed = [i for i in self.index if 'HealingAmpul ID 20000' in i['s']]
        self.assertEqual(len(indexed), 2)
        self.assertEqual(sum(i['v'] for i in indexed), 1)
        self.assertIn('steam-steam-', next(i for i in indexed if i['v'])['u'])

    def test_every_search_destination_and_generated_internal_link_exists(self):
        id_cache = {}
        for name, content in self.outputs.items():
            if name.endswith('.html'):
                id_cache[name] = set(re.findall(r'\bid="([^"]+)"', content))
        for row in self.index:
            url = urlsplit(row['u'])
            self.assertIn(url.fragment, id_cache[url.path.lstrip('/')])
        for name, content in self.outputs.items():
            if not name.endswith('.html'):
                continue
            for path, anchor in re.findall(r'href="(/client-data/[^"#]+)#([^"]+)"', content):
                self.assertIn(anchor, id_cache[path.lstrip('/')], (name, path, anchor))

    def test_character_links_to_real_skills_and_only_has_nonempty_quest_links(self):
        page = next(content for name, content in self.outputs.items() if name.startswith('client-data/character-') and 'id="steam-datatable_job-292"' in content)
        entry = page.split('id="steam-datatable_job-292"', 1)[1].split('</details>', 1)[0]
        self.assertIn('#steam-datatable_skill-1173', entry)
        self.assertIn('#steam-datatable_stance-', entry)
        self.assertNotIn('q="', entry)
        self.assertNotIn('q=&', entry)

    def test_localization_uses_full_source_and_keeps_original_search_keys(self):
        self.assertEqual(MODULE.chinese('(#?)0012171(##)This item cannot be traded, discarded, or sold.(?#)'), '此物品无法交易、丢弃或出售。')
        self.assertEqual(MODULE.chinese('(#?)0012171(##)Unreviewed text(?#)'), 'Unreviewed text')
        self.assertEqual(MODULE.chinese('Female', 'Gender'), '女')
        self.assertEqual(MODULE.chinese('TRUE', 'Tradable'), '是')
        self.assertEqual(MODULE.chinese('TRUE', 'DamageType'), '真实伤害')
        self.assertEqual(MODULE.chinese('Bless'), 'Bless')
        self.assertEqual(MODULE.chinese('_TWN_ItemName17'), '客户端未提供文本')
        self.assertNotIn('塞尔瓦', MODULE.chinese('7201', 'LWeaponType'))
        translated = next(i for i in self.index if i['h'] == '生与死')
        self.assertIn('Life and Death', translated['s'])
        self.assertNotIn('Accom', translated['d'])
        self.assertNotIn('SCR_TIP_', next(i for i in self.index if i['h'] == '露西亚的深深谢意')['d'])
        for source, translation in MODULE.TRANSLATIONS['texts'].items():
            self.assertEqual(re.findall(r'%[dsf]', source), re.findall(r'%[dsf]', translation), source)

    def test_sources_are_visible_in_item_details_and_chinese_search_summaries(self):
        indexed = next(i for i in self.index if i['s'].startswith('SwordofQueen ID '))
        self.assertIn('制作合成', indexed['a'])
        page = self.outputs[urlsplit(indexed['u']).path.lstrip('/')]
        entry = page.split('id="' + urlsplit(indexed['u']).fragment + '"', 1)[1]
        self.assertIn('<h3>获取途径</h3>', entry)
        self.assertIn('制作合成', entry)
        self.assertIn('查看原始字段与英文代码', entry)
        self.assertTrue(all(i['a'] for i in self.index if i['c'] == 'item'))


if __name__ == '__main__':
    unittest.main()
