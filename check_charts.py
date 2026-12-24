# -*- coding: utf-8 -*-
"""两张爬升大图的**数据一致性闸**（CI 必跑，失败即中止）。

为什么需要它（2026-11-04）：
  同一个"发射↔卫星"归属 bug 在千帆、国网两份**互相复制**的渲染代码里各犯了一次：
    · 千帆：按发射日高亮，而两发在 UTC 同一天 → 多算 9 颗
    · 国网：按发射日高亮，而 x.t 是 UTC、s.l 是北京时间 → 少算 9 颗（0 命中）
  两次都是"悬停某次发射，高亮的卫星不对"。数据本身没错，错在匹配口径。
  这个脚本在**数据层**把能查的都查掉，让下次改动立刻暴露，而不是等用户发现。

检查项：
  1. 每颗卫星都有 cs（COSPAR 前缀）——高亮按它匹配，缺了就必然错
  2. 每次发射的 cospar 至少能对上 1 颗卫星（对不上说明表和星图脱节）
  3. 每次发射的 n 与实际匹配数一致（防止匹配逻辑悄悄改口径）
  4. 有几次发射落在同一个 UTC 日 → 明确列出来（这类必须靠 COSPAR 区分）
  5. 每颗卫星的 launch 日期与其发射的 UTC 日期相差 ≤1 天（跨午夜容差）
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHARTS = [
    ("千帆", os.path.join(HERE, "web", "raise", "千帆星座轨道爬升交互大图.html")),
    ("国网", os.path.join(HERE, "web", "raise", "国网低轨卫星轨道爬升交互大图.html")),
]

fail = []
warn = []


def load(path):
    with open(path, encoding="utf-8") as f:
        html = f.read()
    m = re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S)
    if not m:
        raise SystemExit("!! %s 里找不到 const DATA" % os.path.basename(path))
    return json.loads(m.group(1)), html


for name, path in CHARTS:
    if not os.path.isfile(path):
        fail.append("%s：文件不存在 %s" % (name, path))
        continue
    D, html = load(path)
    sats = D.get("sats") or []
    launches = D.get("launches") or []
    print("\n== %s == 星 %d · 发射 %d" % (name, len(sats), len(launches)))

    # 1) cs 覆盖
    no_cs = [s for s in sats if not s.get("cs")]
    print("  1) 缺 COSPAR 的卫星：%d" % len(no_cs))
    if no_cs:
        fail.append("%s：%d 颗卫星没有 cs（按 COSPAR 高亮会失效）例：%s"
                    % (name, len(no_cs), [s.get("n") for s in no_cs[:3]]))

    # 2/3) 每次发射的匹配数
    by_cs = {}
    for s in sats:
        by_cs.setdefault(s.get("cs"), []).append(s)
    mism = []
    pending = []
    for x in launches:
        cs = x.get("cospar") or ""
        got = len(by_cs.get(cs, [])) if cs and cs != "—" else 0
        if got == 0:
            # ★ 2026-11-06：表里有、星没有，是合法过渡态（刚发射、上游还没编目）。
            #   例：低轨29组(2026-253) 卫星百科已记录，CelesTrak 连 satcat 都还没有。
            #   这种情况只提示，不判失败；等上游编目后 enroll_new_batches 会自动播种。
            pending.append("%s(%s)：尚未编目（上游还没有物体）" % (x.get("grp"), cs))
        elif x.get("n") is not None and got != x.get("n"):
            mism.append("%s(%s) 表里 n=%s 实际 %d 颗" % (x.get("grp"), cs, x.get("n"), got))
    print("  2/3) 发射↔卫星 匹配异常：%d（其中待编目 %d）" % (len(mism), len(pending)))
    for m in pending[:6]:
        print("       · 待编目：" + m)
    for m in mism[:6]:
        print("       -", m)
    if mism:
        fail.append("%s：%d 次发射的卫星数与表不符" % (name, len(mism)))

    # 2b) 反向：星的 COSPAR 必须在发射表里有一行（2026-12-24 加的，2026-290 就是「有星无行」）
    #     历史库有星 → enroll_new_batches 的 known=hist_cos 会当它已登记 → 永远不建发射行。
    launch_cs = {(x.get("cospar") or "")[:8] for x in launches}
    orphan = {}
    for s in sats:
        cs = (s.get("cs") or "")[:8]
        if cs and cs not in launch_cs:
            orphan[cs] = orphan.get(cs, 0) + 1
    print("  2b) 有星无发射行：%d 批 %s" % (len(orphan), orphan or ""))
    if orphan:
        fail.append("%s：%d 个批次有星无发射行（enroll 漏了）：%s" % (name, len(orphan), list(orphan)[:5]))

    # 4) 同 UTC 日的多次发射（用 bjt-8h 求真实 UTC 日期，而不是表里的 date 字段）
    import datetime as _dt
    from collections import defaultdict
    by_day = defaultdict(list)
    for x in launches:
        key = x.get("date") or ""
        bjt = (x.get("bjt") or "").strip()
        if bjt:
            try:
                key = (_dt.datetime.strptime(bjt, "%Y-%m-%d %H:%M")
                       - _dt.timedelta(hours=8)).date().isoformat()
            except Exception:
                pass
        by_day[key].append(x.get("grp"))
    dup = {k: v for k, v in by_day.items() if len(v) > 1}
    print("  4) 同一 UTC 日多次发射：%d 组 %s" % (len(dup), dup or ""))
    for d, grps in dup.items():
        warn.append("%s：%s 有 %d 次发射（%s）——高亮必须按 COSPAR，不能按日"
                    % (name, d, len(grps), "、".join(grps)))

    # 5) launch 日期与发射日相差 ≤1 天
    import datetime
    bad = []
    for x in launches:
        cs, d0 = x.get("cospar"), x.get("date")
        if not cs or not d0:
            continue
        try:
            ud = datetime.date.fromisoformat(d0)
        except Exception:
            continue
        for s in by_cs.get(cs, []):
            try:
                sd = datetime.date.fromisoformat(s.get("l") or "")
            except Exception:
                bad.append("%s 的 l 字段异常：%r" % (s.get("n"), s.get("l")))
                continue
            if abs((sd - ud).days) > 1:
                bad.append("%s(%s) l=%s 与发射日 %s 相差 %d 天"
                           % (s.get("n"), cs, sd, ud, (sd - ud).days))
    print("  5) 发射日期偏差 >1 天：%d" % len(bad))
    for b in bad[:5]:
        print("       -", b)
    if bad:
        warn.append("%s：%d 颗卫星的 launch 日期与发射日相差 >1 天（高亮按日匹配会错）"
                    % (name, len(bad)))

    # 6) 渲染代码必须走公共核心（防退回本地复制）
    if "ChartCore.highlightBatch" not in html:
        fail.append("%s：渲染代码没有调用 ChartCore.highlightBatch —— 高亮逻辑又各自复制了" % name)
    else:
        print("  6) 高亮走 ChartCore 公共核心 ✓")
    if "global.ChartCore" not in html:
        fail.append("%s：页面里没有内联 chart_core.js" % name)

    # 7) 渲染骨架必须存在（2026-11-06：抽核心时误删曲线循环，图整个空白，
    #    而旧版校验只看数据，完全没发现 ⇒ 现在静态检查绘制骨架）
    skeleton = [("const order = DATA.sats.map", "曲线排序 order"),
                ("s.p.length; k++", "曲线绘制主循环"),
                ("bubble", "发射气泡层（若该图有）")]
    missing = [d for k, d in skeleton[:-1] if k not in html]
    print("  7) 绘制骨架齐全：%s" % ("是" if not missing else "缺 " + "、".join(missing)))
    if missing:
        fail.append("%s：绘制骨架缺失（%s）——图会画不出来" % (name, "、".join(missing)))

    # 8) KPI 卡片 == DATA 统计（2026-12-24 加：卡片是另一份 status_cnt 静态生成的，此前无闸）
    from collections import Counter as _Counter
    _cards = re.findall(
        r'<div class="card[^"]*"><div class="k">([^<]+)</div><div class="v">([\d,]+) <span class="u">[^<]+</span></div></div>',
        html)
    _cmap = {k.strip(): int(v.replace(",", "")) for k, v in _cards}
    _stc = _Counter(s.get("st") for s in sats)
    _expect = {"在轨卫星总数": len(sats), "发射任务": len(launches)}
    if name == "千帆":
        _expect["89° 倾角壳层"] = sum(1 for x in sats if (x.get("inc") if x.get("inc") is not None else 89.0) >= 60)
    else:
        _expect["50° 倾角壳层"] = sum(1 for x in sats if x.get("s") == 0)
        _expect["86.5° 倾角壳层"] = sum(1 for x in sats if x.get("s") == 1)
    for _k, _v in _stc.items():
        _expect[_k] = _v
    _badcards = []
    for _k, _v in _expect.items():
        if _v == 0:
            continue
        if _cmap.get(_k) != _v:
            _badcards.append("%s 卡片=%s 实际=%s" % (_k, _cmap.get(_k), _v))
    for _k, _v in _cmap.items():
        if _v == 0:
            _badcards.append("出现 0 值卡片：%s" % _k)
    print("  8) KPI 卡片 %d 张，与 DATA 统计%s" % (len(_cmap), "一致" if not _badcards else "不一致"))
    for _b in _badcards[:8]:
        print("       -", _b)
    if _badcards:
        fail.append("%s：KPI 卡片与数据不符 %d 处" % (name, len(_badcards)))

    # 8b) 每次发射的 cnts / n 与图内同 COSPAR 卫星的实际状态分布一致
    _cbad = []
    for x in launches:
        cs = x.get("cospar") or ""
        got = _Counter(s.get("st") for s in by_cs.get(cs, []))
        want = {k: int(v) for k, v in (x.get("cnts") or {}).items() if v}
        if dict(got) != want:
            _cbad.append("%s cnts=%s 实际=%s" % (x.get("grp"), want, dict(got)))
        if sum(want.values()) != x.get("n"):
            _cbad.append("%s n=%s 但 cnts 合计=%d" % (x.get("grp"), x.get("n"), sum(want.values())))
    print("  8b) 每次发射状态分布与图内卫星：%d 处不符" % len(_cbad))
    for _b in _cbad[:5]:
        print("       -", _b)
    if _cbad:
        fail.append("%s：%d 次发射的 cnts/n 与卫星不符" % (name, len(_cbad)))

    # 9) 千帆「轨道面」：每次发射必须有值，且等于 data/launches.json 手工表
    if name == "千帆":
        with open(os.path.join(HERE, "data", "launches.json"), encoding="utf-8") as f:
            _src = {r.get("cospar"): r for r in json.load(f)}
        _pbad = []
        for x in launches:
            pl = (x.get("plane") or "").strip()
            sp = (_src.get(x.get("cospar"), {}).get("plane") or "").strip()
            if not pl or not re.match(r"^\d+(\.\d+)?°$", pl) or pl != sp:
                _pbad.append("%s plane=%r / 表=%r" % (x.get("grp"), pl, sp))
        print("  9) 千帆轨道面：%d 次发射有问题" % len(_pbad))
        for _b in _pbad[:5]:
            print("       -", _b)
        if _pbad:
            fail.append("%s：%d 次发射的轨道面为空/不合法/与表不符" % (name, len(_pbad)))

    # 10) sat_hist ↔ 大图 的 COSPAR 集合一致；被删的试验星不得出现
    _hid = {"100709", "69320"}
    _badhid = [s.get("c") for s in sats if str(s.get("c")) in _hid]
    if _badhid:
        fail.append("%s：被删的试验星仍在图内：%s" % (name, _badhid[:5]))
    try:
        with open(os.path.join(HERE, "data", "sat_hist.json"), encoding="utf-8") as f:
            _H = json.load(f)
        _src = "qianfan" if name == "千帆" else "gw"
        _hs = {(v.get("cospar") or "")[:8] for _k, v in (_H.get("sats") or {}).items()
               if v.get("src") == _src and v.get("cospar") and str(_k) not in _hid}
        _cs = {s.get("cs") for s in sats}
        _extra = _hs - _cs
        _miss = _cs - _hs
        print("  10) sat_hist↔大图 COSPAR：少画 %d 批、多画 %d 批" % (len(_extra), len(_miss)))
        if _extra or _miss:
            fail.append("%s：sat_hist 有但大图没有的 COSPAR %s；大图有但 hist 没有 %s"
                        % (name, sorted(_extra)[:5], sorted(_miss)[:5]))
    except Exception as _e:
        print("  10) sat_hist 读取失败：%s" % _e)
        fail.append("%s：读 sat_hist 失败 %s" % (name, _e))


print("\n" + "=" * 60)
for w in warn:
    print("  ⚠ " + w)
for f in fail:
    print("  ✗ " + f)
if fail:
    print("\n校验失败：%d 项硬错误、%d 项提示" % (len(fail), len(warn)))
    sys.exit(1)
print("\n校验通过：%d 项提示（同 UTC 日多发射等，属正常，靠 COSPAR 区分）" % len(warn))
