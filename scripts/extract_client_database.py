"""只读提取 Steam 信息中心相关表，保留区域定义、来源和未解析引用。"""
import argparse
import collections
import gzip
import hashlib
import html
import json
from pathlib import Path
import re

from client_resource_reader import archive_entries, read_table

ROOT = Path(__file__).resolve().parents[1]
KINDS = {'character': '角色', 'item': '物品', 'stance': '姿势', 'skill': '技能',
         'mission': '副本', 'raid': '野外首领', 'alchemy': '炼金', 'map': '地图', 'tip': '旧版操作提示'}
FIELDS = {
    'character': 'Name EngName JobDesc STR AGI CON DEX INT CHA Gender Home DefaultStance VeteranStance ExpertStance JobSkill CharacterBuff CharacterBuffLv Create CreationCard CollectCard',
    'item': 'ItemName EngName ItemClass Desc Spec ReqToolTip BuffDesc Category1Name Category2Name ClassType UseLv PromotionLv ItemLv BaseATK BaseDEF AR DEF Tradable Venderable InfoView',
    'stance': 'Name EngName Desc ToolTip ClassType ReqLv ReqPromotionLv LWeaponType SkillID1 SkillID2 SkillID3 SkillID4 SkillID5',
    'skill': 'Name EngName Desc TargetDesc ClassType DamageType SpendSP SpendHP SpendItemID SpendItemCount SpecDesc SpecDesc0 SpecDesc1 SpecDesc2 SpecDesc3 SpecDesc4 SpecDesc5 SpecDesc6 SpecDesc7 SpecDesc8 SpecDesc9 SpecDesc10 SpecDesc11 SpecDesc12 SpecDesc13 SpecDesc14 SpecDesc15',
    'mission': 'Name Desc Tip Type Map Npc Item_Enter Item_Play ReqAR ReqDR ReqPromotion MaxCount SuggestMin SuggestMax ReadyMsg DropItem Rulletlist PreProperty1 PreProperty2 PreProperty3 Property',
    'raid': 'Name MapName MapClassName Location TimeDesc BossLv BossAR BossDR BossClassID GenType Item_Request RewardItem AutoInspect',
    'alchemy': 'Name Rank Count',
    'map': 'Name EngName Desc Type WorldMapName Continent SaveWarp LockWarp EnablePK',
    'tip': 'ClassType Text',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', required=True, type=Path)
    parser.add_argument('--profile', required=True, type=Path)
    parser.add_argument('--snapshot-date', required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/client-database/steam.json.gz')
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text(encoding='utf-8'))
    tables, sources, dictionaries = {}, [], {}
    # Hash all six inputs before decoding anything. Never write into the client.
    archives = [args.input_dir / f'ies0000{i}.ipf' for i in range(6)]
    for path in archives:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if profile['dependencies']['ge/' + path.name] != sha:
            raise ValueError('客户端资源与选定档案不符：' + path.name)
        sources.append(dict(archive=path.name, sha256=sha))
    for path in archives:
        for name, raw in archive_entries(path):
            key = name.lower()
            if re.fullmatch(r'(?:steam/)?datatable_[a-z0-9_]+\.ies', key):
                tables[key] = (path.name, raw)
    for filename in ['dictionary00000.ipf', 'dictionary.ipf']:
        path = args.input_dir / filename
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if filename == 'dictionary00000.ipf' and profile['backup_resources']['ge/' + filename] != sha:
            raise ValueError('官方词典与选定档案不符')
        for name, raw in archive_entries(path):
            if name == 'dictionary_local.xml':
                encoding = 'utf-8' if filename == 'dictionary.ipf' else 'iso-8859-1'
                # The legacy English member contains literal game markup in attributes.
                values = collections.defaultdict(set)
                for ident, text in re.findall(rb'<Text ClassID="(\d+)" Text="([^"]*)"', raw):
                    values[int(ident)].add(html.unescape(text.decode(encoding)))
                dictionaries[filename] = {i: next(iter(v)) for i, v in values.items() if len(v) == 1}
                sources.append(dict(archive=filename, sha256=sha, member=name,
                                    member_sha256=hashlib.sha256(raw).hexdigest(),
                                    conflicting_ids=sum(len(v) > 1 for v in values.values())))
    missing, english_fallback = set(), set()
    dictionary = dictionaries['dictionary.ipf']
    def resolve(value):
        if not isinstance(value, str):
            return int(value) if value == int(value) else value
        def replace(match):
            ident = int(match[1])
            if ident in dictionary:
                return dictionary[ident]
            if ident in dictionaries['dictionary00000.ipf']:
                english_fallback.add(ident)
                return dictionaries['dictionary00000.ipf'][ident]
            missing.add(ident)
            return '[字典缺失:' + str(ident) + ']'
        return re.sub(r'<\$>(\d+)</>', replace, value)
    records, table_sources = [], []
    for table, (archive, raw) in sorted(tables.items()):
        stem = Path(table).stem.removeprefix('datatable_')
        kind = {'job': 'character', 'stance': 'stance', 'skill': 'skill', 'missionlist': 'mission',
                'raid_respawntime': 'raid', 'alchemy': 'alchemy', 'map': 'map', 'info': 'tip'}.get(stem)
        if kind is None and (stem == 'item' or stem.startswith('item_')):
            kind = 'item'
        if not kind:
            continue
        # One head item's unused description contains legacy Korean bytes. Preserve it
        # with a per-field CP949 fallback; the IES structure remains strictly checked.
        parsed = read_table(raw, text_errors='surrogateescape')
        if kind == 'item' and parsed['rows'] and 'ItemName' not in parsed['rows'][0]:
            continue
        table_sources.append(dict(table=table, archive=archive, sha256=parsed['sha256'], rows=len(parsed['rows'])))
        for row in parsed['rows']:
            fields, legacy = {}, []
            for field in FIELDS[kind].split():
                if field not in row or row[field] in ('', 'None', 'none', 'N/A'):
                    continue
                value = row[field]
                if isinstance(value, str) and any(0xdc80 <= ord(c) <= 0xdcff for c in value):
                    value = value.encode('utf-8', 'surrogateescape').decode('cp949')
                    legacy.append(field)
                fields[field] = resolve(value)
            ident = row['_row_id']
            name = fields.get('ItemName') or fields.get('Name') or fields.get('Text') or row.get('ClassName') or str(ident)
            if kind == 'tip':
                name = re.sub(r'^\[[^]]*\]', '', name).strip()[:42]
            visible = row.get('InfoView') == 'TRUE' if kind == 'item' else row.get('AutoInspect') != 'NO'
            records.append(dict(key=f"steam-{table.replace('/', '-').removesuffix('.ies')}-{ident}",
                                id=ident, kind=kind, name=name, code=row.get('ClassName', ''),
                                table=table, visible=visible, fields=fields,
                                dictionary_ids=sorted({int(i) for v in row.values() if isinstance(v, str)
                                                       for i in re.findall(r'<\$>(\d+)</>', v)}),
                                legacy_decoded_fields=legacy))
    # Add the character recruitment information actually used by the centre's NPC list.
    _, npc_raw = tables['datatable_npclist.ies']
    npc = {r['ClassName']: r for r in read_table(npc_raw)['rows']}
    table_sources.append(dict(table='datatable_npclist.ies', archive=tables['datatable_npclist.ies'][0],
                              sha256=hashlib.sha256(npc_raw).hexdigest(), rows=len(npc)))
    for record in records:
        if record['kind'] == 'character' and record['code'] in npc:
            record['fields'].update({k: resolve(v) for k, v in npc[record['code']].items()
                                     if k in ('StartQuest', 'ScoutType', 'EndQuestProperty', 'EndQuestComplete', 'PieceCount', 'Rank')
                                     and v not in ('', 'None', 'none')})
    ui_file = args.input_dir / 'info-center-ui.json'
    ui_sources = [{k: row[k] for k in ('archive', 'name', 'sha256')}
                  for row in json.loads(ui_file.read_text())] if ui_file.exists() else []
    result = dict(schema=1, server='steam', snapshot_date=args.snapshot_date,
                  profile_id=profile['id'], product_version=profile['product_version'],
                  dictionary_origin='当前安装的玩家汉化覆盖词典；非官方中文翻译',
                  archive_order=[p.name for p in archives], sources=sources, tables=table_sources,
                  information_center_ui_sources=ui_sources,
                  categories=KINDS, counts=dict(collections.Counter(r['kind'] for r in records)),
                  missing_dictionary_ids=sorted(missing), english_fallback_ids=sorted(english_fallback),
                  records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(gzip.compress(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode(), mtime=0))
    print(json.dumps({k: result[k] for k in ['profile_id', 'counts', 'missing_dictionary_ids', 'english_fallback_ids']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
