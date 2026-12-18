import contextlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_official_guides
from sync_official_events import Document

ROOT = Path(__file__).resolve().parents[1]


class OfficialGuidesTests(unittest.TestCase):
    def test_every_collected_article_has_readable_text_and_source_links(self):
        data = json.loads((ROOT / 'data/official-guides.json').read_text(encoding='utf-8'))
        page = Document((ROOT / 'official-guides.html').read_text(encoding='utf-8')).root
        nodes = {node.attrs['id']: node for node in page.walk() if 'id' in node.attrs}
        for article in data['articles']:
            with self.subTest(article=article['id']):
                node = nodes[article['id']]
                self.assertIn(article['summary'], node.text())
                links = {n.attrs.get('href') for n in node.walk() if n.tag == 'a'}
                self.assertIn(article['source_url'], links)
                self.assertTrue({image['url'] for image in article['images']} <= links)
        self.assertEqual(len([n for n in page.walk() if 'official-guide' in n.attrs.get('class', '').split()]), len(data['articles']))

    def test_newer_rules_and_event_dates_are_explicit(self):
        articles = {a['mark']: a for a in json.loads((ROOT / 'data/official-guides.json').read_text(encoding='utf-8'))['articles']}
        self.assertIn('周二／四／六 20:00～21:30', ' '.join(articles['13']['points']))
        self.assertIn('最多 5 个据点', ' '.join(articles['39']['points']))
        self.assertEqual(articles['42']['period'], {'start': '2026-05-27', 'end': '2026-07-01'})
        self.assertTrue(articles['42']['published_at'].startswith('2025-'))
        self.assertEqual(articles['11']['server_scope'], '奥修')

    def test_rebuild_keeps_unrelated_search_entries_and_is_repeatable(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'data').mkdir()
            (root / 'assets').mkdir()
            (root / 'data/official-guides.json').write_bytes((ROOT / 'data/official-guides.json').read_bytes())
            original = [{'t': '已有攻略', 'h': '原始标题', 's': '已有内容应完整保留', 'u': '/dungeons.html#rank', 'k': 'text'}]
            (root / 'assets/search-index.json').write_text(json.dumps(original), encoding='utf-8')
            with patch.object(build_official_guides, 'ROOT', root), patch.object(sys, 'argv', ['build_official_guides.py']), contextlib.redirect_stdout(io.StringIO()):
                build_official_guides.main()
                first = (root / 'assets/search-index.json').read_bytes()
                build_official_guides.main()
                self.assertEqual(first, (root / 'assets/search-index.json').read_bytes())
            updated = json.loads(first)
            self.assertEqual([e for e in updated if not e['u'].startswith('/official-guides.html')], original)
            self.assertEqual(len({e['u'] for e in updated}), len(updated))


if __name__ == '__main__':
    unittest.main()
