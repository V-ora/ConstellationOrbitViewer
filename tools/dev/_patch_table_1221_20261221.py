# -*- coding: utf-8 -*-
"""2026-12-21 表格改动的收尾补丁：
  1) td.dv（研制单位列）样式，含窄屏压缩
  2) launch_table.norm_dev：「上海微小卫星工程中心」与「中国科学院微小卫星创新研究院」
     是同一家，统一显示「微小」（用户口径）
前提：make_qf_html.py / gw_template.html 的表头与数据行已由 edit 改好。
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))

DV_CSS = "  table.tb td.dv{max-width:132px;font-size:11.5px;line-height:1.35;color:#5d6b85}\n"
DV_CSS_MOBILE = "    table.tb td.dv{max-width:96px;font-size:10px}\n"

ANCHOR_DESK = "table.tb td.mono{font-family:Consolas,Menlo,monospace;color:#5d6b85;font-size:11.5px}"
ANCHOR_MOB = "    table.tb td{padding:5px 7px}"


def patch_css(path, name):
    t = io.open(path, encoding="utf-8").read()
    n = 0
    if "td.dv{" not in t:
        i = t.find(ANCHOR_DESK)
        if i >= 0:
            j = t.find("\n", i) + 1
            t = t[:j] + DV_CSS + t[j:]
            n += 1
    if "td.dv{max-width:96px" not in t:
        i = t.find(ANCHOR_MOB)
        if i >= 0:
            j = t.find("\n", i) + 1
            t = t[:j] + DV_CSS_MOBILE + t[j:]
            n += 1
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("  %s: %d 处" % (name, n))


NORM_DEV_SRC = '''

# ---------------------------------------------------------------- 研制单位归一（2026-12-21）
# 卫星百科的「研发机构」列里，「上海微小卫星工程中心」与「中国科学院微小卫星创新研究院」
# 是同一家（前者是后者的工程总体单位），同一张表里出现两种写法很扎眼。按用户口径统一写
# 「微小」；其余单位（五院、格思航天、银河航天等）原样保留。
_DEV_MICRO = ("上海微小卫星工程中心", "中国科学院微小卫星创新研究院",
              "中科院微小卫星创新研究院", "微小卫星创新研究院",
              "上海微小卫星", "中科院微小卫星")


def norm_dev(s):
    s = (s or "").strip()
    if not s:
        return s
    for k in _DEV_MICRO:
        if k in s:
            return "微小"
    return s
'''


def patch_launch_table(path):
    t = io.open(path, encoding="utf-8").read()
    n = 0
    if "def norm_dev(" not in t:
        # 插在 norm_site 之前
        anchor = "def norm_site(s):"
        i = t.find(anchor)
        if i < 0:
            raise SystemExit("launch_table.py: 找不到 norm_site")
        t = t[:i] + NORM_DEV_SRC.strip() + "\n\n\n" + t[i:]
        n += 1
    # load_merged 里统一过一遍
    old = '        r["mission"] = norm_mission(r.get("mission"), group_key)'
    if 'norm_dev(' not in t.split("def norm_dev")[-1] or True:
        if old in t and 'r["dev"] = norm_dev' not in t:
            t = t.replace(old, old + '\n        r["dev"] = norm_dev(r.get("dev"))', 1)
            n += 1
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("  launch_table.py: %d 处" % n)


if __name__ == "__main__":
    patch_css(os.path.join(HERE, "make_qf_html.py"), "make_qf_html.py")
    patch_css(os.path.join(HERE, "gw_template.html"), "gw_template.html")
    patch_launch_table(os.path.join(HERE, "launch_table.py"))