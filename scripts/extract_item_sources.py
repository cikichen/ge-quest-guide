"""只读提取物品获取关系；只连接明确的物品字段，不猜测服务端奖池。"""
import argparse
import collections
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import quote

from client_resource_reader import archive_entries, read_table

ROOT = Path(__file__).resolve().parents[1]


def extract(data, tables, dictionary, conflicts=None):
    records = data['records']
    items, ids, maps = {}, {}, {}
    for row in sorted(records, key=lambda r: r['table'].startswith('steam/')):
        if row['kind'] == 'item':
            items[row['code']] = row
            ids[row['id']] = row
        elif row['kind'] == 'map':
            maps[row['code']] = row
    def text(value):
        return re.sub(r'<\$>(\d+)</>', lambda m: dictionary.get(int(m[1]), '未提供文本'), str(value))
    def item(value):
        if isinstance(value, (int, float)) or str(value).isdigit():
            return ids.get(int(value))
        return items.get(value)
    def consistent(ident, code, table, row):
        candidate = item(ident)
        if candidate and code and candidate['code'] != code:
            if conflicts is not None:
                conflicts.append(dict(table=table, row=row['_row_id'], item_id=int(ident), code=code, current_code=candidate['code']))
            return False
        return True
    sources = collections.defaultdict(list)
    def add(value, kind, label, table, row, detail='', target='', url=''):
        target_item = item(value)
        if not target_item:
            return
        source = dict(type=kind, label=label, detail=detail, target=target, url=url,
                      evidence=f'{table} · 行 {row["_row_id"]}')
        if source not in sources[target_item['code']]:
            sources[target_item['code']].append(source)

    # NPC.ShopName 是展示文本，不是货架组名；不据此强行连接 NPC。
    # GroupName 只用于翻译明确的城市/商店分组，实际货架和价格仍需进游戏核对。
    shop_labels = {'ETC_LEONARDO': '雷奥纳多商店', 'UST_FARM_SHOP': '乌斯特威尔农场商店',
                   'NEWBIE_SPECIALSHOP': '新手特别商店', 'BERNELI_RECIPE': '贝莉丝配方商店',
                   'IDGE_RECIPE': '伊琦配方商店', 'CLAUD_RECIPE': '克劳德配方商店',
                   'ADELINA_RECIPE': '阿德瑞娜配方商店', 'LORCH_RECIPE': '洛克配方商店',
                   'KARJALAINEN_RECIPE': '卡尔里配方商店', 'CORTASAR_RECIPE': '柯尔塔萨配方商店',
                   'MMBOMA_RECIPE': '姆伯玛配方商店', 'CASH_SHOP': '商城', 'STEAM_CASH_SHOP': 'Steam 商城',
                   'CASH_SHOP_NEWSERVER': '新服商城', 'BACK_USERSHOP': '回归商店',
                   'ENCHANTCHIP_SHOP': '精炼石商店', 'BLACKSMITH_SHOP': '铁匠商店', 'MERCENARY_SHOP': '佣兵商店'}
    for table in ('datatable_shop.ies', 'steam/datatable_shop.ies'):
        for row in tables.get(table, []):
            if not consistent(row['ItemID'], row.get('ItemName', ''), table, row):
                continue
            group = row['GroupName']
            label = shop_labels.get(group)
            for prefix, city in [('REB_', '立普图卫'), ('COIM_', '科因福罗'), ('AUCH_', '奥修'),
                                 ('GIG_', '巨人岛'), ('ERC_', '艾拉克'), ('CAS_', '卡斯提亚')]:
                if group.startswith(prefix):
                    shop = {'ITEMSHOP': '杂货店', 'GUNSHOP': '枪械商店', 'MAGICSHOP': '魔法商店',
                            'WEAPONSHOP': '武器商店', 'MAKESHOP': '制作商店'}.get(group[len(prefix):])
                    if shop:
                        label = city + ' · ' + shop
            label = label or ('费索商店' if group.startswith('FESO_') else '客户端商店（未解析商店分组）')
            add(row['ItemID'], 'shop', label + '（货架定义）', table + ' · 分组 ' + group, row,
                '实际出售、货币和价格以游戏内商店为准。')
    for row in records:
        if row['kind'] == 'mission':
            for value in str(row['fields'].get('DropItem', '')).split():
                add(value, 'mission', row['name'], row['table'], dict(_row_id=row['id']), '副本资料列出的掉落；不代表每次必得。', row['key'])
        elif row['kind'] == 'raid':
            for value in str(row['fields'].get('RewardItem', '')).split(','):
                add(value.strip(), 'raid', row['name'], row['table'], dict(_row_id=row['id']), row['fields'].get('MapName', '') + '；首领资料列出的奖励。', row['key'])

    # 明确列出的礼包内容与 Steam 区域开箱表；不使用其他区服的表。
    for row in tables.get('datatable_itembundle.ies', []):
        box = item(row['itemID'])
        if box:
            for n in range(1, 11):
                if row.get(f'Count{n}', 0) > 0:
                    add(row[f'itemID{n}'], 'bundle', box['name'], 'datatable_itembundle.ies', row,
                        f'礼包内容：{row[f"Count{n}"]:g} 个。', box['key'])
    drop_tables = {n.removeprefix('steam/'): (n, rows) for n, rows in sorted(tables.items())
                   if re.fullmatch(r'(?:steam/)?datatable_droptable_itembox\d+\.ies', n)}
    for stem, (table, rows) in drop_tables.items():
        box = item(int(re.search(r'itembox(\d+)', stem)[1]))
        if box:
            for row in rows:
                add(row['ItemName'], 'box', box['name'], table, row, f'开箱候选内容：{row["ItemCount"]:g} 个；概率未提供。', box['key'])
    for row in tables.get('datatable_itemmake.ies', []):
        references = [(row['Target'], row.get('TargetName', '')), (row['Recipe'], row.get('RecipeName', ''))]
        references += [(row[f'Stuff{n}'], row.get(f'Stuff{n}Name', '')) for n in range(1, 8) if row.get(f'Stuff{n}Num', 0) > 0]
        checks = [consistent(ident, code, 'datatable_itemmake.ies', row) for ident, code in references]
        if not all(checks):
            continue
        recipe = item(row['Recipe'])
        materials = [f'{item(row[f"Stuff{n}"])["name"] if item(row[f"Stuff{n}"]) else "未解析材料"} × {row[f"Stuff{n}Num"]:g}'
                     for n in range(1, 8) if row.get(f'Stuff{n}Num', 0) > 0]
        add(row['Target'], 'craft', recipe['name'] if recipe else '制作配方', 'datatable_itemmake.ies', row,
            '材料：' + '；'.join(materials), recipe['key'] if recipe else '')
    for table, name_field, count_field in [('datatable_productitem.ies', 'Material', 'MaterialCount'),
                                         ('datatable_makeitem.ies', 'Need', 'Need{n}Count')]:
        for row in tables.get(table, []):
            materials = []
            for n in range(1, 11):
                count = row.get(count_field.format(n=n) if '{n}' in count_field else count_field + str(n), 0)
                material = item(row.get(name_field + str(n), ''))
                if material and count > 0:
                    materials.append(f'{material["name"]} × {count:g}')
            if materials:
                add(row['ClassName'], 'craft', '材料合成', table, row, '材料：' + '；'.join(materials))
    for row in tables.get('datatable_farm_mixitem.ies', []):
        materials = [f'{item(row[f"TakeItem{n}"])["name"]} × {row[f"TakeCount{n}"]:g}'
                     for n in range(1, 4) if row.get(f'TakeCount{n}', 0) > 0 and item(row[f'TakeItem{n}'])]
        for n in range(1, 4):
            if row.get(f'RewardProbability{n}', 0) > 0:
                add(row[f'RewardItem{n}'], 'farm', '农场合成', 'datatable_farm_mixitem.ies', row, '材料：' + '；'.join(materials))

    # 怪物的显式掉落；地图来源连接生成表，未关联到地图的不补造位置。
    monster_maps = collections.defaultdict(set)
    for table, rows in tables.items():
        if table.startswith('mongentype_'):
            map_row = maps.get(table.removeprefix('mongentype_').removesuffix('.ies'))
            if map_row:
                for row in rows:
                    monster_maps[int(row['MonsterID'])].add(map_row['name'])
    for table, rows in tables.items():
        if re.fullmatch(r'datatable_monster(?:_[1-4])?\.ies', table):
            for row in rows:
                for n in range(1, 7):
                    if row.get(f'Drop{n}ID', 0) > 0 and row.get(f'Drop{n}Per', 0) > 0:
                        if not consistent(row[f'Drop{n}ID'], row.get(f'Drop{n}Name', ''), table, row):
                            continue
                        locations = sorted(monster_maps[row['_row_id']])
                        add(row[f'Drop{n}ID'], 'monster', text(row['Name']), table, row,
                            ('出现地图：' + '、'.join(locations) + '。' if locations else '本次未定位出现地图。') + '客户端显式掉落定义；未换算概率。')
    quest_names = {r['_row_id']: text(r['QuestName']) for r in tables.get('datatable_nquestset.ies', [])}
    for table, fields in [('datatable_nquestquit.ies', [('GiveRItem', 'GiveRItemValue', 3)]),
                          ('datatable_nqueststart.ies', [('GiveItem', 'GiveItemValue', 3)]),
                          ('datatable_nquestset.ies', [('RandomItem', 'RandomItemValue', 4), ('SelectItem', 'SelectItemValue', 5)])]:
        for row in tables.get(table, []):
            for prefix, count_prefix, maximum in fields:
                for n in range(1, maximum + 1):
                    if row.get(count_prefix + str(n), 0) > 0:
                        detail = ('随机奖励候选' if prefix == 'RandomItem' else '可选奖励候选' if prefix == 'SelectItem' else '接取任务时发放' if prefix == 'GiveItem' else '完成任务奖励')
                        add(row[prefix + str(n)], 'quest', quest_names.get(row['_row_id'], '任务奖励'), table, row, detail,
                            url='/client-quests.html?server=steam&q=Nquest_' + f'{row["_row_id"]:05d}')
    for row in tables.get('datatable_questcheckup.ies', []):
        for n in range(1, 4):
            if row.get(f'DropItemCount{n}', 0) > 0 and row.get(f'DropMonster{n}'):
                quest = row['QuestName']
                add(row[f'DropItem{n}'], 'quest-drop', '任务限定掉落', 'datatable_questcheckup.ies', row,
                    '仅对应任务阶段的掉落条件；不代表平时可刷取。', url='/client-quests.html?server=steam&q=' + quote(quest))
    return {code: rows for code, rows in sorted(sources.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', required=True, type=Path)
    args = parser.parse_args()
    data = json.loads(gzip.decompress((ROOT / 'data/client-database/steam.json.gz').read_bytes()))
    expected = {r['archive']: r['sha256'] for r in data['sources']}
    tables, provenance, dictionary = {}, {}, {}
    for filename in data['archive_order']:
        path = args.input_dir / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected.get(path.name):
            raise ValueError('资源与当前快照不符：' + path.name)
        for name, raw in archive_entries(path):
            name = name.lower()
            if '/' in name and not name.startswith('steam/'):
                continue
            stem = name.removeprefix('steam/')
            wanted = stem in {'datatable_shop.ies', 'datatable_itembundle.ies', 'datatable_itemmake.ies', 'datatable_productitem.ies',
                              'datatable_makeitem.ies', 'datatable_farm_mixitem.ies', 'datatable_nquestset.ies', 'datatable_nqueststart.ies',
                              'datatable_nquestquit.ies', 'datatable_questcheckup.ies'} or re.fullmatch(r'datatable_monster(?:_[1-4])?\.ies', stem) or re.fullmatch(r'datatable_droptable_itembox\d+\.ies', stem) or name.startswith('mongentype_')
            if wanted:
                tables[name] = read_table(raw, text_errors='surrogateescape')['rows']
                provenance[name] = dict(archive=path.name, sha256=hashlib.sha256(raw).hexdigest(), rows=len(tables[name]))
    path = args.input_dir / 'dictionary.ipf'
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected[path.name]:
        raise ValueError('中文词典与快照不符')
    for name, raw in archive_entries(path):
        if name == 'dictionary_local.xml':
            values = collections.defaultdict(set)
            for ident, value in re.findall(rb'<Text ClassID="(\d+)" Text="([^"]*)"', raw):
                values[int(ident)].add(html.unescape(value.decode('utf-8')))
            dictionary = {i: next(iter(v)) for i, v in values.items() if len(v) == 1}
    conflicts = []
    items = extract(data, tables, dictionary, conflicts)
    result = dict(schema=1, profile_id=data['profile_id'], snapshot_date=data['snapshot_date'], tables=provenance,
                  skipped_conflicting_references=conflicts,
                  limitations='仅客户端显式获取关系；未解析服务端转盘奖池、脚本兑换、所有主线任务奖励或实时掉率。', items=items)
    (ROOT / 'data/client-database/item-sources.json.gz').write_bytes(gzip.compress(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode(), mtime=0))
    print(f'获取途径：{len(items):,} 种物品，{sum(map(len, items.values())):,} 条关联，{len(provenance)} 张表。')


if __name__ == '__main__':
    main()
