# -*- coding: utf-8 -*-
"""给两张爬升大图的**模板**注入移动端适配（2026-12-21）。

改的是生成器，不是产物：
  · make_qf_html.py 里的 HTML 字符串（千帆）
  · gw_template.html（国网）

四处补丁：
  1) CSS：@media (max-width:640px) —— 收窄边距、缩小标题/卡片/表格字号，
     卡片改成三列紧凑排布（原来每张 min-width:150px，手机上两列吃掉 400px 高）
  2) resize()：手机高度跟视口走（原来 w*0.52 在 390px 宽下只有 180px，
     被 Math.max(520) 顶成一块死高的板）
  3) 时间窗：手机默认只看最近 96 天（全部跨度 2 年多在 350px 里挤成一条竖线）
  4) 气泡避让：手机间距阈值 17→22px，四行都排不下就只留刻度线（不再糊成一团）
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

CSS = """  /* ================= 移动端（竖屏手机）2026-12-21 ================= */
  /* 手机宽度下原来的 28px 边距 + 150px 卡片 + 24px 标题会把首屏全吃掉，
     图表要滚过 4 屏才看得到；这里统一收紧，保证「标题 → 卡片 → 图」一屏内可见。 */
  @media (max-width: 640px){
    header{padding:12px 12px 8px}
    h1{font-size:17px;line-height:1.32}
    .sub{font-size:11.5px;margin-top:5px;line-height:1.6}
    .bar{padding:0 12px 10px;gap:6px}
    button{font-size:11.5px;padding:5px 11px;border-radius:16px}
    /* 用 grid 而不是 flex+calc：手机上 flex 的 calc 基准算不准，第三列会被挤出视口 */
    .cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:0 12px 12px;gap:7px}
    .card{min-width:0;padding:7px 9px;border-radius:8px}
    .card .k{font-size:10px;letter-spacing:0}
    .card .v{font-size:16px;margin-top:1px}
    .card .u{font-size:10px}
    .wrap{margin:0 12px 12px;padding:6px;border-radius:10px}
    .panel{margin:0 12px 12px;padding:10px 10px 8px;border-radius:10px}
    .panel h2{font-size:14px}
    .panel p.note{font-size:10.5px;line-height:1.6;margin:2px 0 8px}
    .tbs{max-height:320px;border-radius:8px}
    table.tb{font-size:11px}
    table.tb th{font-size:10.5px;padding:6px 7px}
    table.tb td{padding:5px 7px}
    .pill{font-size:10px;padding:0 6px}
    .foot{padding:0 12px 22px;font-size:10.5px;line-height:1.65}
    #tip{font-size:11.5px;padding:7px 9px;max-width:78vw;white-space:normal}
    .tbar{height:36px;margin:8px 0 0}
    .th{width:15px;height:26px;top:2px}
  }
"""

RESIZE_OLD = """function resize() {
  const w = cv.parentElement.clientWidth - 20;
  const h = Math.max(520, Math.min(980, w * 0.52));"""

RESIZE_NEW = """function resize() {
  const w = cv.parentElement.clientWidth - 20;
  // 竖屏手机：高度跟视口走。原来的 w*0.52 在 390px 宽下只有 180px，被 max(520) 顶成
  // 一块死高的板，屏幕一半是图、另一半是空白。
  const h = _MOBILE ? Math.max(340, Math.min(560, Math.round(window.innerHeight * 0.58)))
                    : Math.max(520, Math.min(980, w * 0.52));"""

BUBBLE_OLD = """      let row = 0, slack = -1e9;
      for (let i = 0; i < rowsX.length; i++) {
        const g = px - rowsX[i];
        if (g > 17) { row = i; break; }
        if (g > slack) { slack = g; row = i; }
      }
      rowsX[row] = px;"""

BUBBLE_NEW = """      // 窄屏：气泡直径占比大，四行也排不下；阈值放大到 22px，实在放不下就只留刻度线
      const _gap = _MOBILE ? 22 : 17;
      let row = -1, slack = -1e9, slackRow = 0;
      for (let i = 0; i < rowsX.length; i++) {
        const g = px - rowsX[i];
        if (g > _gap) { row = i; break; }
        if (g > slack) { slack = g; slackRow = i; }
      }
      if (row < 0) { if (_MOBILE) return; row = slackRow; }
      rowsX[row] = px;"""


def patch_text(t, name):
    n = 0
    # 0) viewport meta —— ★ 没有它，手机用 980px 虚拟视口渲染，@media 永远不匹配
    #    （页面按桌面样式排版再整体缩小，卡片/表格被切、字糊成一团，2026-12-21 实测）
    if 'name="viewport"' not in t:
        anchor = '<meta charset="utf-8">'
        i = t.find(anchor)
        if i < 0:
            raise SystemExit("%s: 找不到 <meta charset>" % name)
        j = i + len(anchor)
        t = t[:j] + '\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' + t[j:]
        n += 1

    # 1) CSS：插到第一个 </style> 前
    if "@media (max-width: 640px)" not in t:
        i = t.find("</style>")
        if i < 0:
            raise SystemExit("%s: 找不到 </style>" % name)
        t = t[:i] + CSS + t[i:]
        n += 1

    # 2) resize 高度
    if RESIZE_OLD in t:
        t = t.replace(RESIZE_OLD, RESIZE_NEW, 1)
        n += 1

    # 3) 气泡避让
    if BUBBLE_OLD in t:
        t = t.replace(BUBBLE_OLD, BUBBLE_NEW, 1)
        n += 1

    return t, n


def patch_qf(path):
    t = io.open(path, encoding="utf-8").read()
    # ★ 先插 _MOBILE 定义（用 _T_FIRST 作锚点），否则后面的补丁会先引入 _MOBILE 字样，
    #   让「是否已定义」的判断失效（第一版就踩了这个）。
    if "const _MOBILE" not in t:
        anchor = "const _T_FIRST = Math.min(...DATA.sats.map(s => s.p[0][0]));"
        i = t.find(anchor)
        if i >= 0:
            t = t[:i] + "const _MOBILE = matchMedia('(max-width: 640px)').matches;\n" + t[i:]
    t, n = patch_text(t, "make_qf_html.py")
    old2 = "let tMin = _T_FIRST - 6, tMax = _T_LAST + 6;"
    new2 = ("let tMin = _T_FIRST - 6, tMax = _T_LAST + 6;\n"
            "// 竖屏手机：默认只看最近 96 天。全部跨度 2 年多在 350px 宽里挤成一条竖线，\n"
            "// 什么都看不出来；要看全貌按「适应全部高度范围」或拖时间轴。\n"
            "if (_MOBILE && tMax - tMin > 120) tMin = Math.max(_T_FIRST - 6, tMax - 96);")
    if old2 in t:
        t = t.replace(old2, new2, 1)
        n += 1
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    return n


def patch_gw(path):
    t = io.open(path, encoding="utf-8").read()
    # ★ 同上：先用 tMin 作锚点插定义
    old2 = "let tMin = -20, tMax = (new Date(DATA.now.replace(' ', 'T')) - new Date(DATA.t0)) / 86400000 + 10;"
    if "const _MOBILE" not in t:
        i = t.find(old2)
        if i >= 0:
            t = t[:i] + "const _MOBILE = matchMedia('(max-width: 640px)').matches;\n" + t[i:]
    t, n = patch_text(t, "gw_template.html")
    new2 = (old2 + "\n"
            "// 竖屏手机：默认只看最近 96 天（全部跨度在 350px 宽里会挤成一条竖线）\n"
            "if (_MOBILE && tMax - tMin > 120) tMin = Math.max(tMin, tMax - 96);")
    if old2 in t:
        t = t.replace(old2, new2, 1)
        n += 1
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    return n


if __name__ == "__main__":
    a = patch_qf(os.path.join(HERE, "make_qf_html.py"))
    b = patch_gw(os.path.join(HERE, "gw_template.html"))
    print("make_qf_html.py: %d 处" % a)
    print("gw_template.html: %d 处" % b)