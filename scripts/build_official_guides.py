"""从人工整理的创天百科资料生成静态攻略库及其站内搜索条目。"""

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='只检查生成结果是否一致')
    args = parser.parse_args()
    data = json.loads((ROOT / 'data/official-guides.json').read_text(encoding='utf-8'))
    collected = date.fromisoformat(data['collected_on'])
    groups = {group['id']: group['title'] for group in data['groups']}
    articles = data['articles']
    ids = [article['id'] for article in articles]
    assert len(ids) == len(set(ids)), '攻略 ID 重复'
    for article in articles:
        assert article['id'] == 'ct-' + article['mark']
        assert article['server'] == 'chuangtian'
        assert article['group'] in groups
        assert article['summary'] and article['points']
        assert re.fullmatch(r'[0-9a-f]{64}', article['source_sha256'])
        assert re.fullmatch(r'https://ge[.]8yx[.]com/data/index/cid/[1-6][?]amark=' + article['mark'], article['source_url'])
        date.fromisoformat(article['published_at'][:10])
        if 'period' in article:
            assert date.fromisoformat(article['period']['start']) <= date.fromisoformat(article['period']['end'])
        for image in article['images']:
            assert image['url'].startswith(('http://', 'https://')) and image['label']

    navigation = ''.join(
        f'<a href="#guide-{key}">{escape(title)} · {sum(a["group"] == key for a in articles)}</a>'
        for key, title in groups.items())
    options = ''.join(f'<option value="{key}">{escape(title)}</option>' for key, title in groups.items())
    sections = []
    search_entries = [{
        't': '创天官方攻略库', 'h': '按主题查找创天官网资料',
        's': f'整理创天游戏百科 {len(articles)} 篇：主线与编入、角色与系统、地图掉落、箱子概率、副本版本、活动对抗。',
        'u': '/official-guides.html', 'k': 'heading',
    }]
    related = {
        'quests': [('/main-quest.html', '已有主线攻略'), ('/recruitment.html', '角色编入流程')],
        'characters': [('/characters.html', '角色与天赋'), ('/client-database.html', 'Steam 客户端资料')],
        'drops': [('/dungeons.html', '副本与日常'), ('/economy.html', '经济与材料用途')],
        'boxes': [('/downloads.html', '更多资料索引')],
        'versions': [('/dungeons.html', '副本与日常'), ('/characters.html', '角色培养')],
        'activities': [('/current-events.html', '当前活动公告'), ('/repeatable.html', '日常与时间表')],
    }
    for group, title in groups.items():
        selected = [article for article in articles if article['group'] == group]
        section = [f'<section class="official-guide-group" id="guide-{group}"><h2>{escape(title)} <small>{len(selected)} 篇</small></h2>']
        for article in selected:
            article_id = article['id']
            heading = escape(article['title'])
            category = ' · '.join(filter(None, [article['section'], article['region']]))
            terms = ' '.join([article['title'], category, article['summary'], *article['points']]).lower()
            section.append(
                f'<details class="chapter official-guide" id="{article_id}" data-group="{group}" data-search="{escape(terms, quote=True)}">'
                f'<summary><h3>{heading}</h3><span>{escape(category)}</span><span>{escape(article["summary"])}</span></summary>'
                f'<div class="chapter-body"><p class="source-note">适用：{escape(article["server_scope"])} · '
                f'官网发布：<time datetime="{article["published_at"][:10]}">{article["published_at"][:10]}</time> · '
                f'<a href="{escape(article["source_url"], quote=True)}" target="_blank" rel="noopener">官网原文：{heading}</a></p>')
            if 'period' in article:
                period = article['period']
                section.append(
                    f'<p class="route-note">活动原文区间：<time datetime="{period["start"]}">{period["start"]}</time>'
                    f' 至 <time datetime="{period["end"]}">{period["end"]}</time>。维护切换与分项日期见下方说明；历届活动保留作参考。</p>')
            section.append('<ol>' + ''.join(f'<li>{escape(point)}</li>' for point in article['points']) + '</ol>')
            if article['images']:
                section.append(
                    f'<details class="official-guide-images"><summary>查看官方图表与技能原图（{len(article["images"])} 张）</summary>'
                    '<p class="source-note">以下链接打开官网原图；图片中的技能参数、概率及奖励数量尚未逐格转录。</p><ul>')
                for image in article['images']:
                    section.append(f'<li><a href="{escape(image["url"], quote=True)}" target="_blank" rel="noopener">{escape(image["label"])}</a></li>')
                section.append('</ul></details>')
            extra_links = [(link['url'], link['title']) for link in article.get('related_links', [])]
            links = ' · '.join(f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'
                               for url, label in extra_links + related[group])
            section.append(f'<p class="source-note">相关：{links} · <a href="#{article_id}">本篇固定链接</a></p></div></details>')
            context = f'创天官网 · 发布 {article["published_at"][:10]}'
            if 'period' in article:
                context += f' · 活动 {article["period"]["start"]} 至 {article["period"]["end"]}'
            search_entries.append({
                't': f'创天官方攻略 › {article["title"]}', 'h': article['title'],
                's': context + '：' + article['summary'] + ' ' + ' '.join(article['points']),
                'u': '/official-guides.html#' + article_id, 'k': 'text',
            })
        section.append('</section>')
        sections.append('\n'.join(section))

    page = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>创天官方攻略库 | 卓越之剑攻略站</title>
<meta name="description" content="整理创天官网百科的主线步骤、角色定位、遗物与升星、掉落概率、副本版本和历届活动，附来源日期与官方原图。">
<link rel="icon" href="data:,"><link rel="stylesheet" href="/assets/style.css?v=20261129o">
<link rel="stylesheet" href="/assets/official-guides.css?v=1"></head>
<body class="official-guides-page"><div class="container"><main class="page">
<aside class="sidebar toc"><div class="group"><h5>攻略主题</h5>{navigation}</div></aside>
<article class="content" id="main-content"><h1>创天官方攻略库</h1>
<p class="page-intro">从三城任务到角色培养，按主题查找创天官网的玩法说明。每篇提供整理后的步骤、规则、来源日期和原图入口。</p>
<p class="source-note">来源：<a href="https://ge.8yx.com/data/index" target="_blank" rel="noopener">创天官方游戏百科</a> · 收录 {len(articles)} 篇 · 整理日期 {collected.isoformat()}。适用创天，具体服线以每篇说明和游戏内为准。</p>
<p class="route-note">官网发布日期与正文修订、活动日期分别保留。历届活动可作玩法参考；查找目前开放的内容，请看<a href="/current-events.html">当前活动</a>。角色介绍的旧数值请结合版本更新核对。</p>
<form class="library-filters" id="official-guide-filters" role="search" aria-label="筛选官方攻略">
<div class="library-search"><label for="official-guide-query">任务、角色、材料或玩法</label><input type="search" id="official-guide-query" name="q" placeholder="例如：遗物、升星、回购、月饼…" autocomplete="off"></div>
<div><label for="official-guide-group">攻略主题</label><select id="official-guide-group" name="group"><option value="">全部主题</option>{options}</select></div>
<button type="reset">重置筛选</button></form>
<p class="source-note" id="official-guide-count" role="status" aria-live="polite">共 {len(articles)} 篇攻略，点击标题展开。</p>
<noscript><p>你仍可按左侧主题或浏览器查找阅读全部攻略，并展开原生目录。</p></noscript>
<p id="official-guide-empty" hidden>没有找到匹配内容。可缩短关键词，或选择全部主题。</p>
{chr(10).join(sections)}
</article></main></div><script src="/assets/site.js?v=20261129o"></script><script src="/assets/official-guides.js?v=1"></script></body></html>
'''
    index_path = ROOT / 'assets/search-index.json'
    current = json.loads(index_path.read_text(encoding='utf-8'))
    updated = [entry for entry in current if not entry['u'].startswith('/official-guides.html')] + search_entries
    outputs = {ROOT / 'official-guides.html': page,
               index_path: json.dumps(updated, ensure_ascii=False, separators=(',', ':'))}
    stale = []
    for path, content in outputs.items():
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != content:
                stale.append(path.relative_to(ROOT).as_posix())
        else:
            path.write_text(content, encoding='utf-8')
    if stale:
        raise SystemExit('需要重新生成：' + '、'.join(stale))
    print(f'{len(articles)} 篇攻略、{len(search_entries)} 条搜索记录' + ('，检查通过' if args.check else '，生成完成'))


if __name__ == '__main__':
    main()
