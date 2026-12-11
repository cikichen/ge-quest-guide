"""从已核验快照生成客户端资料页与检索索引，不访问或执行游戏。"""
import argparse
import collections
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit
from client_database_zh import chinese, TRANSLATIONS

ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    'Name': '名称', 'ItemName': '物品名称', 'EngName': '英文名称', 'JobDesc': '角色介绍',
    'Desc': '说明', 'Spec': '效果', 'ReqToolTip': '使用条件说明', 'ToolTip': '提示', 'BuffDesc': '状态说明',
    'ItemClass': '物品类型', 'Category1Name': '大类', 'Category2Name': '细类', 'ClassType': '类型代码',
    'STR': '力量', 'AGI': '敏捷', 'CON': '体质', 'DEX': '技术', 'INT': '智力', 'CHA': '魅力',
    'DefaultStance': '基础姿势代码', 'VeteranStance': '精英姿势代码', 'ExpertStance': '达人姿势代码',
    'JobSkill': '职业技能 ID', 'CharacterBuff': '角色增益代码', 'CharacterBuffLv': '角色增益等级',
    'Gender': '性别代码', 'Home': '所属地区代码', 'Create': '创建方式代码', 'CreationCard': '创建卡代码',
    'CollectCard': '收集卡代码', 'StartQuest': '编入起始任务代码', 'ScoutType': '编入方式代码',
    'EndQuestProperty': '完成属性代码', 'EndQuestComplete': '完成条件表达式', 'PieceCount': '碎片数量字段',
    'Rank': '等级字段', 'UseLv': '使用等级字段', 'PromotionLv': '晋升阶段字段', 'ItemLv': '物品等级字段',
    'BaseATK': '基础攻击字段', 'BaseDEF': '基础防御字段', 'AR': '攻等字段', 'DEF': '防御字段',
    'Tradable': '可交易标记', 'Venderable': '可出售标记', 'InfoView': '信息中心展示标记',
    'ReqLv': '所需等级字段', 'ReqPromotionLv': '所需晋升阶段字段', 'LWeaponType': '武器类型代码',
    'TargetDesc': '目标说明', 'DamageType': '伤害类型代码', 'SpendSP': 'SP 消耗字段', 'SpendHP': 'HP 消耗字段',
    'SpendItemID': '消耗物品 ID', 'SpendItemCount': '消耗物品数量', 'Type': '类型代码',
    'Map': '入口地图代码', 'Npc': '入口 NPC 代码', 'Item_Enter': '入场消耗表达式', 'Item_Play': '进行消耗表达式',
    'ReqAR': '建议攻等字段', 'ReqDR': '建议防等字段', 'ReqPromotion': '建议晋升字段',
    'MaxCount': '次数配置字段', 'SuggestMin': '建议下限字段', 'SuggestMax': '建议上限字段',
    'ReadyMsg': '准备提示', 'DropItem': '掉落配置表达式', 'Rulletlist': '转盘配置代码',
    'Property': '状态属性表达式', 'Tip': '客户端提示', 'MapName': '地图名称', 'MapClassName': '地图代码',
    'Location': '位置配置', 'TimeDesc': '刷新时间说明', 'BossLv': '首领等级字段', 'BossAR': '首领攻等字段',
    'BossDR': '首领防等字段', 'BossClassID': '怪物 ID', 'GenType': '刷新类型代码',
    'Item_Request': '需求物品表达式', 'RewardItem': '奖励物品 ID 列表', 'AutoInspect': '信息中心展示标记',
    'Count': '数量字段', 'WorldMapName': '世界地图名称', 'Continent': '大陆代码',
    'SaveWarp': '可记忆瞬移标记', 'LockWarp': '瞬移限制标记', 'EnablePK': 'PK 标记', 'Text': '客户端原文',
}
LABELS = {key: value.replace('字段', '').replace('标记', '').replace('代码', '') for key, value in LABELS.items()}
LABELS.update({'ClassType': '类型', 'Gender': '性别', 'Home': '所属地区', 'Create': '创建方式',
               'DefaultStance': '基础姿势', 'VeteranStance': '精英姿势', 'ExpertStance': '达人姿势',
               'CharacterBuff': '角色增益', 'JobSkill': '职业技能', 'Continent': '大陆',
               'SpendItemID': '消耗物品', 'RewardItem': '奖励物品', 'LWeaponType': '武器类型'})
RAW_ONLY = {'Name', 'ItemName', 'EngName', 'InfoView', 'AutoInspect', 'Npc', 'CreationCard', 'CollectCard',
            'EndQuestProperty', 'EndQuestComplete', 'PreProperty1', 'PreProperty2', 'PreProperty3',
            'Property', 'DropItem', 'Rulletlist', 'Item_Enter', 'Item_Play', 'Item_Request'}
SOURCE_LABELS = {'shop': '商店购买', 'mission': '副本掉落', 'raid': '首领奖励', 'bundle': '礼包内容',
                 'box': '开箱候选', 'craft': '制作合成', 'farm': '农场合成', 'monster': '怪物掉落',
                 'quest': '任务奖励', 'quest-drop': '任务限定掉落'}


def plain(value):
    value = str(value).replace('\\n', '\n')
    value = re.sub(r'\{br\}|<br\s*/?>', '\n', value, flags=re.I)
    return re.sub(r'\{(?:/|/?(?:b|i|s|u)|/?font[^{}]*|/?color[^{}]*|/?#?[0-9a-fA-F]{6,8}|img[^{}]*)\}', '', value)


def build(data, acquisition=None):
    if acquisition is None:
        acquisition = json.loads(gzip.decompress((ROOT / 'data/client-database/item-sources.json.gz').read_bytes()))
    if acquisition['profile_id'] != data['profile_id']:
        raise ValueError('获取途径与资料快照版本不符')
    records = data['records']
    if len({r['key'] for r in records}) != len(records):
        raise ValueError('客户端条目键重复')
    categories = data['categories']
    groups = {kind: [r for r in records if r['kind'] == kind] for kind in categories}
    urls = {}
    for kind, rows in groups.items():
        for i, row in enumerate(rows):
            urls[row['key']] = f'/client-data/{kind}-{i // 60 + 1:03}.html#{row["key"]}'
    by_code = collections.defaultdict(list)
    by_id = collections.defaultdict(list)
    for row in records:
        if row['code']:
            by_code[(row['kind'], row['code'])].append(row)
        by_id[(row['kind'], row['id'])].append(row)
    regional = {(r['table'].removeprefix('steam/'), r['id']) for r in records if r['table'].startswith('steam/')}
    names = {r['key']: plain(chinese(r['name'])) for r in records}
    quest_index = {row['class_name']: row for row in json.loads((ROOT / 'assets/client-quests/index.json').read_text()) if row['server'] == 'steam'}
    for row in records:
        if names[row['key']] == '客户端未提供文本' or (row['kind'] == 'map' and not re.search('[\u4e00-\u9fff]', names[row['key']])):
            names[row['key']] = f'未命名{categories[row["kind"]]}（ID {row["id"]}）'
        elif row['kind'] == 'item' and re.fullmatch(r'\[?[A-Za-z0-9]\]?', names[row['key']]):
            token = names[row['key']].strip('[]')
            names[row['key']] = ('数字 ' if token.isdigit() else '字母 ') + names[row['key']]
    outputs, index = {}, []
    esc = lambda value: html.escape(str(value), quote=True)
    def shell(title, content, scripts=''):
        page = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | 卓越之剑攻略站</title><meta name="description" content="Steam 客户端信息中心资料，检索角色、物品、姿势、技能、副本、首领、炼金与地图。"><link rel="icon" href="data:,"><link rel="stylesheet" href="/assets/style.css?v=20261211"></head>
<body class="library-page client-database-page"><div class="container"><main class="page full"><article class="content wide">{content}</article></main></div>
<script src="/assets/site.js?v=20261211"></script>{scripts}</body></html>\n'''
        return '\n'.join(line.rstrip() for line in page.splitlines()) + '\n'
    note = ('Steam 国际服 · 2026年12月11日客户端快照。中文来自玩家汉化词典及本站补译。'
            '本地定义可能包含历史或未开放内容；副本门槛、掉落和刷新以所在服务器为准。')
    for kind, rows in groups.items():
        for start in range(0, len(rows), 60):
            number, total = start // 60 + 1, (len(rows) + 59) // 60
            title = f'{categories[kind]}资料 · 第 {number} 卷'
            pager = '<nav class="chapter-pager" aria-label="资料分卷">'
            if number > 1:
                pager += f'<a href="{kind}-{number-1:03}.html">上一卷</a>'
            pager += f'<a href="/client-database.html?kind={kind}">返回{categories[kind]}检索</a>'
            if number < total:
                pager += f'<a href="{kind}-{number+1:03}.html">下一卷</a>'
            pager += '</nav>'
            body = f'<h1>{esc(title)}</h1><p class="source-note">{note}</p>{pager}'
            for row in rows[start:start+60]:
                name = names[row['key']]
                body += f'<details class="chapter client-record" id="{row["key"]}"><summary><h2>{esc(name)}</h2><span>{esc(categories[kind])} · ID {row["id"]}</span></summary><div class="chapter-body">'
                if row['table'].startswith('steam/'):
                    body += '<p class="source-note">Steam 区域表定义，单列保留。</p>'
                elif (row['table'], row['id']) in regional:
                    body += '<p class="source-note">此条还有 Steam 区域定义，检索默认显示区域版本。</p>'
                if kind == 'tip':
                    body += '<p class="source-note">旧版操作提示原文，不能用作当前版本规则。</p>'
                source_text = []
                if kind == 'item':
                    priority = ['craft', 'shop', 'mission', 'raid', 'box', 'bundle', 'monster', 'quest', 'quest-drop', 'farm']
                    source_rows = sorted(acquisition['items'].get(row['code'], []), key=lambda s: (priority.index(s['type']), '未解析' in s['label']))
                    body += '<section class="item-sources"><h3>获取途径</h3>'
                    if source_rows:
                        evidence_rows = []
                        body += '<ul>'
                        for source in source_rows:
                            label = plain(chinese(source['label']))
                            detail = plain(chinese(source['detail']))
                            target = urls.get(source['target'], source['url'])
                            if source['type'] in ('quest', 'quest-drop') and target:
                                query = parse_qs(urlsplit(target).query).get('q', [''])[0]
                                quest = quest_index.get(query) or quest_index.get(query + '_set')
                                if quest:
                                    target = quest['url']
                                    if source['type'] == 'quest-drop':
                                        label = quest['title'] + '（任务限定）'
                            rendered_label = f'<a href="{esc(target)}">{esc(label)}</a>' if target else esc(label)
                            source_text.append(SOURCE_LABELS[source['type']] + '：' + label)
                            body += f'<li><strong>{SOURCE_LABELS[source["type"]]}</strong>：{rendered_label}<p>{esc(detail)}</p></li>'
                            evidence_rows.append(f'<li>{esc(label)}：<code>{esc(source["evidence"])}</code></li>')
                        body += '</ul><details class="src"><summary>查看获取途径的数据依据</summary><ul>' + ''.join(evidence_rows) + '</ul></details><p class="source-note">以上为客户端静态定义，可能含旧活动或未开放内容；未提供概率，也不保证每次获得。</p>'
                    else:
                        body += '<p>本次客户端资料尚未解析到获取途径。可在游戏内信息中心核对；不能据此认定没有来源。</p>'
                    body += '</section>'
                body += '<dl class="quest-facts">'
                display_values = []
                for field, value in row['fields'].items():
                    if field in RAW_ONLY:
                        continue
                    label = LABELS.get(field, '技能效果 ' + field.removeprefix('SpecDesc') if field.startswith('SpecDesc') else '技能 ' + field.removeprefix('SkillID') if field.startswith('SkillID') else field)
                    if kind == 'character' and field == 'Rank':
                        label = '编入档位'
                    translated = plain(chinese(value, field, kind))
                    if not translated:
                        continue
                    rendered = esc(translated)
                    linked = []
                    target_kind = 'stance' if field in ('DefaultStance', 'VeteranStance', 'ExpertStance') else 'skill' if field == 'JobSkill' or field.startswith('SkillID') else 'item' if field in ('SpendItemID', 'RewardItem') else 'map' if field in ('Map', 'MapClassName', 'WorldMapName') else ''
                    if field == 'Location':
                        map_code, _, coordinates = str(value).partition(' ')
                        matches = by_code.get(('map', map_code), [])
                        if matches:
                            translated = names[matches[0]['key']] + (' · 坐标 ' + coordinates if coordinates else '')
                            rendered = esc(translated)
                    if field == 'StartQuest':
                        rendered = f'<a href="/client-quests.html?server=steam&amp;q={esc(value)}">查看编入任务</a>'
                        translated = '查看编入任务'
                    if target_kind:
                        for part in str(value).removesuffix('_btn').split(','):
                            matches = by_code.get((target_kind, part.strip()), [])
                            if part.strip().isdigit():
                                matches = by_id.get((target_kind, int(part.strip())), [])
                            for target in matches:
                                linked.append(f'<a href="{urls[target["key"]]}">{esc(names[target["key"]])}</a>')
                    if linked:
                        rendered = ' · '.join(dict.fromkeys(linked))
                        translated = re.sub('<[^>]+>', '', html.unescape(rendered))
                    elif target_kind:
                        rendered = '未关联到资料条目（原始值见下方）'
                        translated = ''
                    body += f'<div><dt>{esc(label)}</dt><dd class="client-text">{rendered}</dd></div>'
                    if translated and not any(v.endswith('：' + translated) for v in display_values):
                        display_values.append(label + '：' + translated)
                body += '</dl>'
                body += '<details class="src"><summary>查看原始字段与英文代码</summary><dl class="quest-facts">'
                body += f'<div><dt>内部代码</dt><dd>{esc(row["code"])}</dd></div>'
                for field, value in row['fields'].items():
                    body += f'<div><dt><code>{field}</code></dt><dd class="client-text">{esc(value)}</dd></div>'
                body += '</dl></details>'
                if row['legacy_decoded_fields']:
                    body += '<p class="source-note">部分源字段含旧编码，按韩文 CP949 解码。</p>'
                body += f'<p class="source-note">来源表：<code>{esc(row["table"])}</code> · 字典 ID：{", ".join(map(str, row["dictionary_ids"])) or "无"} · <a href="#{row["key"]}">本条链接</a></p></div></details>\n'
                searchable = ' '.join(dict.fromkeys(plain(v) for v in row['fields'].values()))
                description = ' · '.join(display_values)[:380]
                source_text = list(dict.fromkeys(source_text))
                types = set()
                preview = []
                for text in source_text:
                    source_type = text.split('：', 1)[0]
                    if source_type not in types and len(preview) < 3:
                        preview.append(text)
                        types.add(source_type)
                acquisition_summary = '；'.join(preview)
                if len(source_text) > len(preview):
                    acquisition_summary += f'；另有{len(source_text)-len(preview)}处（详见详情）'
                if kind == 'item':
                    acquisition_summary = acquisition_summary or '尚未解析到获取途径'
                supplemental = ' '.join(dict.fromkeys(chinese(value, field, kind) for field, value in row['fields'].items()
                                                      if chinese(value, field, kind) != str(value)))
                index.append(dict(t=f'Steam {categories[kind]}：{name}', h=name,
                                  s=f'{row["code"]} ID {row["id"]} {searchable} {name if name not in searchable else ""} {supplemental} {"；".join(source_text)}',
                                  d=description, a=acquisition_summary,
                                  u=urls[row['key']], k='client-data', c=kind,
                                  v=row['visible'] and (row['table'].startswith('steam/') or (row['table'], row['id']) not in regional)))
            outputs[f'client-data/{kind}-{number:03}.html'] = shell(title, body + pager)
    options = ''.join(f'<option value="{k}">{esc(v)}（{len(groups[k]):,} 条）</option>' for k, v in categories.items())
    counts = ''.join(f'<li><a href="?kind={k}">{esc(v)}：{len(groups[k]):,} 条</a> · <a href="/client-data/{k}-001.html">静态分卷</a></li>' for k, v in categories.items())
    content = f'''<h1>客户端信息中心</h1>
<p class="page-intro">搜索 Steam 客户端中的角色、物品、姿势、技能、副本、野外首领、炼金和地图资料。任务接入已有的两服任务资料库。</p>
<nav class="quest-category-nav" aria-label="客户端资料"><a href="/client-database.html" aria-current="page">信息中心</a><a href="/client-quests.html">任务资料库</a><a href="/characters.html">角色攻略</a><a href="/dungeons.html">副本攻略</a><a href="#client-data-sources">来源与范围</a></nav>
<form class="library-filters" id="client-data-filters" role="search" aria-label="检索客户端资料">
<div class="library-search"><label for="data-query">名称、英文名、ID、代码或说明</label><input id="data-query" name="q" type="search" placeholder="例如：克洛伊、HealingAmpul、20000" autocomplete="off"></div>
<div><label for="data-kind">资料类别</label><select id="data-kind" name="kind"><option value="">全部类别</option>{options}</select></div>
<div><label for="data-scope">记录范围</label><select id="data-scope" name="scope"><option value="">默认展示</option><option value="all">全部定义（含隐藏与区域基础版本）</option></select></div><button type="reset">重置筛选</button></form>
<p class="source-note">{note} 默认按信息中心展示标记筛选物品，并优先显示 Steam 区域定义。技能说明中的变量来自客户端模板，未替换成角色实战数值。</p>
<p id="client-data-status" role="status">正在加载客户端资料索引…</p>
<div id="client-data-results"></div><nav id="client-data-pages" class="client-pagination" aria-label="搜索结果分页"></nav>
<noscript><p>开启 JavaScript 可筛选资料；也可直接打开下方的静态分卷。</p></noscript>
<details class="src"><summary>按类别浏览全部静态分卷</summary><ul>{counts}</ul></details>
<section id="client-data-sources" class="library-sources"><h2>来源与范围</h2><p>客户端档案：{esc(data['profile_id'])}，产品版本 {data['product_version']}。本次包含 {len(records):,} 条定义；同一物品在基础表和区域表中可以分别有记录，不能当作独立物品数量。</p>
<p>角色与编入来自 Job、NPCList；物品来自 Item 系列表；副本来自 MissionList；首领来自 Raid_RespawnTime；炼金材料来自 Alchemy。任务入口沿用站内已有资料。仅录入本次核验的 Steam 快照，创天资料没有混入。</p>
<p>原信息中心的动态计算、服务器实际掉落概率、实时刷新、炼金产出转盘和隐藏内容是否开放，本地表不能完整还原。炼金页保留材料、数量和等级字段，未推算配方或概率。163 条旧版提示作为单独类别保留。</p>
<p>基础表和 Steam 区域表分别保留。网页按区域条目优先展示，供查找时去重；未逐字段验证客户端加载顺序或服务器最终采用值。“全部定义”可查看原基础版本。</p>
<p>在玩家汉化词典基础上补译 {len(TRANSLATIONS['texts'])} 种完整文本，包含 14 个新增词典 ID 对应的英文回退文本及旧活动内容。专有缩写、型号和模板参数保留；缺失名称明确标注，原始字段可展开核对。本站补译不是官方译名。</p>
<p>已为 {len(acquisition['items']):,} 种物品关联客户端可解析的获取途径，包含商店、副本、首领、怪物、礼包、配方和部分任务。没有关联的物品显示“尚未解析到获取途径”；服务端转盘奖池与脚本兑换仍未完整还原。<a href="/assets/client-database/manifest.json">查看来源哈希与覆盖清单</a></p></section>'''
    outputs['client-database.html'] = shell('客户端信息中心', content, '<script src="/assets/client-database.js?v=20261211"></script>')
    outputs['assets/client-database/index.json'] = json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n'
    manifest = {k: v for k, v in data.items() if k != 'records'}
    manifest['localization'] = dict(supplemental_texts=len(TRANSLATIONS['texts']), source='data/client-database/zh-CN.json', sha256=hashlib.sha256((ROOT / 'data/client-database/zh-CN.json').read_bytes()).hexdigest())
    manifest['item_sources'] = {k: v for k, v in acquisition.items() if k != 'items'}
    manifest['item_sources']['items_with_sources'] = len(acquisition['items'])
    outputs['assets/client-database/manifest.json'] = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = json.loads(gzip.decompress((ROOT / 'data/client-database/steam.json.gz').read_bytes()))
    outputs = build(data)
    mismatches = []
    for name, content in outputs.items():
        path = ROOT / name
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != content:
                mismatches.append(name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
    if mismatches:
        raise SystemExit('客户端生成文件不一致：' + ', '.join(mismatches[:10]))
    print(f'客户端资料：{len(data["records"]):,} 条，{len(outputs)} 个生成文件，校验通过。')


if __name__ == '__main__':
    main()
