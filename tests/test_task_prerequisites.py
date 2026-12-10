import json
import unittest

from scripts.build_task_prerequisites import OUTPUT, build


class TaskPrerequisiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = build()

    def ancestors(self, key):
        pending, found = [key], set()
        while pending:
            current = pending.pop()
            for alternatives in self.graph['requires'].get(current, []):
                for previous in alternatives:
                    if previous not in found:
                        found.add(previous)
                        pending.append(previous)
        return found

    def test_published_graph_matches_current_guides(self):
        self.assertEqual(json.loads(OUTPUT.read_text(encoding='utf-8')), self.graph)

    def test_bribe_reaches_black_knight_and_earlier_story(self):
        previous = self.ancestors('/main-quest.html#ch-12-t5')
        for task in ['ch-12-t1', 'ch-12-t2', 'ch-12-t3', 'ch-12-t4',
                     'ch-08-t66', 'ch-07-t15', 'ch-06-t16', 'ch-02']:
            self.assertIn('/main-quest.html#' + task, previous)
        self.assertNotIn('/main-quest.html#ch-12-t6', previous)
        self.assertNotIn('/main-quest.html#ch-12-t50', previous)

    def test_armonia_includes_recruitment_on_another_page(self):
        self.assertIn('/recruitment.html#chm-abd7f516ff',
                      self.ancestors('/main-quest.html#ch-13-t5'))
        self.assertEqual(self.graph['totals']['/recruitment.html#chm-abd7f516ff'], 2)

    def test_separate_character_guides_and_servers_stay_independent(self):
        self.assertNotIn('/recruitment.html#chm-f959e62b46',
                         self.ancestors('/recruitment.html#chm-abd7f516ff'))
        previous = self.ancestors('steam:quest-40014')
        self.assertIn('steam:quest-40013', previous)
        self.assertFalse(any(key.startswith('chuangtian:') for key in previous))

    def test_story_continues_across_split_pages(self):
        self.assertIn('steam:quest-4035', self.ancestors('steam:quest-4036'))

    def test_alternative_routes_do_not_require_both_branches(self):
        self.assertIn(['steam:quest-133002', 'steam:quest-133003'],
                      self.graph['requires']['steam:quest-132003'])

    def test_byron_black_and_white_choices_are_separate(self):
        for server in ['chuangtian', 'steam']:
            dark = f'{server}:quest-138002'
            justice = f'{server}:quest-131512'
            weekly = f'{server}:quest-133007'
            shared = f'{server}:quest-132006'
            self.assertEqual(self.graph['requires'][dark], [[shared]])
            self.assertEqual(self.graph['requires'][weekly], [[f'{server}:quest-133006']])
            self.assertNotIn(justice, self.ancestors(dark))
            self.assertNotIn(dark, self.ancestors(justice))
            self.assertTrue({dark, shared}.issubset(self.ancestors(weekly)))
            self.assertNotIn(justice, self.ancestors(weekly))

    def test_black_and_white_weekly_has_actionable_total(self):
        for server in ['chuangtian', 'steam']:
            self.assertEqual(self.graph['totals'][f'{server}:quest-133007'], 2)

    def test_moved_repeat_jobs_keep_their_story_prerequisites(self):
        for server in ['chuangtian', 'steam']:
            for job, intro in [(142601, 142600), (142605, 142604), (150101, 150007)]:
                self.assertIn(f'{server}:quest-{intro}', self.ancestors(f'{server}:quest-{job}'))


if __name__ == '__main__':
    unittest.main()
