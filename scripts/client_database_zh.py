"""网站中文展示；原始快照不变，译文按完整原文匹配，不使用旧包装中的编号。"""
import json
from pathlib import Path
import re

TRANSLATIONS = json.loads((Path(__file__).resolve().parents[1] / 'data/client-database/zh-CN.json').read_text())
ENUMS = {
    'Gender': {'Female': '女', 'Male': '男', 'Both': '男女可选'},
    'Home': {'GranadoEspada': '新大陆', 'IMC': 'IMC'},
    'Create': {'Hire': '编入', 'Default': '初始创建', 'Unique': '特殊创建'},
    'ScoutType': {'Rare': '稀有角色', 'Quest': '任务编入', 'Normal': '普通角色', 'Accomplish': '成就编入'},
    'DamageType': {'PSY': '念力', 'FIRE': '火焰', 'LGHT': '雷电', 'ICE': '冰寒', 'WPN': '武器', 'TRUE': '真实伤害'},
    'ClassType': {'MELEE': '近战', 'MAGIC': '魔法', 'BUFF': '增益', 'SHOOT': '射击', 'HEAL': '治疗', 'BUILD': '建造', 'ETC': '其他',
                  'BUILD2': '建造', 'COUNTER': '反击', 'HYBRID': '混合', 'Update': '更新', 'Tip': '提示', 'Chat': '聊天',
                  'Barrackr': '兵营', 'Commander': '角色操作', 'AI': '行为控制', 'Key': '按键', 'Skill': '技能',
                  'Squad': '小队', 'Group': '队伍', 'Party': '家族党派', 'Item': '物品', 'Reinforce': '强化',
                  'Colony': '殖民地', 'Quest': '任务', 'auch_basic': '奥修'},
    'Continent': {'GranadoEspada': '新大陆', 'Orpesia': '奥佩西亚', 'WorldCrossColonyWar': '跨服殖民地战'},
    'GenType': {'Etc': '其他', 'Random': '随机', 'Lucifer': '路西法城'},
    'ItemClass': {'Accom': '勋章', 'Achi': '成就勋章', 'Party': '派对物品', 'Settle': '开拓物品', 'Prize': '奖品', 'Explore': '探索物品'},
    'Category2Name': {'ETC (ETC)': '其他', 'Vis': '银币'},
}
BOOLEAN_FIELDS = {'Tradable', 'Venderable', 'InfoView', 'AutoInspect', 'SaveWarp', 'LockWarp', 'EnablePK'}
TYPE_TOKENS = {'Rep': '可重复', 'Solo': '单人', 'Sqd': '小队', 'Day': '每日', 'Week': '每周', 'Month': '每月',
               'Hard': '困难', 'MISSION': '副本', 'PARTYWAR': '阵营战', 'CITY': '城市', 'TRUCEWORLD': '休战区域',
               'Barrack': '兵营', 'BATTLEFIELD': '战场', 'MISSION_HIDE': '隐藏副本', 'PARTYWAR_NOCHAT': '阵营战（禁用聊天）'}


def chinese(value, field='', kind=''):
    value = str(value).strip()
    # 旧标记的 ID 与当前词典无关；仅使用所包裹的完整文本匹配译文。
    value = re.sub(r'\(#\?\)\d+\(##\)(.*?)\(\?#\)', lambda m: TRANSLATIONS['texts'].get(m[1].strip(), m[1].strip()), value, flags=re.S)
    value = TRANSLATIONS['texts'].get(value, value)
    if 'NO_LOCAL_STRING' in value or re.search(r'(?:TWN|CHN|THI|RUS|JPN)_(?:ItemName|BuffDesc|Desc|Spec|Req)\w*|(?:Desc|Name)_Recipe_JPN\d+|stance_Desc_JPN\d+', value) or re.fullmatch(r'[?!\s]+', value):
        return '客户端未提供文本'
    if field in BOOLEAN_FIELDS:
        return {'TRUE': '是', 'FALSE': '否', 'YES': '是', 'NO': '否'}.get(value.upper(), value)
    if field == 'Rank' and value in ('A', 'B', 'C', 'S', 'SS'):
        return value + '档'
    if field == 'ReqToolTip' and value == 'Medal':
        return '勋章'
    if field == 'Desc' and kind == 'map' and re.fullmatch(r'[\w.]+', value, flags=re.A):
        return '内部地图说明（见原始字段）'
    if field == 'LWeaponType':
        return TRANSLATIONS['weapon_types'].get(value, '未指定' if value == '0' else '未解析武器类型（见原始字段）')
    if field == 'CharacterBuff':
        return TRANSLATIONS['character_buffs'].get(value, '角色增益（见原始字段）')
    if field == 'ClassType' and kind == 'item':
        return ''  # 本条 ItemClass 已提供中文类型，原代码在原始字段中保留。
    if field == 'Type':
        parts = []
        for token in value.split():
            if token in TYPE_TOKENS:
                parts.append(TYPE_TOKENS[token])
            elif re.fullmatch(r'Mcc[13]', token):
                parts.append('每人' + token[-1] + '角色')
            elif re.fullmatch(r'Rank\d+', token):
                parts.append('R' + token[4:])
        return ' · '.join(parts) or '其他类型（见原始字段）'
    value = ENUMS.get(field, {}).get(value, value)
    # 网站没有游戏运行时计算环境，不能将脚本模板误当实际效果。
    value = re.sub(r'\{%{1,2}.*?%{1,2}\}', '［动态效果由客户端计算］', value, flags=re.S)
    return value
