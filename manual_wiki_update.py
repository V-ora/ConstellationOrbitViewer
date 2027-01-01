# -*- coding: utf-8 -*-
"""卫星百科本地手动更新接口（纯本地、无反爬绕过、人工确认后写入）。

为什么这样设计：
  · sat.huijiwiki.com 对直接 HTTP 脚本请求返回 403（Cloudflare 保护），
    本工具不做任何反爬绕过，也不使用无头浏览器或第三方镜像。
  · 由你在自己的正常浏览器中打开「星网」「千帆星座」词条或 api.php JSON，
    确认页面内容无误后按 Ctrl+S 保存（或直接复制页面源码/JSON），
    再通过本工具解析、逐项预览差异、人工勾选确认后写入 cache/launches_auto.json。

用法：
  python manual_wiki_update.py                    # 一键模式：打开可见 Edge 读取词条 → 预览差异 → 确认更新
  python manual_wiki_update.py --web              # 启动本地 Web 控制台（拖拽/粘贴导入）
  python manual_wiki_update.py --no-browser       # 启动本地 Web 控制台但不自动开浏览器
  python manual_wiki_update.py --port 18765       # 指定本地 Web 端口
  python manual_wiki_update.py --scan             # 扫描 cache/wiki_inbox 并预览差异
  python manual_wiki_update.py --scan --apply     # 扫描并直接写入（新增 + 补空字段）
  python manual_wiki_update.py --file a.json b.html --apply
"""
import argparse
import base64
import datetime
import hashlib
import html as html_lib
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CACHE_DIR = os.path.join(HERE, "cache")
INBOX_DIR = os.path.join(CACHE_DIR, "wiki_inbox")
BACKUP_DIR = os.path.join(CACHE_DIR, "backups")
AUTO_PATH = os.path.join(CACHE_DIR, "launches_auto.json")
WATCH_PATH = os.path.join(CACHE_DIR, "wiki_watch.json")
COSPAR_PATH = os.path.join(CACHE_DIR, "wiki_cospar.json")
MAX_BODY_BYTES = 20 * 1024 * 1024  # 20 MB

WIKI_META = {
    "gw": {
        "label": "中国星网（星网）",
        "page": "星网",
        "sections": ("业务星", "试验星"),
        "wiki_url": "https://sat.huijiwiki.com/wiki/%E6%98%9F%E7%BD%91",
        "api_url": "https://sat.huijiwiki.com/api.php?action=parse&page=%E6%98%9F%E7%BD%91&format=json&prop=text",
    },
    "qianfan": {
        "label": "千帆星座",
        "page": "千帆星座",
        "sections": ("组网星", "业务星"),
        "wiki_url": "https://sat.huijiwiki.com/wiki/%E5%8D%83%E5%B8%86%E6%98%9F%E5%BA%A7",
        "api_url": "https://sat.huijiwiki.com/api.php?action=parse&page=%E5%8D%83%E5%B8%86%E6%98%9F%E5%BA%A7&format=json&prop=text",
    },
}

FIELDS = ("mission", "time", "rocket", "site", "dev", "orbit")
FIELD_LABELS = {
    "mission": "任务/组次",
    "time": "发射时间",
    "rocket": "运载火箭",
    "site": "发射场",
    "dev": "研制方",
    "orbit": "轨道",
}

SITE_KEYS = ("文昌", "太原", "西昌", "酒泉", "海南商发", "海商", "东方航天港",
             "南海", "黄海", "海上", "烟台", "海阳")
ROCKET_KEYS = ("长征", "朱雀", "引力", "捷龙", "快舟", "双曲线", "天龙", "力箭")
DEV_HDR_RE = re.compile(r"研发机构|研制单位|研发单位|研制方|制造方")
HDR_HINT_RE = re.compile(r"名称|中文名|序号|发射次数|任务")
COSPAR_RE = re.compile(r"\b(\d{4}-\d{3})[A-Z]?\b")
TIME_RE_1 = re.compile(r"^(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}[:：]\d{2})?")
TIME_RE_2 = re.compile(r"^(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2})时(\d{1,2})分?")
TIME_RE_3 = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}[:：]\d{2})")
REF_SUP_RE = re.compile(r"<sup[^>]*class=[\"'][^\"']*reference[^\"']*[\"'][^>]*>.*?</sup>", re.S | re.I)
BRACKET_REF_RE = re.compile(r"\[\s*(?:\d+|注\s*\d+)\s*\]")
TAG_RE = re.compile(r"<[^>]+>")


def _read_text_auto(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json_atomic(path, obj, compact=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _strip_tags(s):
    s = REF_SUP_RE.sub("", s or "")
    s = TAG_RE.sub("", s)
    s = html_lib.unescape(s)
    s = BRACKET_REF_RE.sub("", s)
    s = s.replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _norm_time(s):
    s = (s or "").strip()
    m = TIME_RE_2.match(s)
    if m:
        return "%s-%02d-%02d %02d:%02d" % (
            m.group(1), int(m.group(2)), int(m.group(3)),
            int(m.group(4)), int(m.group(5)))
    m = TIME_RE_1.match(s)
    if m:
        out = "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
        if m.group(4):
            hh, mm = m.group(4).replace("：", ":").split(":")
            out += " %02d:%s" % (int(hh), mm)
        return out
    m = TIME_RE_3.match(s)
    if m:
        hh, mm = m.group(4).replace("：", ":").split(":")
        return "%s-%02d-%02d %02d:%s" % (
            m.group(1), int(m.group(2)), int(m.group(3)), int(hh), mm)
    return ""


def extract_wiki_payload(text):
    """兼容 api.php JSON（v1/v2）、完整保存网页 HTML、或直接粘贴的 HTML 片段。
    返回 (html_str, title_hint, fmt_name)。
    """
    raw = (text or "").strip()
    if raw.startswith("\ufeff"):
        raw = raw.lstrip("\ufeff").strip()
    if not raw:
        return "", "", "empty"
    if raw.startswith("{"):
        try:
            obj = json.loads(raw)
        except Exception:
            obj = None
        if isinstance(obj, dict):
            parse = obj.get("parse")
            if isinstance(parse, dict):
                title = str(parse.get("title") or "")
                t = parse.get("text")
                if isinstance(t, dict):
                    t = t.get("*") or ""
                if isinstance(t, str) and t.strip():
                    return t, title, "api.php JSON"
    # HTML 文档：尝试提取 <title> / <h1> 作为识别线索
    title_hint = ""
    m_h1 = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S | re.I)
    if m_h1:
        title_hint = _strip_tags(m_h1.group(1))
    if not title_hint:
        m_t = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
        if m_t:
            title_hint = _strip_tags(m_t.group(1))
    return raw, title_hint, "HTML"


def detect_group(filename, title_hint, html_text, forced=""):
    """识别输入属于 gw（星网）还是 qianfan（千帆星座）。"""
    if forced in WIKI_META:
        return forced
    fn = (filename or "").lower()
    th = (title_hint or "").lower()
    for text in (th, fn):
        if "千帆" in text or "qianfan" in text or "g60" in text or "spacesail" in text:
            return "qianfan"
        if "星网" in text or "国网" in text or "guowang" in text or re.search(r"(^|[^a-z])gw([^a-z]|$)", text):
            return "gw"
    plain = _strip_tags(html_text[:80000]) if len(html_text) > 80000 else _strip_tags(html_text)
    qf_hits = len(re.findall(r"千帆极轨\d+组", plain))
    gw_hits = len(re.findall(r"卫星互联网(?:低轨|技术试验)", plain))
    if qf_hits and qf_hits >= gw_hits:
        return "qianfan"
    if gw_hits:
        return "gw"
    return ""


class _TableGridParser(HTMLParser):
    """解析单个 HTML <table>，正确展开 rowspan / colspan，防止研发机构列错位。"""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.rows = []
        self._in_tr = False
        self._in_cell = False
        self._cur_row = None
        self._buf = []
        self._rowspan = 1
        self._colspan = 1
        self._is_hdr = False
        self._skip_depth = 0
        self._nested_table = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        ad = dict((k.lower(), v or "") for k, v in attrs)
        if tag == "table":
            if self._in_tr:
                self._nested_table += 1
            return
        if self._nested_table > 0:
            return
        if tag == "sup" and "reference" in ad.get("class", "").lower():
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            if tag == "sup":
                self._skip_depth += 1
            return
        if tag == "tr":
            self._in_tr = True
            self._cur_row = []
        elif tag in ("td", "th") and self._in_tr:
            self._in_cell = True
            self._is_hdr = (tag == "th")
            self._buf = []
            try:
                self._rowspan = max(1, int(ad.get("rowspan") or "1"))
            except ValueError:
                self._rowspan = 1
            try:
                self._colspan = max(1, int(ad.get("colspan") or "1"))
            except ValueError:
                self._colspan = 1
        elif tag == "br" and self._in_cell:
            self._buf.append(" ")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "table" and self._nested_table > 0:
            self._nested_table -= 1
            return
        if self._nested_table > 0:
            return
        if tag == "sup" and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag in ("td", "th") and self._in_cell:
            txt = _strip_tags("".join(self._buf))
            self._cur_row.append((txt, self._rowspan, self._colspan, self._is_hdr))
            self._in_cell = False
            self._buf = []
        elif tag == "tr" and self._in_tr:
            if self._cur_row:
                self.rows.append(self._cur_row)
            self._in_tr = False
            self._cur_row = None

    def handle_data(self, data):
        if self._in_cell and self._skip_depth == 0 and self._nested_table == 0:
            self._buf.append(data)

    def handle_entityref(self, name):
        if self._in_cell and self._skip_depth == 0 and self._nested_table == 0:
            self._buf.append("&%s;" % name)

    def handle_charref(self, name):
        if self._in_cell and self._skip_depth == 0 and self._nested_table == 0:
            self._buf.append("&#%s;" % name)

    def expand(self):
        """把 rows 展开成等宽二维网格 [(text, is_hdr), ...]。"""
        grid = []
        spans = {}  # col_idx -> [text, is_hdr, remaining_rows]
        for raw_row in self.rows:
            row = []
            c = 0
            def _drain():
                nonlocal c
                while c in spans:
                    t, h, rem = spans[c]
                    row.append((t, h))
                    if rem <= 1:
                        del spans[c]
                    else:
                        spans[c] = [t, h, rem - 1]
                    c += 1
            for txt, rs, cs, is_hdr in raw_row:
                _drain()
                for _ in range(cs):
                    row.append((txt, is_hdr))
                    if rs > 1:
                        spans[c] = [txt, is_hdr, rs - 1]
                    c += 1
            _drain()
            grid.append(row)
        return grid


def _extract_tables(html_block):
    """提取块内顶层 <table>...</table> 字符串。"""
    tables = []
    depth = 0
    start = None
    for m in re.finditer(r"<(/?)table\b[^>]*>", html_block, re.I):
        is_close = bool(m.group(1))
        if not is_close:
            if depth == 0:
                start = m.start()
            depth += 1
        else:
            if depth > 0:
                depth -= 1
                if depth == 0 and start is not None:
                    tables.append(html_block[start:m.end()])
                    start = None
    return tables


def parse_wiki_page(html_text, gkey):
    """解析单个卫星百科词条 HTML，严格归入指定 gkey（gw / qianfan）。
    修复 server.parse_wiki_launches 在单页导入时「千帆-业务星」可能被误归 gw 的问题，
    同时正确展开表格 rowspan / colspan。
    """
    if gkey not in WIKI_META:
        return []
    sections = WIKI_META[gkey]["sections"]
    parts = re.split(r"<h[23][^>]*>(.*?)</h[23]>", html_text, flags=re.S | re.I)
    rows = []
    seen = {}

    for i in range(1, len(parts) - 1, 2):
        title = _strip_tags(parts[i])
        if not any(s in title for s in sections):
            continue
        body = parts[i + 1]
        for tbl_html in _extract_tables(body):
            parser = _TableGridParser()
            try:
                parser.feed(tbl_html)
                parser.close()
            except Exception:
                continue
            grid = parser.expand()
            dev_idx = None
            for cell_pairs in grid:
                raw = [t for t, _ in cell_pairs]
                joined = " ".join(raw)
                # 识别表头并记录「研发机构 / 研制单位」列号
                if DEV_HDR_RE.search(joined) and HDR_HINT_RE.search(joined):
                    for j, c in enumerate(raw):
                        if DEV_HDR_RE.search(c):
                            dev_idx = j
                            break
                    continue
                if all(h for _, h in cell_pairs) and len(cell_pairs) >= 3:
                    continue
                cells = [c for c in raw if c]
                if len(cells) < 4:
                    continue
                cos = None
                for c in cells:
                    m = COSPAR_RE.search(c)
                    if m:
                        cos = m.group(1)
                        break
                if not cos:
                    continue
                row = {"cospar": cos, "mission": "", "rocket": "", "time": "",
                       "site": "", "orbit": "", "dev": ""}
                if dev_idx is not None and dev_idx < len(raw):
                    dval = raw[dev_idx].strip()
                    if dval not in ("—", "-", "未知", "待定"):
                        row["dev"] = dval
                for c in cells:
                    t = _norm_time(c)
                    if t and not row["time"]:
                        row["time"] = t
                        continue
                    if any(k in c for k in ROCKET_KEYS) and (not row["rocket"] or len(c) > len(row["rocket"])):
                        row["rocket"] = c
                        continue
                    if any(k in c for k in SITE_KEYS) and not row["site"] and not c.startswith("发射"):
                        row["site"] = c
                        continue
                if not row["mission"]:
                    for c in cells:
                        if re.match(r"^\d+$", c):
                            continue
                        if len(c) >= 4 and not re.search(r"\d{4}-\d{3}", c[:4]):
                            row["mission"] = c
                            break
                # 同一页若重复出现同 COSPAR，保留字段更全的一条
                if cos in seen:
                    prev = rows[seen[cos]]
                    for k in FIELDS:
                        if row.get(k) and not prev.get(k):
                            prev[k] = row[k]
                else:
                    seen[cos] = len(rows)
                    rows.append(row)
    return rows


def load_auto():
    d = _read_json(AUTO_PATH, {})
    if not isinstance(d, dict):
        d = {}
    for k in WIKI_META:
        if not isinstance(d.get(k), list):
            d[k] = []
    return d


def build_diff(parsed_by_group, current_auto=None):
    """对比解析结果与当前 cache/launches_auto.json。
    返回结构化 diff：
      added:   新增批次 [{group, cospar, row}]
      filled:  已有批次补空字段 [{group, cospar, field, old, new, mission}]
      changed: 已有批次非空字段差异 [{group, cospar, field, old, new, mission}]
    """
    auto = current_auto if current_auto is not None else load_auto()
    added, filled, changed = [], [], []
    for gk, rows in parsed_by_group.items():
        if gk not in WIKI_META or not rows:
            continue
        cur_map = {str(r.get("cospar") or ""): r for r in (auto.get(gk) or [])}
        for r in rows:
            cs = str(r.get("cospar") or "")
            if not cs:
                continue
            old = cur_map.get(cs)
            if old is None:
                added.append({"group": gk, "cospar": cs, "row": r})
                continue
            mission = old.get("mission") or r.get("mission") or ""
            for f in FIELDS:
                nv = (r.get(f) or "").strip()
                ov = (old.get(f) or "").strip()
                if not nv:
                    continue
                if not ov:
                    filled.append({"group": gk, "cospar": cs, "field": f,
                                   "old": "", "new": nv, "mission": mission})
                elif ov.replace(" ", "") != nv.replace(" ", ""):
                    changed.append({"group": gk, "cospar": cs, "field": f,
                                    "old": ov, "new": nv, "mission": mission})
    return {"added": added, "filled": filled, "changed": changed}


def apply_changes(parsed_by_group, selected_added=None, selected_filled=None,
                  selected_changed=None, default_apply_changed=False):
    """按用户勾选把更改写入 cache/launches_auto.json，并备份 + 更新 wiki_watch/cospar。
    selected_* 为 None 表示「全选该类别」（changed 仅在 default_apply_changed=True 时全选）。
    """
    auto = load_auto()
    diff = build_diff(parsed_by_group, auto)

    add_keys = (set(selected_added) if selected_added is not None
                else {f"{x['group']}|{x['cospar']}" for x in diff["added"]})
    fill_keys = (set(selected_filled) if selected_filled is not None
                 else {f"{x['group']}|{x['cospar']}|{x['field']}" for x in diff["filled"]})
    chg_keys = (set(selected_changed) if selected_changed is not None
                else ({f"{x['group']}|{x['cospar']}|{x['field']}" for x in diff["changed"]}
                      if default_apply_changed else set()))

    n_add = n_fill = n_chg = 0
    for item in diff["added"]:
        key = f"{item['group']}|{item['cospar']}"
        if key not in add_keys:
            continue
        auto.setdefault(item["group"], []).append(dict(item["row"]))
        n_add += 1

    idx = {}
    for gk in WIKI_META:
        idx[gk] = {str(r.get("cospar") or ""): r for r in auto.get(gk, [])}

    for item in diff["filled"]:
        key = f"{item['group']}|{item['cospar']}|{item['field']}"
        if key not in fill_keys:
            continue
        row = idx[item["group"]].get(item["cospar"])
        if row is not None:
            row[item["field"]] = item["new"]
            n_fill += 1

    for item in diff["changed"]:
        key = f"{item['group']}|{item['cospar']}|{item['field']}"
        if key not in chg_keys:
            continue
        row = idx[item["group"]].get(item["cospar"])
        if row is not None:
            row[item["field"]] = item["new"]
            n_chg += 1

    if not (n_add or n_fill or n_chg):
        return {"ok": True, "added": 0, "filled": 0, "changed": 0, "backup": "",
                "message": "没有勾选项需要写入"}

    # 按 COSPAR 排序保持整洁
    for gk in WIKI_META:
        auto[gk] = sorted(auto.get(gk, []), key=lambda r: str(r.get("cospar") or ""))

    # 写入前自动备份（本地保留，不进 git）
    backup_path = ""
    if os.path.isfile(AUTO_PATH):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(BACKUP_DIR, f"launches_auto_{stamp}.json")
        shutil.copy2(AUTO_PATH, backup_path)

    _write_json_atomic(AUTO_PATH, auto, compact=True)

    # 同步更新 wiki_watch.json / wiki_cospar.json（与 wiki_watch.py 同结构）
    now = time.time()
    iso_now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    watch = _read_json(WATCH_PATH, {})
    if not isinstance(watch, dict):
        watch = {}
    all_cos = set(watch.get("cospar") or [])
    for gk in WIKI_META:
        for r in auto.get(gk, []):
            if r.get("cospar"):
                all_cos.add(str(r["cospar"]))
    watch["cospar"] = sorted(all_cos)
    watch["updated"] = iso_now
    watch["source"] = "manual-local"
    pages = watch.setdefault("pages", {})
    for gk in parsed_by_group:
        if gk in WIKI_META and parsed_by_group[gk]:
            st = pages.setdefault(gk, {})
            st["last_check"] = now
            st["last_attempt"] = now
            st["last_manual_import"] = iso_now
    _write_json_atomic(WATCH_PATH, watch, compact=False)
    _write_json_atomic(COSPAR_PATH, {"updated": iso_now, "cospar": sorted(all_cos)}, compact=False)

    return {
        "ok": True,
        "added": n_add,
        "filled": n_fill,
        "changed": n_chg,
        "backup": backup_path,
        "counts": {k: len(auto.get(k, [])) for k in WIKI_META},
        "message": f"已写入 cache/launches_auto.json：新增 {n_add}、补空 {n_fill}、覆盖 {n_chg}",
    }


def list_inbox_files():
    os.makedirs(INBOX_DIR, exist_ok=True)
    out = []
    for name in sorted(os.listdir(INBOX_DIR)):
        if not name.lower().endswith((".json", ".html", ".htm", ".txt")):
            continue
        p = os.path.join(INBOX_DIR, name)
        if os.path.isfile(p):
            st = os.stat(p)
            out.append({
                "name": name,
                "path": p,
                "size": st.st_size,
                "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
    return out


def parse_sources(items):
    """items: [{name, content, group?}] → (parsed_by_group, report_list)"""
    merged = {}
    reports = []
    for it in items:
        name = str(it.get("name") or "粘贴内容")
        content = str(it.get("content") or "")
        forced = str(it.get("group") or "")
        html_text, title_hint, fmt = extract_wiki_payload(content)
        if not html_text:
            reports.append({"name": name, "ok": False, "fmt": fmt, "group": "",
                            "count": 0, "error": "内容为空"})
            continue
        gk = detect_group(name, title_hint, html_text, forced)
        if not gk:
            reports.append({"name": name, "ok": False, "fmt": fmt, "group": "",
                            "count": 0, "error": "无法自动判断属于星网还是千帆，请手动选择词条"})
            continue
        rows = parse_wiki_page(html_text, gk)
        if not rows:
            reports.append({"name": name, "ok": False, "fmt": fmt, "group": gk,
                            "count": 0, "error": "未解析到发射记录（可能保存的是错误页或验证页，请在浏览器确认正文已加载）"})
            continue
        # 合并同组来源
        cur = merged.setdefault(gk, [])
        by_cos = {r["cospar"]: r for r in cur}
        for r in rows:
            old = by_cos.get(r["cospar"])
            if old is None:
                cur.append(r)
                by_cos[r["cospar"]] = r
            else:
                for f in FIELDS:
                    if r.get(f) and not old.get(f):
                        old[f] = r[f]
        reports.append({"name": name, "ok": True, "fmt": fmt, "group": gk,
                        "count": len(rows), "title": title_hint})
    return merged, reports


def run_check_launch_wiki():
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", os.path.join(HERE, "check_launch_wiki.py")],
            cwd=HERE, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace"
        )
        return {"ok": proc.returncode == 0, "output": (proc.stdout + proc.stderr).strip()}
    except Exception as e:
        return {"ok": False, "output": str(e)}


def run_rebuild_charts():
    logs = []
    for script in ("make_qf_html.py", "make_gw_html.py"):
        p = subprocess.run(
            [sys.executable, "-X", "utf8", os.path.join(HERE, script)],
            cwd=HERE, capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace"
        )
        logs.append(f"=== {script} (exit {p.returncode}) ===\n{(p.stdout + p.stderr).strip()}")
        if p.returncode != 0:
            return {"ok": False, "output": "\n\n".join(logs)}
    return {"ok": True, "output": "\n\n".join(logs)}


def run_git_push_launches():
    """仅暂存并提交 cache/launches_auto.json，推送到 main 与 v3（不强推、不碰其他改动）。"""
    git = shutil.which("git")
    if not git:
        for cand in (r"D:\Git\cmd\git.exe", r"C:\Program Files\Git\cmd\git.exe"):
            if os.path.isfile(cand):
                git = cand
                break
    if not git:
        return {"ok": False, "output": "未找到 git 可执行文件"}

    def _git(*args):
        return subprocess.run(
            [git, "-C", HERE, *args],
            capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace"
        )

    logs = []
    st = _git("status", "--short", "--", "cache/launches_auto.json")
    logs.append("$ git status --short -- cache/launches_auto.json\n" + (st.stdout + st.stderr).strip())
    if not st.stdout.strip():
        return {"ok": True, "output": "\n".join(logs) + "\n\ncache/launches_auto.json 无未提交改动，跳过推送。"}

    add = _git("add", "--", "cache/launches_auto.json")
    if add.returncode != 0:
        return {"ok": False, "output": (add.stdout + add.stderr).strip()}

    msg = "wiki(manual): update launches_auto.json (%s)" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cm = _git("commit", "--only", "-m", msg, "--", "cache/launches_auto.json")
    logs.append("$ git commit --only cache/launches_auto.json\n" + (cm.stdout + cm.stderr).strip())
    if cm.returncode != 0:
        return {"ok": False, "output": "\n\n".join(logs)}

    br = (_git("rev-parse", "--abbrev-ref", "HEAD").stdout or "").strip()
    targets = ["HEAD:refs/heads/main"]
    if br and br != "main":
        targets.append(f"HEAD:refs/heads/{br}")
    ps = _git("push", "origin", *targets)
    logs.append(f"$ git push origin {' '.join(targets)}\n" + (ps.stdout + ps.stderr).strip())
    return {"ok": ps.returncode == 0, "output": "\n\n".join(logs)}


def _make_html(csrf_token):
    auto = load_auto()
    gw_url = WIKI_META["gw"]["wiki_url"]
    gw_api = WIKI_META["gw"]["api_url"]
    qf_url = WIKI_META["qianfan"]["wiki_url"]
    qf_api = WIKI_META["qianfan"]["api_url"]
    inbox_esc = html_lib.escape(INBOX_DIR)
    auto_esc = html_lib.escape(AUTO_PATH)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>卫星百科本地手动更新接口</title>
<style>
  :root {{
    --bg:#f4f6fb; --card:#ffffff; --bd:#dce2ee; --tx:#172033; --mut:#64748b;
    --pri:#2563eb; --pri-h:#1d4ed8; --ok:#15803d; --ok-bg:#dcfce7;
    --warn:#b45309; --warn-bg:#fef3c7; --err:#b91c1c; --err-bg:#fee2e2;
    --code:#eef2f9;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg:#0f172a; --card:#172136; --bd:#2b3a55; --tx:#e5edf9; --mut:#94a3b8;
      --pri:#3b82f6; --pri-h:#60a5fa; --ok:#4ade80; --ok-bg:#143624;
      --warn:#fbbf24; --warn-bg:#3b2b10; --err:#f87171; --err-bg:#3f1b1b;
      --code:#1f2c46;
    }}
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; background:var(--bg); color:var(--tx); }}
  .wrap {{ max-width:1040px; margin:28px auto; padding:0 18px 48px; }}
  h1 {{ margin:0 0 6px; font-size:22px; letter-spacing:-.2px; }}
  .sub {{ color:var(--mut); margin-bottom:20px; font-size:13px; }}
  .card {{ background:var(--card); border:1px solid var(--bd); border-radius:12px; padding:18px 20px; margin-bottom:16px; box-shadow:0 2px 10px rgba(15,23,42,.04); }}
  .card h2 {{ margin:0 0 10px; font-size:15px; display:flex; align-items:center; justify-content:space-between; gap:8px; }}
  .stats {{ display:flex; flex-wrap:wrap; gap:10px; }}
  .pill {{ background:var(--code); border:1px solid var(--bd); border-radius:999px; padding:4px 12px; font-size:13px; }}
  .pill strong {{ font-variant-numeric:tabular-nums; }}
  .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  @media (max-width:720px) {{ .grid2 {{ grid-template-columns:1fr; }} }}
  .src-box {{ border:1px solid var(--bd); border-radius:10px; padding:12px 14px; background:var(--bg); }}
  .src-box .name {{ font-weight:600; margin-bottom:6px; }}
  .links {{ display:flex; flex-wrap:wrap; gap:8px; }}
  a.btn, button {{
    display:inline-flex; align-items:center; gap:6px; padding:7px 14px; border-radius:8px;
    border:1px solid var(--bd); background:var(--card); color:var(--tx); text-decoration:none;
    font:inherit; font-size:13px; cursor:pointer; transition:.15s;
  }}
  a.btn:hover, button:hover {{ border-color:var(--pri); color:var(--pri); }}
  button.primary {{ background:var(--pri); border-color:var(--pri); color:#fff; }}
  button.primary:hover {{ background:var(--pri-h); color:#fff; }}
  button.danger {{ border-color:#ef4444; color:var(--err); }}
  button:disabled {{ opacity:.5; cursor:not-allowed; }}
  .drop {{ border:2px dashed var(--bd); border-radius:10px; padding:22px; text-align:center; background:var(--bg); transition:.15s; cursor:pointer; }}
  .drop.over {{ border-color:var(--pri); background:var(--code); }}
  .hint {{ color:var(--mut); font-size:12px; margin-top:6px; }}
  code {{ background:var(--code); padding:2px 6px; border-radius:5px; font-size:12px; word-break:break-all; }}
  textarea {{ width:100%; min-height:110px; margin-top:8px; border:1px solid var(--bd); border-radius:8px; padding:10px; background:var(--bg); color:var(--tx); font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }}
  select {{ padding:6px 10px; border-radius:8px; border:1px solid var(--bd); background:var(--bg); color:var(--tx); font:inherit; font-size:13px; }}
  .row {{ display:flex; flex-wrap:wrap; align-items:center; gap:10px; margin-top:10px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; font-size:13px; }}
  th, td {{ border-bottom:1px solid var(--bd); padding:7px 8px; text-align:left; vertical-align:top; }}
  th {{ color:var(--mut); font-weight:600; font-size:12px; background:var(--bg); }}
  .tag {{ display:inline-block; padding:1px 7px; border-radius:999px; font-size:11px; font-weight:600; }}
  .tag.gw {{ background:#dbeafe; color:#1e40af; }}
  .tag.qf {{ background:#dcfce7; color:#166534; }}
  .tag.add {{ background:var(--ok-bg); color:var(--ok); }}
  .tag.fill {{ background:#e0e7ff; color:#3730a3; }}
  .tag.chg {{ background:var(--warn-bg); color:var(--warn); }}
  .msg {{ padding:10px 12px; border-radius:8px; margin-top:10px; font-size:13px; white-space:pre-wrap; }}
  .msg.ok {{ background:var(--ok-bg); color:var(--ok); }}
  .msg.err {{ background:var(--err-bg); color:var(--err); }}
  .msg.info {{ background:var(--code); color:var(--tx); }}
  pre.log {{ background:var(--code); border:1px solid var(--bd); border-radius:8px; padding:10px; font-size:12px; overflow:auto; max-height:240px; white-space:pre-wrap; margin:10px 0 0; }}
  .hidden {{ display:none; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>卫星百科本地手动更新接口</h1>
  <div class="sub">仅监听本机 <code>127.0.0.1</code> · 无反爬绕过 · 所有修改先预览再确认，写入前自动备份。</div>

  <div class="card">
    <h2>当前本地任务表状态</h2>
    <div class="stats" id="stats">
      <span class="pill">星网（gw）：<strong id="cntGw">{len(auto.get("gw", []))}</strong> 批</span>
      <span class="pill">千帆（qianfan）：<strong id="cntQf">{len(auto.get("qianfan", []))}</strong> 批</span>
      <span class="pill">目标文件：<code>{auto_esc}</code></span>
    </div>
  </div>

  <div class="card">
    <h2>第 1 步：在你自己的浏览器中打开并保存卫星百科</h2>
    <div class="grid2">
      <div class="src-box">
        <div class="name">中国星网（星网）</div>
        <div class="links">
          <a class="btn" href="{gw_api}" target="_blank" rel="noopener">打开 api.php JSON（推荐）</a>
          <a class="btn" href="{gw_url}" target="_blank" rel="noopener">打开词条网页</a>
        </div>
      </div>
      <div class="src-box">
        <div class="name">千帆星座</div>
        <div class="links">
          <a class="btn" href="{qf_api}" target="_blank" rel="noopener">打开 api.php JSON（推荐）</a>
          <a class="btn" href="{qf_url}" target="_blank" rel="noopener">打开词条网页</a>
        </div>
      </div>
    </div>
    <div class="hint">
      在浏览器里确认页面内容正常加载后，按 <code>Ctrl+S</code> 保存文件（推荐保存 <code>api.php JSON</code>，只有几十 KB；保存完整网页 <code>.html</code> 也支持）。
      可保存到本地收件箱 <code>{inbox_esc}</code>，或直接拖到下方上传框。
    </div>
  </div>

  <div class="card">
    <h2>
      <span>第 2 步：导入文件或粘贴源码并解析</span>
      <button id="btnScanInbox" type="button">扫描收件箱</button>
    </h2>
    <div class="drop" id="dropZone">
      <div>将 <strong>.json / .html</strong> 文件拖到这里，或点击选择多个文件</div>
      <div class="hint">自动识别「星网」「千帆星座」及 api.php JSON / 网页 HTML 格式</div>
      <input id="fileInput" type="file" multiple accept=".json,.html,.htm,.txt" class="hidden">
    </div>
    <div id="inboxInfo" class="hint"></div>

    <details style="margin-top:12px;">
      <summary style="cursor:pointer;color:var(--mut);font-size:13px;">也可以直接粘贴 api.php JSON 或网页 HTML</summary>
      <div class="row">
        <label>指定词条：
          <select id="pasteGroup">
            <option value="">自动识别</option>
            <option value="gw">中国星网（gw）</option>
            <option value="qianfan">千帆星座（qianfan）</option>
          </select>
        </label>
        <button id="btnParsePaste" type="button">解析粘贴内容</button>
      </div>
      <textarea id="pasteBox" placeholder="在这里粘贴 sat.huijiwiki.com 的 api.php 返回 JSON 或完整网页 HTML…"></textarea>
    </details>

    <div id="parseStatus"></div>
  </div>

  <div class="card hidden" id="diffCard">
    <h2>
      <span>第 3 步：核对差异并确认写入</span>
      <span id="diffSummary" class="hint" style="margin:0;"></span>
    </h2>
    <div id="diffBody"></div>
    <div class="row">
      <button id="btnApply" class="primary" type="button">确认写入 cache/launches_auto.json</button>
      <button id="btnSelectDefault" type="button">重置为推荐勾选（新增 + 补空）</button>
    </div>
    <div id="applyStatus"></div>
  </div>

  <div class="card">
    <h2>第 4 步：可选后续操作（均需手动点击）</h2>
    <div class="row" style="margin-top:0;">
      <button id="btnCheckWiki" type="button">运行口径差异核查</button>
      <button id="btnRebuild" type="button">重生成本地两张爬升大图</button>
      <button id="btnPush" type="button">仅提交并推送 launches_auto.json 到 GitHub</button>
    </div>
    <div class="hint">推送到 <code>main</code> 后，GitHub Actions 每日定时更新（及手动触发）会自动用新的卫星百科任务表重建网站和桌面版数据。</div>
    <pre id="actionLog" class="log hidden"></pre>
  </div>
</div>

<script>
const CSRF = {json.dumps(csrf_token)};
let lastSources = [];
let lastDiff = null;

function el(tag, attrs, ...children) {{
  const n = document.createElement(tag);
  if (attrs) {{
    for (const [k, v] of Object.entries(attrs)) {{
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (v !== undefined && v !== null) n.setAttribute(k, v);
    }}
  }}
  for (const c of children) {{
    if (c === null || c === undefined) continue;
    n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }}
  return n;
}}

async function apiPost(path, body) {{
  const r = await fetch(path, {{
    method: "POST",
    headers: {{"Content-Type": "application/json", "X-CSRF-Token": CSRF}},
    body: JSON.stringify(body || {{}}),
  }});
  const d = await r.json().catch(() => ({{ok:false, error:"响应解析失败"}}));
  if (!r.ok && d.ok === undefined) d.ok = false;
  return d;
}}

function showMsg(targetId, cls, text) {{
  const box = document.getElementById(targetId);
  box.innerHTML = "";
  if (!text) return;
  box.appendChild(el("div", {{class: "msg " + cls, text}}));
}}

async function refreshCounts() {{
  const r = await fetch("/api/status");
  const d = await r.json();
  document.getElementById("cntGw").textContent = d.counts.gw;
  document.getElementById("cntQf").textContent = d.counts.qianfan;
  const info = document.getElementById("inboxInfo");
  if (d.inbox && d.inbox.length) {{
    info.textContent = "收件箱发现 " + d.inbox.length + " 个文件：" + d.inbox.map(x => x.name).join("、");
  }} else {{
    info.textContent = "收件箱当前为空（可将保存的文件放入上方路径，或直接拖拽上传）。";
  }}
}}

async function handleParse(sources) {{
  lastSources = sources;
  showMsg("parseStatus", "info", "正在解析 " + sources.length + " 份内容…");
  document.getElementById("applyStatus").innerHTML = "";
  const d = await apiPost("/api/parse", {{sources}});
  if (!d.ok) {{
    showMsg("parseStatus", "err", d.error || "解析失败");
    return;
  }}
  const lines = d.reports.map(r => r.ok
    ? `✓ ${{r.name}} [${{r.fmt}}] → ${{r.group === "gw" ? "星网" : "千帆"}}，解析到 ${{r.count}} 批`
    : `✗ ${{r.name}} [${{r.fmt}}]：${{r.error}}`);
  const anyOk = d.reports.some(r => r.ok);
  showMsg("parseStatus", anyOk ? "ok" : "err", lines.join("\\n"));
  if (anyOk) {{
    lastDiff = d.diff;
    renderDiff(d.diff);
  }} else {{
    document.getElementById("diffCard").classList.add("hidden");
  }}
}}

function fieldName(f) {{
  return ({{mission:"任务/组次", time:"发射时间", rocket:"运载火箭", site:"发射场", dev:"研制方", orbit:"轨道"}})[f] || f;
}}

function groupTag(g) {{
  return el("span", {{class: "tag " + (g === "gw" ? "gw" : "qf"), text: g === "gw" ? "星网" : "千帆"}});
}}

function renderDiff(diff) {{
  const card = document.getElementById("diffCard");
  card.classList.remove("hidden");
  const body = document.getElementById("diffBody");
  body.innerHTML = "";
  document.getElementById("diffSummary").textContent =
    `新增 ${{diff.added.length}} · 补空 ${{diff.filled.length}} · 差异 ${{diff.changed.length}}`;

  if (!diff.added.length && !diff.filled.length && !diff.changed.length) {{
    body.appendChild(el("div", {{class: "msg ok", text: "与本地 cache/launches_auto.json 完全一致，没有新增或待修改项。"}}));
    document.getElementById("btnApply").disabled = true;
    return;
  }}
  document.getElementById("btnApply").disabled = false;

  if (diff.added.length) {{
    body.appendChild(el("h3", {{style:"font-size:14px;margin:12px 0 4px;", text:`新增批次（${{diff.added.length}}，默认勾选）`}}));
    const tb = el("tbody");
    for (const it of diff.added) {{
      const key = it.group + "|" + it.cospar;
      const r = it.row;
      tb.appendChild(el("tr", null,
        el("td", null, el("input", {{type:"checkbox", "data-kind":"added", value:key, checked:"checked"}})),
        el("td", null, groupTag(it.group), " ", el("strong", {{text:it.cospar}})),
        el("td", {{text:r.mission || ""}}),
        el("td", {{text:r.time || ""}}),
        el("td", {{text:r.rocket || ""}}),
        el("td", {{text:r.site || ""}}),
        el("td", {{text:r.dev || ""}}),
      ));
    }}
    body.appendChild(el("table", null,
      el("thead", null, el("tr", null,
        el("th", {{text:"选"}}), el("th", {{text:"批次"}}), el("th", {{text:"任务"}}),
        el("th", {{text:"时间"}}), el("th", {{text:"火箭"}}), el("th", {{text:"发射场"}}), el("th", {{text:"研制方"}}))),
      tb));
  }}

  if (diff.filled.length) {{
    body.appendChild(el("h3", {{style:"font-size:14px;margin:16px 0 4px;", text:`补空字段（${{diff.filled.length}}，默认勾选）`}}));
    const tb = el("tbody");
    for (const it of diff.filled) {{
      const key = it.group + "|" + it.cospar + "|" + it.field;
      tb.appendChild(el("tr", null,
        el("td", null, el("input", {{type:"checkbox", "data-kind":"filled", value:key, checked:"checked"}})),
        el("td", null, groupTag(it.group), " ", it.cospar),
        el("td", {{text:it.mission || ""}}),
        el("td", {{text:fieldName(it.field)}}),
        el("td", {{text:it.new}}),
      ));
    }}
    body.appendChild(el("table", null,
      el("thead", null, el("tr", null,
        el("th", {{text:"选"}}), el("th", {{text:"批次"}}), el("th", {{text:"任务"}}),
        el("th", {{text:"字段"}}), el("th", {{text:"填入值"}}))),
      tb));
  }}

  if (diff.changed.length) {{
    body.appendChild(el("h3", {{style:"font-size:14px;margin:16px 0 4px;", text:`与现有值不同（${{diff.changed.length}}，默认不覆盖，按需勾选）`}}));
    const tb = el("tbody");
    for (const it of diff.changed) {{
      const key = it.group + "|" + it.cospar + "|" + it.field;
      tb.appendChild(el("tr", null,
        el("td", null, el("input", {{type:"checkbox", "data-kind":"changed", value:key}})),
        el("td", null, groupTag(it.group), " ", it.cospar),
        el("td", {{text:it.mission || ""}}),
        el("td", {{text:fieldName(it.field)}}),
        el("td", {{text:it.old}}),
        el("td", {{text:it.new}}),
      ));
    }}
    body.appendChild(el("table", null,
      el("thead", null, el("tr", null,
        el("th", {{text:"选"}}), el("th", {{text:"批次"}}), el("th", {{text:"任务"}}),
        el("th", {{text:"字段"}}), el("th", {{text:"原值"}}), el("th", {{text:"百科新值"}}))),
      tb));
  }}
}}

document.getElementById("btnSelectDefault").addEventListener("click", () => {{
  document.querySelectorAll('#diffBody input[type="checkbox"]').forEach(cb => {{
    cb.checked = (cb.dataset.kind === "added" || cb.dataset.kind === "filled");
  }});
}});

document.getElementById("btnApply").addEventListener("click", async () => {{
  const pick = kind => Array.from(document.querySelectorAll(`#diffBody input[data-kind="${{kind}}"]:checked`)).map(x => x.value);
  const res = await apiPost("/api/apply", {{
    sources: lastSources,
    added: pick("added"),
    filled: pick("filled"),
    changed: pick("changed"),
  }});
  if (!res.ok) {{
    showMsg("applyStatus", "err", res.error || "写入失败");
    return;
  }}
  let text = res.message;
  if (res.backup) text += "\\n已备份原文件：" + res.backup;
  showMsg("applyStatus", "ok", text);
  await refreshCounts();
}});

const dropZone = document.getElementById("dropZone");
const fileInput = document.getElementById("fileInput");
dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("dragover", e => {{ e.preventDefault(); dropZone.classList.add("over"); }});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("over"));
dropZone.addEventListener("drop", e => {{
  e.preventDefault();
  dropZone.classList.remove("over");
  readFiles(e.dataTransfer.files);
}});
fileInput.addEventListener("change", () => readFiles(fileInput.files));

async function readFiles(fileList) {{
  if (!fileList || !fileList.length) return;
  const sources = [];
  for (const f of fileList) {{
    const text = await f.text();
    sources.push({{name: f.name, content: text}});
  }}
  handleParse(sources);
}}

document.getElementById("btnScanInbox").addEventListener("click", async () => {{
  const d = await apiPost("/api/scan_inbox", {{}});
  if (!d.ok) {{
    showMsg("parseStatus", "err", d.error || "扫描失败");
    return;
  }}
  lastSources = d.sources;
  const lines = d.reports.map(r => r.ok
    ? `✓ ${{r.name}} [${{r.fmt}}] → ${{r.group === "gw" ? "星网" : "千帆"}}，解析到 ${{r.count}} 批`
    : `✗ ${{r.name}} [${{r.fmt}}]：${{r.error}}`);
  showMsg("parseStatus", d.reports.some(r => r.ok) ? "ok" : "err", lines.join("\\n"));
  if (d.reports.some(r => r.ok)) {{
    lastDiff = d.diff;
    renderDiff(d.diff);
  }}
  await refreshCounts();
}});

document.getElementById("btnParsePaste").addEventListener("click", () => {{
  const content = document.getElementById("pasteBox").value;
  const group = document.getElementById("pasteGroup").value;
  if (!content.trim()) {{
    showMsg("parseStatus", "err", "请先粘贴内容");
    return;
  }}
  handleParse([{{name: "粘贴内容", content, group}}]);
}});

async function runAction(path, label, confirmMsg) {{
  if (confirmMsg && !confirm(confirmMsg)) return;
  const log = document.getElementById("actionLog");
  log.classList.remove("hidden");
  log.textContent = "正在执行：" + label + "…";
  const d = await apiPost(path, {{}});
  log.textContent = (d.ok ? "[完成] " : "[失败] ") + label + "\\n\\n" + (d.output || d.error || "");
}}

document.getElementById("btnCheckWiki").addEventListener("click", () => runAction("/api/check_wiki", "口径差异核查"));
document.getElementById("btnRebuild").addEventListener("click", () => runAction("/api/rebuild_charts", "重生成本地两张爬升大图"));
document.getElementById("btnPush").addEventListener("click", () => runAction(
  "/api/git_push",
  "提交并推送 cache/launches_auto.json",
  "将仅提交 cache/launches_auto.json 并推送到 origin main（及当前分支），确认继续？"
));

refreshCounts();
</script>
</body>
</html>
"""


def make_handler(csrf_token):
    page_bytes = _make_html(csrf_token).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send_json(self, code, obj):
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_body_json(self):
            try:
                ln = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                return None, "Invalid Content-Length"
            if ln > MAX_BODY_BYTES:
                return None, "内容过大（上限 20 MB）"
            raw = self.rfile.read(ln) if ln > 0 else b"{}"
            try:
                return json.loads(raw.decode("utf-8")), None
            except Exception as e:
                return None, f"JSON 解析失败：{e}"

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(page_bytes)
                return
            if path == "/api/status":
                auto = load_auto()
                self._send_json(200, {
                    "ok": True,
                    "counts": {k: len(auto.get(k, [])) for k in WIKI_META},
                    "inbox": list_inbox_files(),
                })
                return
            self._send_json(404, {"ok": False, "error": "Not Found"})

        def do_POST(self):
            tok = self.headers.get("X-CSRF-Token") or ""
            if not secrets.compare_digest(tok, csrf_token):
                self._send_json(403, {"ok": False, "error": "CSRF 校验失败"})
                return
            path = urllib.parse.urlsplit(self.path).path
            body, err = self._read_body_json()
            if err:
                self._send_json(400, {"ok": False, "error": err})
                return

            if path == "/api/parse":
                sources = body.get("sources") or []
                if not isinstance(sources, list) or not sources:
                    self._send_json(400, {"ok": False, "error": "没有收到待解析内容"})
                    return
                parsed, reports = parse_sources(sources)
                self._send_json(200, {"ok": True, "reports": reports, "diff": build_diff(parsed)})
                return

            if path == "/api/scan_inbox":
                files = list_inbox_files()
                if not files:
                    self._send_json(400, {"ok": False, "error": f"收件箱为空：{INBOX_DIR}"})
                    return
                sources = [{"name": f["name"], "content": _read_text_auto(f["path"])} for f in files]
                parsed, reports = parse_sources(sources)
                self._send_json(200, {"ok": True, "sources": sources, "reports": reports, "diff": build_diff(parsed)})
                return

            if path == "/api/apply":
                sources = body.get("sources") or []
                parsed, _reports = parse_sources(sources)
                res = apply_changes(
                    parsed,
                    selected_added=body.get("added"),
                    selected_filled=body.get("filled"),
                    selected_changed=body.get("changed"),
                )
                self._send_json(200, res)
                return

            if path == "/api/check_wiki":
                self._send_json(200, run_check_launch_wiki())
                return

            if path == "/api/rebuild_charts":
                self._send_json(200, run_rebuild_charts())
                return

            if path == "/api/git_push":
                self._send_json(200, run_git_push_launches())
                return

            self._send_json(404, {"ok": False, "error": "Not Found"})

    return Handler


# ------------------------------------------------------------------
# 可见浏览器（Edge/Chrome）本地 CDP 读取模式
# ------------------------------------------------------------------
# 安全与合规边界：
#   · 始终以**可见窗口**启动本机已安装的 Edge/Chrome（绝不使用无头模式）
#   · 不添加任何 stealth / 反检测 / 伪造指纹参数
#   · 调试端口严格绑定 127.0.0.1 随机空闲端口
#   · 如页面出现人机验证（Cloudflare / Turnstile / "请稍候"），脚本**绝不**
#     自动点击、求解或等待绕过，而是立刻暂停并提示用户在可见窗口中自行完成，
#     确认正文加载完成后按回车再读取当前页面 HTML。

_CHALLENGE_PATTERNS = (
    "just a moment",
    "checking your browser",
    "verify you are human",
    "cf-turnstile",
    "cf-challenge",
    "challenge-platform",
    "请稍候",
    "正在验证",
    "人机验证",
    "安全验证",
)


def _find_browser():
    cands = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
    ]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return shutil.which("msedge") or shutil.which("chrome") or ""


def _free_local_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _is_challenge_page(html_text, title=""):
    hay = ((title or "") + "\n" + (html_text or "")[:12000]).lower()
    return any(pat in hay for pat in _CHALLENGE_PATTERNS)


def _http_local_json(url, method="GET", timeout=5):
    req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


class _MinimalCDP:
    """极简纯标准库 localhost RFC6455 WebSocket 客户端，仅连接 127.0.0.1。"""

    def __init__(self, ws_url, timeout=30):
        u = urllib.parse.urlsplit(ws_url)
        if u.hostname not in ("127.0.0.1", "localhost"):
            raise ValueError(f"拒绝连接非本机 CDP 地址：{ws_url}")
        port = u.port or 80
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        self.sock = socket.create_connection((u.hostname, port), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {u.hostname}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("CDP WebSocket 握手被关闭")
            buf += chunk
        hdr, self._buf = buf.split(b"\r\n\r\n", 1)
        if b"101" not in hdr.split(b"\r\n", 1)[0]:
            raise ConnectionError("CDP WebSocket 握手失败：" + hdr.decode("latin1", "replace"))
        self._id = 0

    def _recv_exact(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("CDP 连接已断开")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def _send_frame(self, opcode, payload_bytes):
        mask = os.urandom(4)
        length = len(payload_bytes)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload_bytes))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self):
        chunks = []
        while True:
            b0, b1 = self._recv_exact(2)
            fin = bool(b0 & 0x80)
            opcode = b0 & 0x0F
            masked = bool(b1 & 0x80)
            length = b1 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else None
            data = self._recv_exact(length)
            if masked:
                data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
            if opcode == 0x8:  # close
                raise ConnectionError("CDP 服务端关闭连接")
            if opcode == 0x9:  # ping
                self._send_frame(0xA, data)
                continue
            if opcode == 0xA:  # pong
                continue
            chunks.append(data)
            if fin:
                return b"".join(chunks).decode("utf-8", "replace")

    def call(self, method, params=None):
        self._id += 1
        cid = self._id
        msg = json.dumps({"id": cid, "method": method, "params": params or {}})
        self._send_frame(0x1, msg.encode("utf-8"))
        while True:
            raw = self._recv_message()
            obj = json.loads(raw)
            if obj.get("id") == cid:
                if "error" in obj:
                    raise RuntimeError(f"CDP {method} 失败：{obj['error']}")
                return obj.get("result") or {}

    def eval_js(self, expr):
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        val = (res.get("result") or {})
        if "exceptionDetails" in res:
            raise RuntimeError("页面脚本执行异常")
        return val.get("value")

    def close(self):
        try:
            self._send_frame(0x8, b"")
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


def _wait_cdp_ready(port, timeout=20.0):
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/json/version"
    while time.time() < deadline:
        try:
            _http_local_json(url, timeout=2)
            return True
        except Exception:
            time.sleep(0.4)
    return False


def _get_or_open_tab(port, target_url):
    tabs = _http_local_json(f"http://127.0.0.1:{port}/json/list", timeout=5)
    for t in tabs:
        if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
            return t["webSocketDebuggerUrl"]
    q = urllib.parse.quote(target_url, safe="")
    t = _http_local_json(f"http://127.0.0.1:{port}/json/new?{q}", method="PUT", timeout=5)
    return t["webSocketDebuggerUrl"]


def fetch_via_visible_browser():
    """启动可见的 Edge/Chrome 窗口，读取「星网」「千帆星座」当前已加载页面 → 差异预览 → 人工确认写入。"""
    browser = _find_browser()
    if not browser:
        print("未找到 Microsoft Edge 或 Google Chrome，请改用 --web 拖拽/粘贴模式。")
        return 1

    profile_dir = os.path.join(
        os.environ.get("LOCALAPPDATA") or CACHE_DIR,
        "ConstellationOrbitViewer",
        "wiki_edge_profile",
    )
    os.makedirs(profile_dir, exist_ok=True)
    os.makedirs(INBOX_DIR, exist_ok=True)
    port = _free_local_port()

    print("=" * 60)
    print("卫星百科一键手动更新（可见浏览器本地读取）")
    print("浏览器：", os.path.basename(browser))
    print("配置目录：", profile_dir)
    print("本地调试端口：127.0.0.1:%d" % port)
    print("=" * 60)

    proc = subprocess.Popen(
        [
            browser,
            f"--user-data-dir={profile_dir}",
            "--remote-debugging-address=127.0.0.1",
            f"--remote-debugging-port={port}",
            "--no-first-run",
            "--new-window",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    if not _wait_cdp_ready(port, timeout=20.0):
        print("未能连接浏览器本地调试端口，已中止。")
        try:
            proc.terminate()
        except Exception:
            pass
        return 1

    sources = []
    cdp = None
    try:
        ws_url = _get_or_open_tab(port, "about:blank")
        cdp = _MinimalCDP(ws_url, timeout=30)
        cdp.call("Page.enable")
        for gk in ("gw", "qianfan"):
            meta = WIKI_META[gk]
            url = meta["wiki_url"]
            print(f"\n正在打开：{meta['label']}")
            print(f"  {url}")
            cdp.call("Page.navigate", {"url": url})
            time.sleep(3.5)

            while True:
                title = cdp.eval_js("document.title") or ""
                html_text = cdp.eval_js("document.documentElement.outerHTML") or ""
                if _is_challenge_page(html_text, title):
                    print(f"  [需要人工操作] 浏览器当前停在验证页面（标题：{title or '无'}）。")
                    ans = input("  请在你面前的浏览器窗口中自行完成验证；正文出现后按回车读取（s 跳过 / q 退出）：").strip().lower()
                else:
                    rows = parse_wiki_page(html_text, gk)
                    if rows:
                        save_fp = os.path.join(INBOX_DIR, f"{gk}_latest.html")
                        with open(save_fp, "w", encoding="utf-8") as f:
                            f.write(html_text)
                        print(f"  ✓ 读取成功：{len(rows)} 批（已缓存至 cache/wiki_inbox/{gk}_latest.html）")
                        sources.append({"name": f"{gk}_latest.html", "content": html_text, "group": gk})
                        break
                    print(f"  [提示] 暂未在当前页面解析到发射表（标题：{title or '无'}）。")
                    ans = input("  请确认页面正文已完全加载，按回车重试读取（s 跳过 / q 退出）：").strip().lower()

                if ans == "q":
                    print("已取消。")
                    return 0
                if ans == "s":
                    print(f"  已跳过 {meta['label']}。")
                    break
    finally:
        if cdp is not None:
            try:
                cdp.call("Browser.close")
            except Exception:
                pass
            cdp.close()
        try:
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass

    if not sources:
        print("\n未读取到任何词条内容，未做修改。")
        return 1

    print("\n" + "-" * 60)
    parsed, reports = parse_sources(sources)
    for r in reports:
        if r["ok"]:
            print(f"  ✓ {r['group']}：解析到 {r['count']} 批")
        else:
            print(f"  ✗ {r['name']}：{r['error']}")
    diff = build_diff(parsed)
    _print_cli_diff(diff)

    if not (diff["added"] or diff["filled"] or diff["changed"]):
        print("\n与本地 cache/launches_auto.json 完全一致，无需更新。")
        return 0

    print("\n写入选项：")
    print("  [Y] 推荐：只写入 新增 + 补空字段（不覆盖现有非空字段）")
    print("  [A] 全部写入：含覆盖非空差异字段")
    print("  [N] 仅预览不写入")
    choice = input("请选择 [Y/a/n]：").strip().lower()
    if choice == "n":
        print("未写入任何文件。")
        return 0
    overwrite = (choice == "a")
    res = apply_changes(parsed, default_apply_changed=overwrite)
    print("\n" + res["message"])
    if res.get("backup"):
        print("已自动备份原文件：", res["backup"])

    print("\n正在运行口径差异核查...")
    chk = run_check_launch_wiki()
    print(chk["output"] or "（无输出）")

    push_ans = input("\n是否仅提交并推送 cache/launches_auto.json 到 GitHub（main + 当前分支）？[y/N]：").strip().lower()
    if push_ans == "y":
        pr = run_git_push_launches()
        print(pr["output"])
        if pr["ok"]:
            print("\n已推送。GitHub Actions 会使用最新任务表自动重建网站和桌面版数据。")
    else:
        print("已保留在本地，稍后可随时推送。")
    return 0


def _print_cli_diff(diff):
    print(f"差异汇总：新增 {len(diff['added'])} · 补空 {len(diff['filled'])} · 差异 {len(diff['changed'])}")
    for it in diff["added"]:
        r = it["row"]
        print(f"  [新增] {it['group']:7s} {it['cospar']} | {r.get('mission')} | {r.get('time')} | {r.get('rocket')} | {r.get('site')} | {r.get('dev')}")
    for it in diff["filled"]:
        print(f"  [补空] {it['group']:7s} {it['cospar']} {FIELD_LABELS[it['field']]}: {it['new']}")
    for it in diff["changed"]:
        print(f"  [差异] {it['group']:7s} {it['cospar']} {FIELD_LABELS[it['field']]}: 原={it['old']!r} -> 新={it['new']!r}")


def main():
    ap = argparse.ArgumentParser(description="卫星百科本地手动更新接口")
    ap.add_argument("--browser", action="store_true", help="打开可见 Edge/Chrome 读取词条（默认模式）")
    ap.add_argument("--web", action="store_true", help="启动本地拖拽/粘贴 Web 控制台")
    ap.add_argument("--port", type=int, default=18765, help="本地 Web 监听端口（默认 18765）")
    ap.add_argument("--no-browser", action="store_true", help="启动 Web 控制台时不自动打开浏览器")
    ap.add_argument("--scan", action="store_true", help="扫描 cache/wiki_inbox 并输出差异")
    ap.add_argument("--file", nargs="*", help="指定本地 .json / .html 文件")
    ap.add_argument("--apply", action="store_true", help="配合 --scan / --file 直接写入（新增 + 补空）")
    ap.add_argument("--overwrite", action="store_true", help="配合 --apply 一并覆盖非空差异字段")
    args = ap.parse_args()

    os.makedirs(INBOX_DIR, exist_ok=True)

    if args.scan or args.file:
        sources = []
        if args.scan:
            for f in list_inbox_files():
                sources.append({"name": f["name"], "content": _read_text_auto(f["path"])})
        for fp in (args.file or []):
            sources.append({"name": os.path.basename(fp), "content": _read_text_auto(fp)})
        if not sources:
            print(f"未找到可解析文件（收件箱：{INBOX_DIR}）")
            return 1
        parsed, reports = parse_sources(sources)
        for r in reports:
            if r["ok"]:
                print(f"✓ {r['name']} [{r['fmt']}] -> {r['group']} ({r['count']} 批)")
            else:
                print(f"✗ {r['name']} [{r['fmt']}]: {r['error']}")
        diff = build_diff(parsed)
        _print_cli_diff(diff)
        if args.apply:
            res = apply_changes(parsed, default_apply_changed=args.overwrite)
            print(res["message"])
            if res.get("backup"):
                print("备份：", res["backup"])
        return 0 if any(r["ok"] for r in reports) else 1

    # 默认走一键可见浏览器模式；仅在显式传 --web / --no-browser 时启动 Web 控制台
    if not (args.web or args.no_browser):
        return fetch_via_visible_browser()

    csrf = secrets.token_urlsafe(24)
    handler = make_handler(csrf)
    port = args.port
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = srv.server_address[1]

    url = f"http://127.0.0.1:{port}/"
    print("=" * 56)
    print("卫星百科本地手动更新接口已启动")
    print("访问地址：", url)
    print("收件箱目录：", INBOX_DIR)
    print("按 Ctrl+C 停止服务")
    print("=" * 56)
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
