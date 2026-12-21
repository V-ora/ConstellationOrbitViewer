# -*- coding: utf-8 -*-
"""2026-12-21 收尾：删掉「中国星网高轨（同步轨道）」在前端/静态站的入口，并同步新配色。

后端 GROUPS 已删 gaogui（server.py），这里清 UI：
  · 左侧筛选「同步轨道」按钮、过境预报「仅中国星网高轨」选项与说明
  · 图例里的高轨行
  · 分组配色表里的 gaogui；同时把千帆改绿、50° 壳层改红（与曲线/卡片一致）
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# (文件, 原文, 新文) —— 逐条精确替换，命中数会打印出来核对
EDITS = [
    # ---- web/index.html ----
    ("web/index.html",
     '        <button class="chip" data-p="geo">同步轨道</button>\n', ""),

    ("web/index.html",
     '            <option value="gaogui">仅中国星网高轨</option>\n', ""),

    ("web/index.html",
     "          高轨三星几乎固定在赤道上方，通常不产生「过境」，而是长期停在固定的低仰角位置。\n", ""),

    ("web/index.html",
     '        <div class="li"><span class="dot" style="background:#ef4444"></span>中国星网高轨（同步轨道）</div>\n', ""),

    # 分组配色：千帆橙 → 绿；50° 壳层绿 → 红；删 gaogui
    ("web/index.html",
     "// 分组配色；星网低轨按倾角壳层做颜色差分（50° 绿 / 86.5° 蓝），高轨为红\n"
     "const RGBA = {\n"
     "  qianfan: [232, 137, 12],\n"
     "  gw: [47, 125, 225],\n"
     "  gw_50: [34, 197, 94],\n"
     "  gw_86: [37, 125, 225],\n"
     "  gaogui: [239, 68, 68],\n"
     "};",
     "// 分组配色（2026-12-21 用户口径）：千帆＝浅绿、星网 50° 壳层＝红、86.5° 壳层＝蓝\n"
     "const RGBA = {\n"
     "  qianfan: [34, 197, 94],\n"
     "  gw: [47, 125, 225],\n"
     "  gw_50: [239, 68, 68],\n"
     "  gw_86: [37, 125, 225],\n"
     "};"),

    ("web/index.html",
     "const def = { qianfan: true, gw: true, gaogui: true };",
     "const def = { qianfan: true, gw: true };"),

    ("web/index.html",
     'const OBS_MINEL = [5, 10, 15, 20, 30], OBS_HOURS = [1, 3, 6, 12, 24], OBS_SCOPE = ["all", "qianfan", "gw", "gaogui"];',
     'const OBS_MINEL = [5, 10, 15, 20, 30], OBS_HOURS = [1, 3, 6, 12, 24], OBS_SCOPE = ["all", "qianfan", "gw"];'),

    # ---- pages_shim.js（静态站的快照说明）----
    ("pages_shim.js",
     '        + " / 高轨 " + (META.counts.gaogui || 0) + "）。<br>"',
     '        + "）。<br>"'),

    # ---- build_pages.py（SEO 描述）----
    ("build_pages.py",
     '"（千帆 %d · 星网低轨 %d · 中国星网高轨 %d）。免安装，浏览器直接看，手机也能开。"',
     '"（千帆 %d · 星网低轨 %d）。免安装，浏览器直接看，手机也能开。"'),
]


def main():
    by_file = {}
    for fn, old, new in EDITS:
        by_file.setdefault(fn, []).append((old, new))

    for fn, pairs in by_file.items():
        p = os.path.join(HERE, fn)
        if not os.path.isfile(p):
            print("  跳过（不存在）:", fn)
            continue
        t = io.open(p, encoding="utf-8").read()
        hit = 0
        for old, new in pairs:
            if old in t:
                t = t.replace(old, new, 1)
                hit += 1
            else:
                print("  !! %s 未命中：%r" % (fn, old[:60]))
        io.open(p, "w", encoding="utf-8", newline="").write(t)
        print("  %-18s 命中 %d/%d" % (fn, hit, len(pairs)))


if __name__ == "__main__":
    main()