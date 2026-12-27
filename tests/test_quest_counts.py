import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class QuestCountTests(unittest.TestCase):
    def test_current_counts_in_guides_and_search(self):
        index = json.loads((ROOT / 'assets/search-index.json').read_text(encoding='utf-8'))
        search = '\n'.join(entry['s'] for entry in index).replace(' ', '')
        for filename, expected, stale in [
            ('downloads/chm/伊恩.htm', '古书各3本', '古典各5本'),
            ('downloads/chm/瑟蕾娜.htm', '各33個', '各333個'),
            ('recruitment.html', '古书各3本', '赠送5本珍妮书'),
            ('recruitment.html', '燃烧的羽毛各33个', '各333个'),
            ('official-guides.html', '普通血妖5只', '血妖20个'),
            ('official-guides.html', '火焰巨蜥各2只', '火炎巨蜥5个'),
            ('main-quest.html', '盗贼团的证票×35', '巨锤长共35个'),
        ]:
            with self.subTest(page=filename, count=expected):
                page = (ROOT / filename).read_text(encoding='utf-8')
                text = re.sub(r'<[^>]+>|\s+', '', page)
                self.assertIn(expected, text)
                self.assertNotIn(stale, text)
                self.assertNotIn(stale, search)

    def test_ion_books_on_both_original_routes(self):
        for client in ['chuangtian', 'steam']:
            page = ROOT / f'task-routes/{client}-recruit-history-viron_scout_ion-1.html'
            task = page.read_text(encoding='utf-8').split('id="quest-148013"', 1)[1].split('</article>', 1)[0]
            text = re.sub(r'<[^>]+>|\s+', '', task)
            for book in ['近战', '射击', '魔法']:
                self.assertIn(book + '的古书×3', text)
            self.assertNotIn('赠送5本', text)
