#!/usr/bin/env python3
"""Build progress links from guide flows and the client's story directories."""

import argparse
import json
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'assets/task-prerequisites.json'

# These follow the guide's early main-story flow and documented later prerequisites.
# Unrelated chapters are not linked just because they are sidebar neighbours.
# A chapter target resolves to its last actionable task; a source to its first.
GUIDE_PREREQUISITES = {
    '/main-quest.html#ch-02': ['/main-quest.html#ch-01'],
    '/main-quest.html#ch-03': ['/main-quest.html#ch-02'],
    '/main-quest.html#ch-04': ['/main-quest.html#ch-03'],
    '/main-quest.html#ch-05': ['/main-quest.html#ch-04'],
    '/main-quest.html#ch-06': ['/main-quest.html#ch-05'],
    '/main-quest.html#ch-07': ['/main-quest.html#ch-06'],
    '/main-quest.html#ch-08': ['/main-quest.html#ch-07'],
    '/main-quest.html#ch-12': ['/main-quest.html#ch-08'],
    '/main-quest.html#ch-12-forest': [
        '/main-quest.html#ch-08', '/recruitment.html#ct-singis',
        '/recruitment.html#chm-f959e62b46',
    ],
    '/main-quest.html#ch-14': [
        '/main-quest.html#ch-08', '/recruitment.html#chm-abd7f516ff',
    ],
    '/main-quest.html#ch-14-illisia': ['/main-quest.html#ch-12'],
    '/main-quest.html#ch-15': ['/main-quest.html#ch-14-illisia'],
    '/main-quest.html#ch-16': ['/main-quest.html#ch-15'],
    '/main-quest.html#ch-17': ['/main-quest.html#ch-16'],
    '/main-quest.html#ch-19': ['/main-quest.html#ch-17'],
    '/main-quest.html#ch-20': ['/main-quest.html#ch-12-forest'],
    '/main-quest.html#ch-21': ['/main-quest.html#ch-20'],
    '/main-quest.html#ch-22': ['/main-quest.html#ch-21'],
    '/main-quest.html#ch-25': ['/main-quest.html#ch-12'],
    '/main-quest.html#ch-26': ['/main-quest.html#ch-25'],
}

# Separate episodes share a story but are published on separate route pages.
# No link is inferred between regions, independent daily jobs or map-only groups.
CLIENT_STORY_CHAINS = [
    ['main-history-orden_scenario1', 'main-history-orden_scenario2', 'main-history-orden_scenario3'],
    ['main-history-cas_scenario_ep1', 'main-history-cas_scenario_ep2', 'main-history-cas_scenario_ep3'],
    ['main-history-viron_scenario_16_root1', 'main-history-viron_scenario_17_root1',
     'main-history-viron_scenario_18_root1', 'main-history-viron_scenario_19_root1'],
    ['main-history-bst_scenario_ep1', 'main-history-bst_scenario_ep2',
     'main-history-bst_scenario_ep3', 'main-history-bst_scenario_ep4'],
    ['main-history-bst_scenario_ep6', 'main-history-bst_scenario_ep7', 'main-history-bst_scenario_ep8'],
    [f'main-history-arm_scenario_{number}' for number in range(1, 7)],
    [f'main-history-illier_scenario_{number}' for number in range(1, 7)],
    [f'main-history-Alt_scenario_{number}' for number in range(1, 6)],
    ['main-history-ail_scenario_1', 'main-history-ail_scenario_2'],
    ['main-history-etc_scenario_burlon', 'main-history-etc_scenario_burlon2',
     'main-history-etc_scenario_burlon3'],
]

# These quests branch from a shared story or unlock independent repeatable jobs.
# IDs are shared by the two clients; each server gets its own progress links.
CLIENT_PREREQUISITE_OVERRIDES = {
    138002: 132006,  # The dark and justice branches are mutually exclusive.
    133007: 133006,  # Pal's proposal unlocks the weekly crystal hand-in.
    **dict.fromkeys(range(131506, 131512), 131512),  # Six separate Symbol jobs.
    142306: 142305,  # Durang's questionnaire chain precedes his daily.
    142163: 142162,  # The first café mission unlocks the repeatable version.
    **dict.fromkeys(range(142212, 142215), 142211),  # Victor's random material jobs.
    **dict.fromkeys(range(142302, 142305), 142301),  # Ork's random book jobs.
    **dict.fromkeys(range(142308, 142312), 142307),  # Lica's random thesis jobs.
    **dict.fromkeys(range(142312, 142316), 142316),  # Simon and Daniel's introduction.
    142601: 142600,  # First Bristia Scar route opens the weapon fragment job.
    142605: 142604,  # The second route opens the soldier tag job.
    150101: 150007,  # Jack's story opens the night patrol daily.
}


class GuideProgress(HTMLParser):
    """Collect the same actionable lists as task-routes.js, excluding source copies."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.stack = []
        self.owners = []
        self.chapters = defaultdict(list)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        parent = self.stack[-1] if self.stack else {}
        owner = parent.get('owner')
        chapter = parent.get('chapter')
        excluded = parent.get('excluded', False) or bool(
            set(classes) & {'route-extra', 'src'}
        ) or 'data-continued-in' in attrs
        if tag == 'details' and 'chapter' in classes and 'id' in attrs:
            chapter = self.path + '#' + attrs['id']
        if 'id' in attrs and ('task' in classes or (tag == 'details' and 'chapter' in classes)):
            owner = {'key': self.path + '#' + attrs['id'], 'chapter': chapter, 'total': 0}
            self.owners.append(owner)
        if 'data-continued-in' in attrs and owner:
            owner['continued'] = True
        if tag == 'li' and owner and not excluded and not set(classes) & {'note', 'hd'}:
            grandparent = self.stack[-2] if len(self.stack) > 1 else {}
            if 'flow' in parent.get('classes', []) or (
                parent.get('tag') in {'ol', 'ul'} and 'task-steps' in grandparent.get('classes', [])
            ) or (
                parent.get('tag') == 'ol' and 'guide-prose' in grandparent.get('classes', [])
            ):
                owner['total'] += 1
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                       'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.stack.append({'tag': tag, 'classes': classes, 'owner': owner,
                               'chapter': chapter, 'excluded': excluded})

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]['tag'] == tag:
                del self.stack[index:]
                break


def build(root=ROOT):
    totals = {}
    requires = defaultdict(list)
    chapters = {}
    for name in ['main-quest.html', 'recruitment.html', 'side-quests.html', 'repeatable.html']:
        parser = GuideProgress('/' + name)
        parser.feed((root / name).read_text(encoding='utf-8'))
        for owner in parser.owners:
            if owner['total'] and not owner.get('continued'):
                key = owner['key']
                totals[key] = owner['total']
                parser.chapters[owner['chapter']].append(key)
        for chapter, sequence in parser.chapters.items():
            chapters[chapter] = sequence
            for previous, current in zip(sequence, sequence[1:]):
                requires[current].append([previous])
    for source, targets in GUIDE_PREREQUISITES.items():
        current = chapters[source][0]
        for target in targets:
            previous = chapters[target][-1] if target in chapters else target
            requires[current].append([previous])

    index = json.loads((root / 'assets/client-quests/index.json').read_text(encoding='utf-8'))
    client_totals = {f"{row['server']}:{row['id']}": max(1, row['stage_count']) for row in index}
    routes = json.loads((root / 'assets/client-quests/routes.json').read_text(encoding='utf-8'))
    stories = defaultdict(list)
    for route in sorted(routes, key=lambda row: (row['server'], row['id'], row['part'])):
        if route['basis'] == 'history' and route['kind'] not in {'repeat', 'event'}:
            sequence = stories[(route['server'], route['id'])]
            for task in route['tasks']:
                key = f"{route['server']}:{task['id']}"
                if key not in sequence:
                    sequence.append(key)
    # When two story routes converge, their immediate predecessors are alternatives.
    # Keep those alternatives together; completing one branch does not complete both.
    preceding = defaultdict(list)
    for sequence in stories.values():
        for previous, current in zip(sequence, sequence[1:]):
            if previous not in preceding[current]:
                preceding[current].append(previous)
    for current, alternatives in preceding.items():
        requires[current].append(alternatives)
    for server in ['chuangtian', 'steam']:
        for chain in CLIENT_STORY_CHAINS:
            for previous, current in zip(chain, chain[1:]):
                if (server, previous) in stories and (server, current) in stories:
                    requires[stories[(server, current)][0]].append([stories[(server, previous)][-1]])
        for current, previous in CLIENT_PREREQUISITE_OVERRIDES.items():
            requires[f'{server}:quest-{current}'] = [[f'{server}:quest-{previous}']]
    linked = set(requires) | {key for groups in requires.values() for group in groups for key in group}
    for key in linked:
        if key in client_totals:
            totals[key] = client_totals[key]
        if key not in totals:
            raise ValueError(f'Prerequisite has no actionable steps: {key}')

    # A cycle means a directory order cannot be used as a completion prerequisite.
    visiting, visited = set(), set()

    def visit(key):
        if key in visiting:
            raise ValueError(f'Cyclic prerequisite: {key}')
        if key in visited:
            return
        visiting.add(key)
        for alternatives in requires.get(key, []):
            for previous in alternatives:
                visit(previous)
        visiting.remove(key)
        visited.add(key)

    for key in linked:
        visit(key)
    return {'totals': dict(sorted(totals.items())), 'requires': dict(sorted(requires.items()))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if the published graph is stale')
    args = parser.parse_args()
    output = json.dumps(build(), ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8') != output:
            raise SystemExit('Task prerequisites are stale; run scripts/build_task_prerequisites.py')
    else:
        OUTPUT.write_text(output, encoding='utf-8')
    print(f'{"Checked" if args.check else "Built"} task prerequisites: {len(output.encode())} bytes')
