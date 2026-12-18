import copy
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from sync_official_events import activities, auto_translate, collect, parse_list, parse_notice, render, render_notice_lines, SOURCES, update_page, with_translations


CT_URL = "https://ge.8yx.com/news/detail?id=11800"
STEAM_URL = "https://www.granadoespada.com/page/newsview.php?n=867"
CT_LIST = '<a class="news-item" href="/news/detail?id=11800"><div class="news-title">【全区服】11月25日维护公告</div></a>'
STEAM_LIST = '<div class="news_list_box" data-value="867"><p class="news_title">Limit Break Event</p></div>'
CT_DETAIL = '''<div class="texted"><h1>【全区服】11月25日维护公告</h1></div><div class="dide">
<p>维护内容：</p><p>--- 【奥修】---</p><p>1. 开放活动。（11月25日维护后～12月2日维护前）</p>
<p>2. 关闭另一活动。</p><p>--- 【雷波多】---</p><p>例行维护。</p><p>2026年11月24日</p></div>'''
STEAM_DETAIL = '''<h1></h1><div id="top_title"><h1>Limit Break Event</h1></div><div id="staff"><p>By imcGAMES</p><p>Nov 18th, 2026</p></div>
<div id="article_text"><h2>Event Period</h2><p><strong>FROM</strong> the maintenance on <b>November 18, 2026</b><br><b>TO</b> the maintenance on December 02, 2026</p>
<h2>Who Can Participate</h2><p>All Families</p><table><tr><td>Item</td><td>Quantity</td></tr><tr><td>Event Card</td><td>2</td></tr></table>
<p><img src="/uploads/rewards.png"></p><script>untrusted()</script><p>&lt;script&gt;example&lt;/script&gt;</p></div>'''
NOW = datetime(2026, 12, 2, 9, 20, tzinfo=ZoneInfo("Asia/Singapore"))


class OfficialEventsTests(unittest.TestCase):
    def test_lists_follow_official_article_links(self):
        self.assertEqual(parse_list("chuangtian", CT_LIST), {CT_URL: '【全区服】11月25日维护公告'})
        self.assertEqual(parse_list("steam", STEAM_LIST), {STEAM_URL: 'Limit Break Event'})

    def test_maintenance_preserves_server_scopes_without_combining_dates(self):
        notice = parse_notice("chuangtian", CT_URL, CT_DETAIL)
        self.assertEqual(notice["published"], "2026-11-24")
        self.assertEqual(notice["kind"], "maintenance")
        self.assertIsNone(notice["end"])
        self.assertIn('--- 【雷波多】---', notice["lines"])
        self.assertIn('2. 关闭另一活动。', notice["lines"])

    def test_steam_period_table_and_relative_image(self):
        notice = parse_notice("steam", STEAM_URL, STEAM_DETAIL)
        self.assertEqual(notice["title"], "Limit Break Event")
        self.assertEqual((notice["start"], notice["end"]), ("2026-11-18", "2026-12-02"))
        self.assertEqual(notice["published"], "2026-11-18")
        self.assertIn("Event Card | 2", notice["lines"])
        self.assertEqual(notice["images"], ["https://www.granadoespada.com/uploads/rewards.png"])
        self.assertNotIn("untrusted()", notice["lines"])

    def test_extension_uses_last_explicit_end(self):
        html = STEAM_DETAIL.replace('<h2>Who Can Participate', '<p>EXTENDED TO the maintenance on December 09, 2026</p><h2>Who Can Participate')
        self.assertEqual(parse_notice("steam", STEAM_URL, html)["end"], "2026-12-09")

    def test_unknown_period_does_not_invent_dates(self):
        html = STEAM_DETAIL.replace('December 02, 2026', 'until further notice')
        notice = parse_notice("steam", STEAM_URL, html)
        self.assertIsNone(notice["start"])
        self.assertIsNone(notice["end"])

    def test_current_activities_extract_each_server_and_dotted_dates(self):
        html = CT_DETAIL.replace('<p>例行维护。</p>', '''<p>1. 新一期通行证奖励内容。</p>
            <p>丨本期自选角色：阿妮塔。</p>
            <p>丨本期活动时间：（2026.11.4维护后~2026.12.2维护前，共四周）。</p>''')
        notice = parse_notice('chuangtian', CT_URL, html)
        rows = activities({'notices': [notice]})
        self.assertEqual(len(rows), 2)
        by_scope = {row['scope']: row for row in rows}
        self.assertEqual((by_scope['奥修']['start'], by_scope['奥修']['end']), ('2026-11-25', '2026-12-02'))
        self.assertEqual((by_scope['雷波多']['start'], by_scope['雷波多']['end']), ('2026-11-04', '2026-12-02'))
        self.assertIn('本期自选角色：阿妮塔', by_scope['雷波多']['description'])
        self.assertNotIn('关闭另一活动', [row['title'] for row in rows])

    def test_current_activities_roll_over_year_and_latest_revision_wins(self):
        html = CT_DETAIL.replace('2026年11月24日', '2026年12月24日').replace('11月25日维护后～12月2日维护前', '12月25日维护后～1月2日维护前')
        old = parse_notice('chuangtian', CT_URL, html)
        latest = parse_notice('chuangtian', CT_URL, html.replace('1月2日维护前', '1月9日维护前'))
        rows = activities({'notices': [latest, old]})
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['start'], rows[0]['end']), ('2026-12-25', '2027-01-09'))

    def test_home_shows_only_current_or_upcoming_and_links_to_details(self):
        expired = parse_notice('steam', STEAM_URL, STEAM_DETAIL)
        unknown = parse_notice('steam', STEAM_URL, STEAM_DETAIL.replace('December 02, 2026', 'until further notice'))
        upcoming = parse_notice('steam', STEAM_URL, STEAM_DETAIL.replace('November 18, 2026', 'December 18, 2026').replace('December 02, 2026', 'December 23, 2026'))
        data = {'synced_at': '2026-12-09T09:20:00+08:00', 'notices': [upcoming, expired, unknown]}
        home = render(data, home=True)
        self.assertEqual(home.count('data-official-activity'), 1)
        self.assertIn('即将开始', home)
        self.assertIn('/current-events.html#official-steam-867', home)
        self.assertNotIn('2026-11-18 至 2026-12-02', home)

    def test_home_includes_later_events_to_replace_expired_preview_rows(self):
        notices = []
        for number, end in enumerate(('02', '09', '16', '23'), 1):
            html = STEAM_DETAIL.replace('Limit Break Event', f'Event {number}').replace('December 02, 2026', f'December {end}, 2026')
            notices.append(parse_notice('steam', STEAM_URL, html))
        data = {'synced_at': '2026-11-30T09:20:00+08:00', 'notices': notices}
        home = render(data, home=True)
        self.assertEqual(home.count('data-official-activity'), 4)
        self.assertIn('Event 4', home)

    def test_parser_fails_on_changed_markup(self):
        with self.assertRaises(ValueError):
            parse_list("steam", '<html>Service unavailable</html>')
        with self.assertRaises(ValueError):
            parse_notice("chuangtian", CT_URL, '<h1>Maintenance</h1>')

    def test_recent_announcements_include_all_active_and_undated_recent_events(self):
        notices = []
        for number in range(7):
            html = STEAM_DETAIL.replace('December 02, 2026', 'December 30, 2026')
            notices.append(parse_notice('steam', STEAM_URL.replace('867', str(900 + number)), html))
        undated = parse_notice('steam', STEAM_URL.replace('867', '910'),
                               STEAM_DETAIL.replace('December 02, 2026', 'until further notice'))
        undated['published'] = '2026-12-01'
        old = {**undated, 'id': 'official-steam-911', 'published': '2026-10-01'}
        ended = {**notices[0], 'id': 'official-steam-912', 'end': '2026-12-02'}
        html = render({'synced_at': '2026-12-17T09:20:00+08:00',
                       'notices': notices + [undated, old, ended]})
        recent, archive = html.split('<details class="official-archive">', 1)
        for notice in notices + [undated]:
            self.assertIn(f'id="{notice["id"]}"', recent)
            self.assertNotIn(f'id="{notice["id"]}"', archive)
        self.assertIn(f'id="{old["id"]}"', archive)
        self.assertIn(f'id="{ended["id"]}"', archive)

    def test_successful_resync_preserves_revision_time_and_failure_keeps_input(self):
        sources = {url: CT_LIST if server == "chuangtian" else STEAM_LIST
                   for server, source in SOURCES.items() for url in source["lists"]}
        sources.update({CT_URL: CT_DETAIL, STEAM_URL: STEAM_DETAIL})
        data = collect({"notices": []}, NOW, get=sources.__getitem__)
        later = datetime(2026, 12, 9, 9, 20, tzinfo=NOW.tzinfo)
        again = collect(data, later, get=sources.__getitem__)
        self.assertEqual(data["notices"], again["notices"])
        snapshot = copy.deepcopy(data)
        del sources[CT_URL]
        with self.assertRaises(KeyError):
            collect(data, later, get=sources.__getitem__)
        self.assertEqual(data, snapshot)

    def test_generated_area_preserves_guides_and_escapes_external_content(self):
        sources = {url: CT_LIST if server == "chuangtian" else STEAM_LIST
                   for server, source in SOURCES.items() for url in source["lists"]}
        sources.update({CT_URL: CT_DETAIL, STEAM_URL: STEAM_DETAIL})
        data = collect({"notices": []}, NOW, get=sources.__getitem__)
        page = '人工攻略<!-- official-events:start -->旧内容<!-- official-events:end -->客户端任务'
        html = update_page(page, data)
        self.assertTrue(html.startswith('人工攻略<!-- official-events:start -->'))
        self.assertTrue(html.endswith('<!-- official-events:end -->客户端任务'))
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;example&lt;/script&gt;', html)
        self.assertIn('每周三上午 09:20', html)
        self.assertEqual(update_page(html, data), html)
        with self.assertRaises(ValueError):
            update_page('没有区域标记', data)

    def test_translation_survives_sync_but_changed_source_uses_latest_original(self):
        sources = {url: CT_LIST if server == "chuangtian" else STEAM_LIST
                   for server, source in SOURCES.items() for url in source["lists"]}
        sources.update({CT_URL: CT_DETAIL, STEAM_URL: STEAM_DETAIL})
        data = collect({"notices": []}, NOW, get=sources.__getitem__)
        notice = next(n for n in data["notices"] if n["server"] == "steam")
        translations = {notice["id"]: {"source_sha256": notice["sha256"], "title": "突破极限",
                        "summary": "挑战关卡领取奖励。", "lines": ["关卡通关奖励", "- 与 NPC 对话领取活动奖励。", "道具 | 数量", "活动卡 | 2", "<script>中文</script>"],
                        "guide": {"url": "/observation-log.html", "title": "五种样本地图与<任务步骤>"}}}
        localized = with_translations(data, translations)
        home = render(localized, home=True)
        detail = render(localized)
        self.assertIn('突破极限', home)
        self.assertIn('挑战关卡领取奖励。', detail)
        self.assertIn('<a href="/observation-log.html">五种样本地图与&lt;任务步骤&gt;</a>', detail)
        self.assertIn('<summary lang="zh-CN">展开英文原文</summary>', detail)
        self.assertIn('Limit Break Event', detail)
        self.assertIn('<td>活动卡</td><td>2</td>', detail)
        self.assertIn('<h5 class="notice-section-heading">关卡通关奖励</h5>', detail)
        self.assertIn('<ul class="notice-instructions">', detail)
        self.assertIn('&lt;script&gt;中文&lt;/script&gt;', detail)
        self.assertNotIn('<script>', detail)
        self.assertNotIn('translation', notice)
        again = collect(data, NOW, get=sources.__getitem__)
        self.assertIn('突破极限', render(with_translations(again, translations), home=True))
        self.assertIn('/observation-log.html', render(with_translations(again, translations)))
        sources[STEAM_URL] = STEAM_DETAIL.replace('Event Card</td><td>2', 'Event Card</td><td>3')
        changed = with_translations(collect(data, NOW, get=sources.__getitem__), translations)
        self.assertNotIn('突破极限', render(changed))
        self.assertNotIn('/observation-log.html', render(changed))
        self.assertIn('中文翻译待更新', render(changed))
        self.assertIn('Event Card | 3', render(changed))

    def test_published_translations_keep_every_reward_row_and_numeric_value(self):
        root = Path(__file__).resolve().parents[1]
        data = json.loads((root / 'assets/official-events.json').read_text())
        translations = json.loads((root / 'assets/official-events.zh-CN.json').read_text())
        notices = {n['id']: n for n in data['notices']}
        for key, translation in translations.items():
            with self.subTest(notice=key):
                source = notices[key]
                # 官网修订后的旧译文会自动停用，不应阻止后续定时同步。
                if translation['source_sha256'] != source['sha256']:
                    continue
                original_rows = [line.split(' | ') for line in source['lines'] if ' | ' in line]
                translated_rows = [line.split(' | ') for line in translation['lines'] if ' | ' in line]
                self.assertEqual(len(original_rows), len(translated_rows))
                for original, translated in zip(original_rows, translated_rows):
                    self.assertEqual(len(original), len(translated))
                    if re.fullmatch(r'\d+', original[-1]):
                        self.assertEqual(original[-1], translated[-1])
                    if re.fullmatch(r'[\d~]+', original[0]):
                        self.assertEqual(original[0], translated[0])
                    for value in re.findall(r'[+-]\d+%?', ' '.join(original)):
                        self.assertIn(value, ' '.join(translated))

    def test_multiple_rewards_remain_associated_with_their_stage(self):
        html = render_notice_lines([
            '关卡通关奖励', '关卡 | 道具 | 数量',
            '10 | 活动用灵魂水晶（Event Soul Crystal） | 2',
            '<script>第二份奖励</script> | 5', '20 | 角色卡 | 1',
        ])
        self.assertIn('<td rowspan="2">10</td>', html)
        self.assertIn('活动用灵魂水晶<span class="reward-original-name">Event Soul Crystal</span>', html)
        self.assertIn('<tr><td>&lt;script&gt;第二份奖励&lt;/script&gt;</td><td>5</td></tr>', html)
        self.assertIn('<tr><td>20</td><td>角色卡</td><td>1</td></tr>', html)
        self.assertNotIn('<script>', html)

    def test_shop_purchase_limits_stay_in_last_column(self):
        html = render_notice_lines([
            '道具 | 数量 | 所需票券 | 购买限额',
            '服装箱 | 1 | 1,000 | 3', '莎拉之泪 | 1 | 200', '星之泪 | 1 | 300',
            '武器 | 1 | 400 | 1',
        ])
        self.assertIn('<td>服装箱</td><td>1</td><td>1,000</td><td rowspan="3">3</td>', html)
        self.assertIn('<tr><td>莎拉之泪</td><td>1</td><td>200</td></tr>', html)
        self.assertIn('<tr><td>武器</td><td>1</td><td>400</td><td>1</td></tr>', html)

    def test_costume_characters_stay_in_middle_column(self):
        for headers in ('道具 | 适用角色 | 数量', 'Item | Equippable Character | Quantity'):
            with self.subTest(headers=headers):
                html = render_notice_lines([headers, '正装 | Delfina | 1', '经典装 | 1',
                                            '冬装 | Nicole | 1'])
                self.assertIn('<td>正装</td><td rowspan="2">Delfina</td><td>1</td>', html)
                self.assertIn('<tr><td>经典装</td><td>1</td></tr>', html)
                self.assertIn('<tr><td>冬装</td><td>Nicole</td><td>1</td></tr>', html)

    def test_multi_event_translation_keeps_rewards_before_participation(self):
        notice = parse_notice('steam', STEAM_URL, STEAM_DETAIL)
        translation = {'source_sha256': notice['sha256'], 'title': '礼盒与每日委托',
                       'summary': '两项活动。', 'lines': [
                           '各位开拓者，大家好。', '礼盒开启奖励',
                           '道具 | 数量', '礼盒奖励 | 20',
                           '参与条件', '- 所有家族均可参加。',
                           '每日委托奖励', '道具 | 数量', '每日奖励 | 2',
                           '谢谢大家。',
                       ]}
        data = {'synced_at': NOW.isoformat(), 'notices': [notice]}
        html = render(with_translations(data, {notice['id']: translation}))
        self.assertIn('<td>礼盒奖励</td><td>20</td>', html)
        self.assertIn('<td>每日奖励</td><td>2</td>', html)

    def test_rank_rewards_keep_single_cell_continuations_with_their_winner(self):
        html = render_notice_lines([
            '持有量排名 | 奖励道具', '第 1 名 | 武器 +10 箱', '卷轴甲', '卷轴乙',
            '第 2 名 | 武器 +9 箱', '卷轴乙', '第 3 名 | 武器 +8 箱',
            '※ 每周维护时回收抽奖券。',
        ])
        self.assertIn('<td rowspan="3">第 1 名</td><td>武器 +10 箱</td>', html)
        self.assertIn('<td rowspan="2">第 2 名</td><td>武器 +9 箱</td>', html)
        self.assertIn('<tr><td>卷轴甲</td></tr>', html)
        self.assertIn('<tr><td>第 3 名</td><td>武器 +8 箱</td></tr>', html)
        self.assertIn('</table></div>\n<p>※ 每周维护时回收抽奖券。</p>', html)


class AutomaticTranslationTests(unittest.TestCase):
    def setUp(self):
        printer = patch('builtins.print')
        printer.start()
        self.addCleanup(printer.stop)
        self.notice = parse_notice('steam', STEAM_URL, STEAM_DETAIL)
        self.data = {'synced_at': NOW.isoformat(), 'notices': [self.notice]}
        self.calls = []

    def api(self, url):
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query['langpair'], ['en|zh-CN'])
        text = query['q'][0]
        self.assertLessEqual(len(text.encode()), 500)
        self.calls.append(text)
        translated = {'Limit Break Event': '突破极限活动', 'All Families': '所有家族',
                      'Event Card': '活动卡'}.get(text, '译文：' + text)
        return json.dumps({'responseStatus': 200, 'quotaFinished': False,
                           'responseData': {'translatedText': translated}})

    def test_new_activity_preserves_tables_original_and_marks_machine_translation(self):
        self.notice['lines'][0:0] = ['Item | Quantity', 'Event Card | 1', 'Thank you.']
        self.notice['lines'].insert(-1, 'Event Card | 3')
        translated = auto_translate(self.data, {}, {}, get=self.api)
        entry = translated[self.notice['id']]
        self.assertEqual(entry['title'], '突破极限活动')
        self.assertEqual(entry['lines'].count('道具 | 数量'), 2)
        self.assertIn('活动卡（Event Card） | 1', entry['lines'])
        self.assertIn('活动卡（Event Card） | 2', entry['lines'])
        self.assertIn('活动卡（Event Card） | 3', entry['lines'])
        self.assertEqual(self.calls.count('Event Card'), 1)
        html = render(with_translations(self.data, translated))
        self.assertIn('MyMemory 机器翻译，可能存在误译', html)
        self.assertIn('展开英文原文', html)
        self.assertNotIn('<script>example</script>', html)
        self.assertEqual(self.notice['title'], 'Limit Break Event')

    def test_existing_translation_and_expired_foreign_notices_do_not_call_api(self):
        manual = {self.notice['id']: {'source_sha256': self.notice['sha256'], 'title': '已校对'}}
        original = copy.deepcopy(manual)
        self.data['notices'] += [
            {**self.notice, 'id': 'expired', 'end': '2026-11-01'},
            {**self.notice, 'id': 'ct', 'server': 'chuangtian'},
            {**self.notice, 'id': 'old-unknown', 'end': None, 'published': '2026-09-01'},
        ]
        self.assertEqual(auto_translate(self.data, manual, {}, get=self.api), original)
        self.assertEqual(self.calls, [])
        self.assertEqual(manual, original)

    def test_quota_failure_keeps_partial_cache_and_resumes_changed_notice(self):
        cache = {}
        stale = {self.notice['id']: {'source_sha256': 'old', 'title': '旧译文'}}

        def limited_api(url):
            if cache:
                return json.dumps({'responseStatus': 429, 'quotaFinished': True,
                                   'responseData': {'translatedText': 'QUOTA EXCEEDED'}})
            return self.api(url)

        partial = auto_translate(self.data, stale, cache, get=limited_api)
        self.assertEqual(partial, stale)
        self.assertEqual(cache, {'Limit Break Event': '突破极限活动'})
        self.assertIn('中文翻译待更新', render(with_translations(self.data, partial)))
        self.calls.clear()
        complete = auto_translate(self.data, partial, cache, get=self.api)
        self.assertEqual(complete[self.notice['id']]['source_sha256'], self.notice['sha256'])
        self.assertNotIn('Limit Break Event', self.calls)
        self.assertEqual(stale[self.notice['id']]['source_sha256'], 'old')

    def test_long_unicode_text_is_split_by_bytes_and_reused_after_budget_stop(self):
        self.notice['lines'] = ['How to Participate', '- ' + 'Event 开拓者 rewards. ' * 70]
        cache = {}
        self.assertEqual(auto_translate(self.data, {}, cache, get=self.api, limit=100), {})
        self.assertLessEqual(sum(map(len, self.calls)), 100)
        self.calls.clear()
        translated = auto_translate(self.data, {}, cache, get=self.api)
        self.assertIn(self.notice['id'], translated)
        self.assertNotIn('Limit Break Event', self.calls)
        self.assertTrue(all(len(call.encode()) <= 500 for call in self.calls))
        self.calls.clear()
        auto_translate(self.data, {}, cache, get=self.api)
        self.assertEqual(self.calls, [])

    def test_invalid_response_and_network_failure_publish_no_partial_translation(self):
        for payload in ([], {'responseStatus': 200, 'responseData': None},
                        {'responseStatus': 200, 'responseData': {'translatedText': ''}}):
            with self.subTest(response=payload):
                self.assertEqual(auto_translate(self.data, {}, {}, get=lambda url: json.dumps(payload)), {})

        def unavailable(url):
            raise TimeoutError('test timeout')

        self.assertEqual(auto_translate(self.data, {}, {}, get=unavailable), {})

    def test_changed_numeric_values_keep_english_segment(self):
        self.notice['lines'] = ['How to Participate', '- Complete 10 quests to receive 2 cards.']

        def wrong_number(url):
            text = parse_qs(urlsplit(url).query)['q'][0]
            if '10 quests' in text:
                return json.dumps({'responseStatus': 200,
                                   'responseData': {'translatedText': '完成 10 次任务可获得 20 张卡。'}})
            return self.api(url)

        cache = {}
        translated = auto_translate(self.data, {}, cache, get=wrong_number)
        self.assertIn('- Complete 10 quests to receive 2 cards.', translated[self.notice['id']]['lines'])
        self.assertNotIn('Complete 10 quests to receive 2 cards.', cache)


if __name__ == "__main__":
    unittest.main()
