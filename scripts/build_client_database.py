"""从已核验快照生成客户端资料页与检索索引，不访问或执行游戏。"""
import argparse
import collections
import gzip
import html
import json
from pathlib import Path
import re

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


def plain(value):
    value = str(value).replace('\\n', '\n')
    value = re.sub(r'\{br\}|<br\s*/?>', '\n', value, flags=re.I)
    return re.sub(r'\{(?:/|/?(?:b|i|s|u)|/?font[^{}]*|/?color[^{}]*|/?#?[0-9a-fA-F]{6,8}|img[^{}]*)\}', '', value)


def build(data):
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
    outputs, index = {}, []
    esc = lambda value: html.escape(str(value), quote=True)
    def shell(title, content, scripts=''):
        page = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | 卓越之剑攻略站</title><meta name="description" content="Steam 客户端信息中心资料，检索角色、物品、姿势、技能、副本、首领、炼金与地图。"><link rel="icon" href="data:,"><link rel="stylesheet" href="/assets/style.css?v=20261211"></head>
<body class="library-page client-database-page"><div class="container"><main class="page full"><article class="content wide">{content}</article></main></div>
<script src="/assets/site.js?v=20261211"></script>{scripts}</body></html>\n'''
        return '\n'.join(line.rstrip() for line in page.splitlines()) + '\n'
    note = ('Steam 国际服 · 2026年12月11日客户端快照。中文来自当前安装的玩家汉化词典。'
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
                body += f'<details class="chapter client-record" id="{row["key"]}"><summary><h2>{esc(row["name"])}</h2><span>{esc(categories[kind])} · ID {row["id"]} · {esc(row["code"])}</span></summary><div class="chapter-body">'
                if row['table'].startswith('steam/'):
                    body += '<p class="source-note">Steam 区域表定义，单列保留。</p>'
                elif (row['table'], row['id']) in regional:
                    body += '<p class="source-note">此条还有 Steam 区域定义，检索默认显示区域版本。</p>'
                if kind == 'tip':
                    body += '<p class="source-note">旧版操作提示原文，不能用作当前版本规则。</p>'
                body += '<dl class="quest-facts">'
                for field, value in row['fields'].items():
                    label = LABELS.get(field, '技能效果字段 ' + field.removeprefix('SpecDesc') if field.startswith('SpecDesc') else field)
                    if kind == 'character' and field == 'Rank':
                        label = '编入档位字段'
                    rendered = esc(plain(value))
                    linked = []
                    target_kind = 'stance' if field in ('DefaultStance', 'VeteranStance', 'ExpertStance') else 'skill' if field == 'JobSkill' or field.startswith('SkillID') else 'item' if field in ('SpendItemID', 'RewardItem') else 'map' if field in ('Map', 'MapClassName') else ''
                    if field == 'StartQuest':
                        rendered = f'<a href="/client-quests.html?server=steam&amp;q={esc(value)}">{esc(value)} · 查看任务</a>'
                    if target_kind:
                        for part in str(value).split(','):
                            matches = by_code.get((target_kind, part.strip()), [])
                            if part.strip().isdigit():
                                matches = by_id.get((target_kind, int(part.strip())), [])
                            for target in matches:
                                linked.append(f'<a href="{urls[target["key"]]}">{esc(target["name"])}</a>')
                    body += f'<div><dt>{esc(label)} <code>{field}</code></dt><dd class="client-text">{rendered}'
                    if linked:
                        body += '<br>' + ' · '.join(linked)
                    body += '</dd></div>'
                body += '</dl>'
                if row['legacy_decoded_fields']:
                    body += '<p class="source-note">部分源字段含旧编码，按韩文 CP949 解码。</p>'
                body += f'<p class="source-note">来源表：<code>{esc(row["table"])}</code> · 字典 ID：{", ".join(map(str, row["dictionary_ids"])) or "无"} · <a href="#{row["key"]}">本条链接</a></p></div></details>\n'
                searchable = ' '.join(dict.fromkeys(plain(v) for v in row['fields'].values()))
                index.append(dict(t=f'Steam {categories[kind]}：{row["name"]}', h=row['name'],
                                  s=f'{row["code"]} ID {row["id"]} {searchable}',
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
<p>词典有 14 个新文本 ID 采用同版本官方英文回退；未发现缺失的字典引用。<a href="/assets/client-database/manifest.json">查看来源哈希与覆盖清单</a></p></section>'''
    outputs['client-database.html'] = shell('客户端信息中心', content, '<script src="/assets/client-database.js?v=20261211"></script>')
    outputs['assets/client-database/index.json'] = json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n'
    outputs['assets/client-database/manifest.json'] = json.dumps({k: v for k, v in data.items() if k != 'records'}, ensure_ascii=False, indent=2) + '\n'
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
