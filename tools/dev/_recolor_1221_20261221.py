# -*- coding: utf-8 -*-
"""2026-12-21 配色调整（用户口径）：
  · 千帆星座：橙 #f5a524 → 星网原来的浅绿 #22c55e
  · 星网 50° 壳层：浅绿 #22c55e → 原星网高轨的红 #ef4444
  · 星网 86.5° 壳层不变（#257ddd）
顺序很关键：必须**先把 50° 的绿改成红**，再把千帆的橙改成绿，
否则第二步产生的 #22c55e 会被当成 50° 又改一遍。
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# 只改这些文件的配色（不动 .整理备份 里的旧副本、不动 web_nopass 这类生成物）
TARGETS = [
    "server.py",
    "make_qf_html.py",
    "gw_template.html",
    "web/index.html",
    "web/mobile.css",
    "pages_shim.js",
]

GREEN_OLD = "#22c55e"     # 星网 50° 壳层原色
RED_NEW = "#ef4444"       # 星网高轨原色 → 让给 50°
ORANGE_OLD = "#f5a524"    # 千帆原色
GREEN_NEW = "#22c55e"     # 给千帆


def process(path):
    t = io.open(path, encoding="utf-8").read()
    n_green = t.count(GREEN_OLD)
    n_orange = t.count(ORANGE_OLD)
    if not n_green and not n_orange:
        return 0, 0
    # 第一步：50° 的绿 → 红
    t = t.replace(GREEN_OLD, RED_NEW)
    # 第二步：千帆的橙 → 绿
    t = t.replace(ORANGE_OLD, GREEN_NEW)
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    return n_green, n_orange


if __name__ == "__main__":
    for rel in TARGETS:
        p = os.path.join(HERE, rel)
        if not os.path.isfile(p):
            print("  跳过（不存在）:", rel)
            continue
        g, o = process(p)
        print("  %-22s 50°绿→红 %2d 处，千帆橙→绿 %2d 处" % (rel, g, o))