"""同步两个官网的活动与维护公告，更新当前活动页和首页。仅使用 Python 标准库。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import hashlib
from html import escape, unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.error import URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "assets/official-events.json"
TRANSLATIONS = ROOT / "assets/official-events.zh-CN.json"
TRANSLATION_CACHE = ROOT / "data/official-events.translation-cache.json"
TRANSLATION_TERMS = {
    "Event Period": "活动时间", "Who Can Participate": "参与条件",
    "How to Participate": "参与方式", "Stage Clear Rewards": "关卡通关奖励",
    "This Season's Hidden Reward": "本期隐藏奖励",
    "Daily Event Quest Completion Rewards": "每日活动任务完成奖励",
    "Additional Rewards by Quest Completion Count": "按任务完成次数发放的额外奖励",
    "Additional Rewards by Event Completion Count": "按活动完成次数发放的额外奖励",
    "Item": "道具", "Quantity": "数量", "Stage": "关卡",
    "Number of times completed": "完成次数", "NPC": "NPC",
    "Thank you.": "谢谢大家。", "Greetings, Pioneers.": "各位开拓者，大家好。",
    "imcGAMES": "imcGAMES",
}
START = "<!-- official-events:start -->"
END = "<!-- official-events:end -->"
MONTHS = {name.lower(): i for i, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1)}
MONTHS.update({name[:3]: number for name, number in list(MONTHS.items())})
EN_DATE = r"([A-Z][a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\s*,\s*(20\d{2})"
SOURCES = {
    "chuangtian": {
        "name": "创天服", "base": "https://ge.8yx.com",
        "lists": [f"https://ge.8yx.com/news/index?page={p}" for p in (1, 2, 3)],
    },
    "steam": {
        "name": "Steam 国际服", "base": "https://www.granadoespada.com",
        "lists": [f"https://www.granadoespada.com/page/newslist.php?c={c}&n={p}"
                  for c in (1, 2, 3) for p in (1, 2)],
    },
}


class Element:
    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    def text(self):
        parts = []
        stack = list(reversed(self.children))
        while stack:
            child = stack.pop()
            if isinstance(child, Element):
                if child.tag == "br":
                    parts.append(" ")
                else:
                    stack.extend(reversed(child.children))
            else:
                parts.append(child)
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    def first(self, *, tag=None, css_class=None, element_id=None):
        return next((node for node in self.walk()
                     if (not tag or node.tag == tag)
                     and (not css_class or css_class in node.attrs.get("class", "").split())
                     and (not element_id or node.attrs.get("id") == element_id)), None)

    def lines(self):
        if self.tag in {"script", "style"}:
            return []
        if self.tag == "tr":
            cells = [node.text() for node in self.children
                     if isinstance(node, Element) and node.tag in {"td", "th"}]
            return [" | ".join(cells)] if any(cells) else []
        if self.tag in {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6"}:
            return [self.text()] if self.text() else []
        result = []
        for child in self.children:
            if isinstance(child, Element):
                result.extend(child.lines())
            elif child.strip():
                result.append(re.sub(r"\s+", " ", child).strip())
        return result


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Element()
        self.stack = [self.root]
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input",
                       "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, text):
        self.stack[-1].children.append(text)


def fetch(url):
    request = Request(url, headers={"User-Agent": "GEQuestGuide/1.0 (+https://ge.ithome.me/)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as response:
                return response.read().decode("utf-8")
        except (URLError, TimeoutError, ConnectionError) as error:
            if attempt == 2:
                raise RuntimeError(f"官网请求失败，保留上次数据：{url}") from error
            time.sleep(attempt + 1)


def english_date(text):
    match = re.search(EN_DATE, text)
    if not match:
        return None
    month, day, year = match.groups()
    return date(int(year), MONTHS[month.lower()], int(day)).isoformat()


def parse_list(server, html):
    root = Document(html).root
    links = {}
    for node in root.walk():
        classes = node.attrs.get("class", "").split()
        if server == "chuangtian" and "news-item" in classes:
            title = node.first(css_class="news-title")
            href = node.attrs.get("href", "")
            if not title or not re.fullmatch(r"/news/detail\?id=\d+", href):
                raise ValueError("创天公告列表结构已变化")
            if re.search(r"活动|维护|奖励|礼包|林顿", title.text()):
                links[urljoin(SOURCES[server]["base"], href)] = title.text()
        elif server == "steam" and "news_list_box" in classes:
            title = node.first(css_class="news_title")
            number = node.attrs.get("data-value", "")
            if not title or not number.isdigit():
                raise ValueError("Steam 公告列表结构已变化")
            url = f"{SOURCES[server]['base']}/page/newsview.php?n={number}"
            links[url] = title.text()
    if not root.first(css_class="news-item" if server == "chuangtian" else "news_list_box"):
        raise ValueError(f"{server} 公告列表没有可识别条目，保留上次数据")
    return links


def parse_notice(server, url, html):
    root = Document(html).root
    body = root.first(css_class="dide") if server == "chuangtian" else root.first(element_id="article_text")
    title_area = root.first(css_class="texted") if server == "chuangtian" else root.first(element_id="top_title")
    title_node = title_area.first(tag="h1") if title_area else None
    if body is None or title_node is None or not title_node.text() or not body.text():
        raise ValueError(f"公告正文结构已变化：{url}")
    title = title_node.text()
    lines = body.lines()
    text = "\n".join(lines)
    published = None
    if server == "chuangtian":
        for line in reversed(lines):
            match = re.fullmatch(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", line)
            if match:
                published = date(*map(int, match.groups())).isoformat()
                break
    else:
        staff = root.first(element_id="staff")
        if staff:
            published = english_date(staff.text())
    kind = "maintenance" if re.search(r"维护|maintenance|patch notes|^version update\b", title, re.I) else "event"
    if kind == "event" and not re.search(r"活动|奖励|礼包|林顿|event|Event Period", title + " " + text, re.I):
        return None
    start = end = None
    if kind == "event" and server == "steam":
        period = re.search(r"Event Period\s+(.*?)(?:Who Can Participate|How to Participate|\Z)", text, re.I | re.S)
        if period:
            begins = re.search(r"\bFROM\b(.*?)(?=\bTO\b)", period[1], re.I | re.S)
            ends = re.findall(r"\bTO\b(.*?)(?=\bEXTENDED\b|\Z)", period[1], re.I | re.S)
            if begins and ends:
                start, end = english_date(begins[1]), english_date(ends[-1])
    elif kind == "event":
        period = re.search(r"活动时间[：:]?\s*(.*)", text)
        if period:
            dates = re.findall(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", period[1])
            if len(dates) == 2:
                start, end = (date(*map(int, parts)).isoformat() for parts in dates)
    if not (start and end and start <= end):
        start = end = None
    images = []
    for node in body.walk():
        if node.tag == "img":
            image = urljoin(url, node.attrs.get("src", ""))
            if urlsplit(image).scheme in {"http", "https"} and image not in images:
                images.append(image)
    digest = hashlib.sha256(json.dumps([title, published, lines, images], ensure_ascii=False).encode()).hexdigest()
    number = re.search(r"[?&](?:id|n)=(\d+)", url)[1]
    return {"id": f"official-{server}-{number}", "server": server, "title": title,
            "kind": kind, "url": url, "published": published, "start": start, "end": end,
            "lines": lines, "images": images, "sha256": digest}


def collect(previous, now, get=fetch):
    """先完整采集校验，任一请求失败时不改动已有文件。"""
    old = {notice["url"]: notice for notice in previous.get("notices", [])}
    discovered = {}
    jobs = [(server, url) for server, config in SOURCES.items() for url in config["lists"]]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for (server, _), html in zip(jobs, pool.map(get, [url for _, url in jobs])):
            for url in parse_list(server, html):
                discovered[url] = server
    cutoff = (now.date() - timedelta(days=90)).isoformat()
    for url, notice in old.items():
        if (notice["end"] and notice["end"] >= now.date().isoformat()) or (notice["published"] or notice["updated_at"][:10]) >= cutoff:
            discovered[url] = notice["server"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        urls = list(discovered)
        for url, html in zip(urls, pool.map(get, urls)):
            notice = parse_notice(discovered[url], url, html)
            if notice:
                prior = old.get(url)
                notice["updated_at"] = prior["updated_at"] if prior and prior["sha256"] == notice["sha256"] else now.isoformat(timespec="seconds")
                old[url] = notice
            else:
                old.pop(url, None)
    notices = sorted(old.values(), key=lambda n: (n["published"] or "", n["id"]), reverse=True)
    for server in SOURCES:
        if not any(n["server"] == server for n in notices):
            raise ValueError(f"{server} 没有采集到有效公告")
    return {"schema_version": 1, "synced_at": now.isoformat(timespec="seconds"), "notices": notices}


def with_translations(data, translations):
    """译文独立保存；仅在官网原文未变化时使用，防止修订公告沿用旧奖励。"""
    notices = []
    for notice in data["notices"]:
        translation = translations.get(notice["id"])
        if translation:
            if translation["source_sha256"] == notice["sha256"]:
                notice = {**notice, "translation": translation}
            else:
                notice = {**notice, "translation_outdated": True}
        notices.append(notice)
    return {**data, "notices": notices}


def auto_translate(data, translations, cache, *, get=fetch, limit=5000):
    """免费翻译新增及修订活动；缓存分段结果，失败时仍可发布最新官方原文。"""
    translations = dict(translations)
    used = 0

    def translate(text):
        nonlocal used
        if text in TRANSLATION_TERMS:
            return TRANSLATION_TERMS[text]
        if not re.search(r"[A-Za-z]", text) or re.search(EN_DATE, text):
            return text
        parts = []
        remaining = text
        while remaining:
            # MyMemory 单次 q 最多 500 UTF-8 字节，在单词边界拆分。
            chunk = remaining.encode()[:500].decode("utf-8", errors="ignore")
            if len(chunk) < len(remaining) and " " in chunk:
                chunk = chunk.rsplit(" ", 1)[0]
            remaining = remaining[len(chunk):].lstrip()
            if chunk in cache:
                parts.append(cache[chunk])
                continue
            if used + len(chunk) > limit:
                raise RuntimeError("本次免费翻译预算已用完，未完成的内容留待下次同步")
            used += len(chunk)
            url = "https://api.mymemory.translated.net/get?" + urlencode({
                "q": chunk, "langpair": "en|zh-CN", "mt": "1",
            })
            response = json.loads(get(url))
            if not isinstance(response, dict):
                raise ValueError("翻译接口响应格式不正确")
            body = response.get("responseData")
            if (response.get("responseStatus") != 200 or response.get("quotaFinished")
                    or not isinstance(body, dict)
                    or not isinstance(body.get("translatedText"), str)
                    or not body["translatedText"].strip()):
                raise ValueError("翻译接口不可用或免费额度已耗尽")
            translated = unescape(body["translatedText"]).strip()
            # 奖励、次数和属性数字不允许被翻译改变；不一致的段落保留英文。
            numbers = r"[+-]?\d+(?:[.,]\d+)*%?"
            if sorted(re.findall(numbers, chunk)) != sorted(re.findall(numbers, translated)):
                print("::warning::机器翻译改变了数字，该段保留英文")
                parts.append(chunk)
                continue
            cache[chunk] = translated
            parts.append(translated)
        return " ".join(parts)

    today = data["synced_at"][:10]
    cutoff = (date.fromisoformat(today) - timedelta(days=30)).isoformat()
    for notice in data["notices"]:
        if notice["server"] != "steam" or notice["kind"] != "event":
            continue
        if notice["end"] and notice["end"] < today:
            continue
        if not notice["end"] and (notice["published"] or "") < cutoff:
            continue
        prior = translations.get(notice["id"])
        if prior and prior["source_sha256"] == notice["sha256"]:
            continue
        try:
            title = translate(notice["title"])
            lines = []
            for line in notice["lines"]:
                if " | " in line:
                    cells = []
                    for cell in line.split(" | "):
                        translated = translate(cell)
                        if translated != cell and cell not in TRANSLATION_TERMS:
                            translated += f"（{cell}）"
                        cells.append(translated)
                    lines.append(" | ".join(cells))
                else:
                    prefix = "- " if line.startswith("- ") else ""
                    lines.append(prefix + translate(line.removeprefix("- ")))
            summary = "活动规则与奖励见下方机器译文，可展开英文原文核对。"
            if "参与方式" in lines:
                following = lines[lines.index("参与方式") + 1:]
                if following:
                    summary = following[0].removeprefix("- ")
                    if len(summary) > 160:
                        summary = summary[:160] + "…"
            translations[notice["id"]] = {
                "source_sha256": notice["sha256"], "title": title, "summary": summary,
                "lines": lines, "provider": "MyMemory", "translated_at": data["synced_at"],
            }
            print(f"已自动翻译 {notice['id']}")
        except (URLError, TimeoutError, ConnectionError, RuntimeError, ValueError) as error:
            print(f"::warning::自动翻译未完成（{notice['id']}）：{error}")
            break
    return translations


def activities(data):
    """只将有明确起止日期的活动纳入清单，维护公告按编号及区服逐项提取。"""
    result = {}
    for notice in reversed(data["notices"]):
        if notice["kind"] == "event" and notice["start"] and notice["end"]:
            translation = notice.get("translation", {})
            scope = re.search(r"【([^】]+)】", notice["title"])
            item = {"title": translation.get("title", notice["title"]), "scope": scope[1] if scope else SOURCES[notice["server"]]["name"],
                    "start": notice["start"], "end": notice["end"],
                    "description": translation.get("summary", "完整规则与奖励见下方官方公告。")}
            result[(notice["server"], item["scope"], item["title"])] = {**item, "server": notice["server"], "notice": notice["id"]}
        if notice["server"] != "chuangtian" or notice["kind"] != "maintenance" or not notice["published"]:
            continue
        scope = "适用区服见原文"
        items = []
        for line in notice["lines"]:
            heading = re.fullmatch(r"-+\s*【([^】]+)】\s*-+", line)
            if heading:
                scope = heading[1]
            elif re.match(r"游戏优化|---|温馨提示", line):
                scope = "适用区服见原文"
            elif re.match(r"\d+[.、]\s*", line):
                items.append([scope, re.sub(r"^\d+[.、]\s*", "", line)])
            elif items and line.startswith(("|", "丨")):
                items[-1][1] += " " + line.lstrip("|丨 ")
        for scope, text in items:
            if not re.search(r"活动|限时|通行证", text) or re.match(r"(?:维护后将)?关闭|商店下架|商城下架", text):
                continue
            matches = list(re.finditer(r"(?:(20\d{2})\s*[年./]\s*)?(\d{1,2})\s*[月./]\s*(\d{1,2})\s*日?", text))
            if len(matches) != 2:
                continue
            published = date.fromisoformat(notice["published"])
            first, last = matches
            year = int(first[1]) if first[1] else published.year
            start = date(year, int(first[2]), int(first[3]))
            if not first[1] and start < published - timedelta(days=180):
                start = start.replace(year=year + 1)
            end_year = int(last[1]) if last[1] else start.year + (int(last[2]) < start.month)
            end = date(end_year, int(last[2]), int(last[3]))
            if end < start:
                continue
            title = re.split(r"[，。（(]", text, maxsplit=1)[0]
            title = re.sub(r"^(?:开放|开启|上线|新一期)", "", title)
            item = {"title": title, "scope": scope, "start": start.isoformat(), "end": end.isoformat(),
                    "description": text, "server": notice["server"], "notice": notice["id"]}
            result[(notice["server"], scope, title)] = item
    return sorted(result.values(), key=lambda item: (item["end"], item["title"]))


def render_activities(data, *, home=False):
    today = data["synced_at"][:10]
    current = [item for item in activities(data) if item["end"] >= today]
    result = ['<section class="current-events" aria-labelledby="current-events-heading">',
              '<h2 id="current-events-heading">当前活动</h2>' if home else '<h2 id="current-events-heading">按服务器查看活动</h2>',
              '<p class="source-note">按官网公布的日期整理；开始和结束当天为维护切换日，实际开放以游戏内为准。</p>',
              '<div class="current-server-grid">']
    for server, config in SOURCES.items():
        rows = [item for item in current if item["server"] == server]
        result.extend([f'<section class="official-activity-group" id="current-{server}">',
                       f'<h3>{config["name"]}</h3>', '<ul class="current-activity-list">'])
        for item in rows:
            href = ('/current-events.html' if home else '') + '#' + item['notice']
            title = escape(item["title"])
            state = "即将开始" if today < item["start"] else "维护切换日" if today in (item["start"], item["end"]) else "进行中"
            result.append(f'<li data-official-activity data-start="{item["start"]}" data-end="{item["end"]}">'
                          f'<a class="current-activity-title" href="{href}">{title}</a>'
                          f'<span class="activity-state">{state}</span>'
                          f'<p class="activity-meta">{escape(item["scope"])} · {item["start"]} 至 {item["end"]}</p>')
            if not home:
                result.append(f'<p class="activity-description">{escape(item["description"])}</p>')
            result.append('</li>')
        result.append('</ul>')
        result.append(f'<p class="activity-empty source-note"{ " hidden" if rows else ""}>暂未发现有明确起止日期的当前活动，请核对最新维护公告。</p>')
        if home:
            result.append(f'<a class="current-all" href="/current-events.html#current-{server}">查看全部活动与公告</a>')
        result.append('</section>')
    result.extend(['</div>', '</section>'])
    return '\n'.join(result)


def render_notice_lines(lines):
    """保留公告小节与列表；把奖励表恢复为按关卡或 NPC 分组的表格。"""
    result = []
    headings = {
        "活动时间", "参与条件", "参与方式", "关卡通关奖励", "本期隐藏奖励",
        "每日活动任务完成奖励", "按任务完成次数发放的额外奖励", "按活动完成次数发放的额外奖励",
        "我也能享受秋天了！（Now I can enjoy autumn too!）",
        "保持警觉！（Keep Your Wits About You!）",
        "露西亚的神秘礼盒开启活动", "露西亚的冬季补给委托活动",
        "露西亚的神秘礼盒内容", "累计开箱奖励", "累计开箱奖励一览",
        "勋章", "抽奖奖励一览", "冬季代币商店兑换一览",
        "希耶拉票券商店", "希耶拉服装箱内容", "圣诞祝福手册",
        "宠物活动增益", "可掉落道具", "姿势书", "戒指箱", "经验卡与训练卡", "材料",
        "任务所需样本", "每日任务完成奖励", "累计任务完成奖励", "好感度奖励",
        "每周票券持有量排名奖励",
        "Event Period", "Who Can Participate", "How to Participate",
        "Stage Clear Rewards", "This Season's Hidden Reward",
        "Daily Event Quest Completion Rewards",
        "Additional Rewards by Quest Completion Count",
        "Additional Rewards by Event Completion Count",
    }
    index = 0
    while index < len(lines):
        line = lines[index]
        heading = line.removeprefix("- ")
        if (heading in headings or line.startswith((
                "- 每日任务奖励（", "- 每日活动任务完成奖励", "- 按任务完成次数",
                "- 按活动完成次数", "- 各 NPC 好感度达到上限", "- 全关卡通关额外奖励"))):
            result.append(f'<h5 class="notice-section-heading">{escape(heading)}</h5>')
        elif " | " in line:
            headers = line.split(" | ")
            rows = []
            ranked_rewards = headers[0] in {"Owned", "持有量排名"}
            # 官网奖励表不只合并首列：商店合并限购列，服装表合并适用角色列。
            group_column = (len(headers) - 1 if headers[-1] in {"Purchase Limit", "购买限额"}
                            and len(headers) == 4 else
                            1 if len(headers) == 3 and headers[1] in {"Equippable Character", "适用角色"}
                            else 0)
            index += 1
            while index < len(lines):
                if " | " in lines[index]:
                    cells = lines[index].split(" | ")
                elif ranked_rewards and not lines[index].startswith(("※", "- ")):
                    # 排名奖励表的续行只有道具名，沿用上一行的名次。
                    cells = [lines[index]]
                else:
                    break
                missing = max(0, len(headers) - len(cells))
                rows.append(cells[:group_column] + [""] * missing + cells[group_column:])
                index += 1
            grouped = len(headers) > 2 or ranked_rewards
            item_first = group_column != 0 or headers[0] in {"Item", "道具", "任务道具"}
            table_class = (' class="item-rewards"' if grouped and item_first else
                           ' class="grouped-rewards"' if grouped else '')
            result.append(f'<div class="table-wrap"><table{table_class}><thead><tr>'
                          + ''.join(f'<th scope="col">{escape(cell)}</th>' for cell in headers)
                          + '</tr></thead><tbody>')
            for row_index, cells in enumerate(rows):
                rendered_cells = []
                for column, cell in enumerate(cells):
                    rowspan = 1
                    if grouped and column == group_column:
                        if not cell:
                            continue
                        for following in rows[row_index + 1:]:
                            if following[group_column]:
                                break
                            rowspan += 1
                    span = f' rowspan="{rowspan}"' if rowspan > 1 else ''
                    bilingual = re.fullmatch(r'([^（]+)（([A-Za-z].*)）', cell)
                    if bilingual:
                        content = f'{escape(bilingual[1])}<span class="reward-original-name">{escape(bilingual[2])}</span>'
                    else:
                        content = escape(cell)
                    rendered_cells.append(f'<td{span}>{content}</td>')
                result.append('<tr>' + ''.join(rendered_cells) + '</tr>')
            result.append('</tbody></table></div>')
            continue
        elif line.startswith("- "):
            item = f'<li>{escape(line[2:])}</li>'
            if result and result[-1].endswith('</ul>'):
                result[-1] = result[-1][:-5] + item + '</ul>'
            else:
                result.append('<ul class="notice-instructions">' + item + '</ul>')
        else:
            result.append(f'<p>{escape(line)}</p>')
        index += 1
    return '\n'.join(result)


def render_archived_notice(notice):
    """原公告有跨行、跨列单元格，按导入时记录的表格范围还原。"""
    lines = notice["lines"]
    cursor = 0
    for table in notice["tables"]:
        start = table["start"]
        for line in lines[cursor:start]:
            yield f'<p>{escape(line)}</p>'
        cursor = start + table["rows"]
        yield '<div class="table-wrap"><table class="patch-table"><tbody>'
        for row, line in enumerate(lines[start:cursor]):
            tag = 'th' if row == 0 else 'td'
            cells = []
            for column, text in enumerate(line.split(' | ')):
                height, width = table["spans"].get(f'{row},{column}', (1, 1))
                attrs = f' rowspan="{height}"' if height > 1 else ''
                if width > 1:
                    attrs += f' colspan="{width}"'
                cells.append(f'<{tag}{attrs}>{escape(text)}</{tag}>')
            yield '<tr>' + ''.join(cells) + '</tr>'
        yield '</tbody></table></div>'
    for line in lines[cursor:]:
        yield f'<p>{escape(line)}</p>'
    for link in notice.get('related_links', []):
        yield f'<p><a href="{escape(link["url"])}">{escape(link["title"])}</a></p>'


def render(data, *, home=False):
    synced = datetime.fromisoformat(data["synced_at"]).astimezone(ZoneInfo("Asia/Singapore"))
    result = [START, render_activities(data, home=home),
              '<p class="source-note sync-note">每周三上午 09:20（北京时间／新加坡时间）检查官网。'
              f'最近成功同步：<time datetime="{escape(data["synced_at"])}">{synced:%Y-%m-%d %H:%M}</time>。'
              '</p>']
    if home:
        return '\n'.join([*result, END])
    result.extend(['<section id="official-events" class="official-events" aria-labelledby="official-events-heading">',
              '<h2 id="official-events-heading">官方公告与活动详情</h2>',
              '<p class="source-note">创天公告请区分奥修、雷波多等适用区服。已有中文翻译的 Steam 活动默认显示译文，可展开英文原文核对；'
              '未确认的道具译名保留英文，图片中的奖励请查看官方原图。活动调整与关闭信息也会出现在维护公告中。</p>',
              '<nav class="official-server-nav" aria-label="官方公告服务器">'
              '<a href="#official-chuangtian">创天服公告</a><a href="#official-steam">Steam 国际服公告</a></nav>'])
    today = synced.date().isoformat()
    for server, config in SOURCES.items():
        notices = [n for n in data["notices"] if n["server"] == server]
        events = [n for n in notices if n["kind"] == "event" and n["end"] and n["end"] >= today]
        maintenance = [n for n in notices if n["kind"] == "maintenance"]
        recent_cutoff = (synced.date() - timedelta(days=30)).isoformat()
        recent_events = events + [n for n in notices if n["kind"] == "event"
                                  and not n["end"] and (n["published"] or "") >= recent_cutoff]
        featured = recent_events + maintenance[:2]
        archive = [n for n in notices if n not in featured]
        result.extend([f'<section id="official-{server}" class="official-server">',
                       f'<h3>{config["name"]}</h3>',
                       f'<p class="source-note"><a href="{escape(config["lists"][0])}" target="_blank" rel="noopener">官方公告列表</a> · '
                       f'本页收录 {len(notices)} 篇公告，含历史记录。</p>'])
        for group, rows in (("近期活动公告", recent_events), ("最新维护与调整", maintenance[:2]), ("历史及更多公告", archive)):
            if not rows:
                continue
            if rows is archive:
                result.append(f'<details class="official-archive"><summary>{group}（{len(rows)}）</summary>')
            else:
                result.append(f'<h4>{group}</h4>')
            for notice in rows:
                translation = notice.get("translation")
                title = translation["title"] if translation else notice["title"]
                result.append(f'<details class="official-notice" id="{notice["id"]}"><summary><span>{escape(title)}</span>'
                              f'<span class="official-date">公告日期：{notice["published"] or "未标注"}</span></summary><div class="official-notice-body">')
                if notice["start"] and notice["end"]:
                    start, end = notice["start"], notice["end"]
                    state = "尚未开始" if today < start else "已结束" if today > end else "时段内，实际开放以服务器为准"
                    result.append(f'<p class="event-period"><strong>公告活动时段</strong>{start} 维护后至 {end} 维护前'
                                  f'<span class="event-status" data-start="{start}" data-end="{end}">按公告日期：{state}</span></p>')
                elif notice["kind"] == "event":
                    result.append('<p class="source-note">本条未提取到完整活动日期，请以原文为准。</p>')
                if translation:
                    result.append(f'<p class="notice-overview">{escape(translation["summary"])}</p>')
                    if guide := translation.get("guide"):
                        result.append(f'<p class="route-note"><a href="{escape(guide["url"], quote=True)}">'
                                      f'{escape(guide["title"])}</a></p>')
                    lines = translation["lines"]
                    # 多活动公告的参与条件可能出现在第二节，不能据此裁掉前文。
                    start = 1 if lines and lines[0] == "各位开拓者，大家好。" else 0
                    end = lines.index("谢谢大家。") if "谢谢大家。" in lines else len(lines)
                    result.append(render_notice_lines(lines[start:end]))
                    attribution = "MyMemory 机器翻译，可能存在误译" if translation.get("provider") == "MyMemory" else "社区中文整理"
                    result.append(f'<p class="source-note notice-attribution">{attribution} · '
                                  f'<a href="{escape(notice["url"])}" target="_blank" rel="noopener">以官方原文为准</a></p>')
                    result.append('<details class="official-original" lang="en"><summary lang="zh-CN">展开英文原文</summary>')
                    result.append(f'<p>{escape(notice["title"])}</p>')
                    result.append(render_notice_lines(notice["lines"]))
                    result.append('</details>')
                else:
                    result.append(f'<p class="official-source"><a href="{escape(notice["url"])}" target="_blank" rel="noopener">查看官方原文</a></p>')
                    if notice.get("translation_outdated"):
                        result.append('<p class="source-note">官网已修改本公告，中文翻译待更新，以下显示最新英文原文。</p>')
                    elif server == "steam" and notice["kind"] == "event":
                        result.append('<p class="source-note">中文翻译待补充，以下为英文原文。</p>')
                    if "tables" in notice:
                        result.extend(render_archived_notice(notice))
                    else:
                        result.extend(f'<p>{escape(line)}</p>' for line in notice["lines"])
                if notice["images"]:
                    result.append('<p class="source-note">公告原图（含部分奖励与规则）：</p><ul>')
                    result.extend(f'<li><a href="{escape(url)}" target="_blank" rel="noopener">官方原图 {i}</a></li>'
                                  for i, url in enumerate(notice["images"], 1))
                    result.append('</ul>')
                result.append('</div></details>')
            if rows is archive:
                result.append('</details>')
        result.append('</section>')
    result.extend(['</section>', END])
    return "\n".join(result)


def update_page(html, data, *, home=False):
    block = render(data, home=home)
    if START not in html or END not in html:
        raise ValueError("活动页缺少官方公告区域标记，停止更新以免覆盖正文")
    return html[:html.index(START)] + block + html[html.index(END) + len(END):]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-only", action="store_true", help="仅用已保存数据生成页面，不访问官网")
    args = parser.parse_args()
    previous = json.loads(DATA.read_text()) if DATA.exists() else {"notices": []}
    data = previous if args.render_only else collect(previous, datetime.now(ZoneInfo("Asia/Singapore")))
    translations = json.loads(TRANSLATIONS.read_text())
    if not args.render_only:
        cache = json.loads(TRANSLATION_CACHE.read_text())
        translations = auto_translate(data, translations, cache)
    localized = with_translations(data, translations)
    pages = {ROOT / name: update_page((ROOT / name).read_text(), localized, home=name == 'index.html')
             for name in ('current-events.html', 'index.html')}
    if not args.render_only:
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        TRANSLATIONS.write_text(json.dumps(translations, ensure_ascii=False, indent=2) + "\n")
        TRANSLATION_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n")
    for page, html in pages.items():
        page.write_text(html)
    print(f"已同步 {len(data['notices'])} 篇官方公告；同步时间 {data['synced_at']}")


if __name__ == "__main__":
    main()
