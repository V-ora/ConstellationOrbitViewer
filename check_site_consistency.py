# -*- coding: utf-8 -*-
"""静态站产物交叉一致性闸（纯离线，2026-12-24 加）。

之前 check_docs_fresh 只看「新鲜度」（stale / epoch_age / 非空），不看数字是否自洽；
build_pages 的自检只看它自己生成的那一半。此脚本把发布产物互相对上：

  S1 docs/api/tle-{qianfan,gw}.json：count == len(sats) == catalog_total；不含已删的两颗试验星
  S2 docs/index.html 的 __COV_STATIC__：counts[g] == tle.count，total == sum
  S3 docs/api/hist.json：不含 HIDDEN；覆盖所有 tle 恒星（每颗都有历史）
  S4 docs/web/raise 的两张大图 == web/raise 源文件（逐字节；防 docs 陈旧/漏同步）
  S5 大图 DATA.sats 数量/norad 集合 == docs/api/tle-{g}.json
  S6 大图 DATA 里不含 HIDDEN

用法：python check_site_consistency.py  → 有错 exit 1
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")
HIDDEN = {"100709", "69320"}
GROUPS = ["qianfan", "gw"]
CHARTS = {
    "qianfan": "千帆星座轨道爬升交互大图.html",
    "gw": "国网低轨卫星轨道爬升交互大图.html",
}

fail = []


def jload(p):
    with io.open(p, encoding="utf-8") as f:
        return json.load(f)


def read(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def chart_data(path):
    html = read(path)
    m = re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S)
    if not m:
        raise ValueError("找不到 const DATA: %s" % path)
    return json.loads(m.group(1))


def main():
    tle = {}
    for g in GROUPS:
        d = jload(os.path.join(DOCS, "api", "tle-%s.json" % g))
        sats = d.get("sats") or []
        tle[g] = d
        if d.get("count") != len(sats):
            fail.append("S1 %s: count=%s != len(sats)=%d" % (g, d.get("count"), len(sats)))
        if int(d.get("catalog_total") or 0) != len(sats):
            fail.append("S1 %s: catalog_total=%s != len(sats)=%d" % (g, d.get("catalog_total"), len(sats)))
        hid = [s.get("norad") for s in sats if str(s.get("norad")) in HIDDEN]
        if hid:
            fail.append("S1 %s: 已删试验星仍在 tle 里：%s" % (g, hid[:5]))
        # S7 名称字母与 meta.obj_name 一致（2026-12-24：display_rename 回归把 26组K星 显示成 H星）
        _nbad = []
        for _s in sats:
            _nm = _s.get("name") or ""
            _obj = (_s.get("meta") or {}).get("obj_name") or ""
            _mo = re.search(r"OBJECT\\s+([A-Z])\\b", _obj)
            _mn = re.search(r"([A-Z])星", _nm)
            if _mo and _mn and _mo.group(1) != _mn.group(1):
                _nbad.append("%s %s 名=%s obj=%s" % (_s.get("norad"), _nm, _nm, _obj))
        if _nbad:
            fail.append("S7 %s: 显示名字母与 obj_name 不符 %d 个：%s" % (g, len(_nbad), _nbad[:5]))
        print("  S1 %s: count=%d ✓" % (g, len(sats)) if not hid else "  S1 %s: 失败" % g)

    idx = read(os.path.join(DOCS, "index.html"))
    m = re.search(r"__COV_STATIC__\s*=\s*(\{.*?\})\s*;", idx)
    if not m:
        fail.append("S2 docs/index.html 里找不到 __COV_STATIC__")
    else:
        meta = json.loads(m.group(1))
        for g in GROUPS:
            if int((meta.get("counts") or {}).get(g) or -1) != len(tle[g].get("sats") or []):
                fail.append("S2 meta.counts[%s]=%s != tle %d"
                            % (g, (meta.get("counts") or {}).get(g), len(tle[g].get("sats") or [])))
        if int(meta.get("total") or -1) != sum(len(tle[g].get("sats") or []) for g in GROUPS):
            fail.append("S2 meta.total=%s != sum(tle)=%d" % (meta.get("total"), sum(len(tle[g].get("sats") or []) for g in GROUPS)))
        print("  S2 meta: %s total=%s" % (meta.get("counts"), meta.get("total")))

    hist = jload(os.path.join(DOCS, "api", "hist.json"))
    hsats = hist.get("sats") or {}
    bm = hist.get("batch_map") or {}
    hidh = [k for k in list(hsats) + list(bm) if str(k) in HIDDEN]
    if hidh:
        fail.append("S3 hist 仍含 HIDDEN：%s" % hidh[:5])
    tlen = {str(s.get("norad")) for g in GROUPS for s in (tle[g].get("sats") or [])}
    miss = tlen - set(hsats)
    if miss:
        fail.append("S3 hist 缺 tle 里的卫星历史：%d 颗 %s" % (len(miss), sorted(miss)[:5]))
    print("  S3 hist sats=%d batch_map=%d；覆盖 tle 缺 %d" % (len(hsats), len(bm), len(miss)))

    for g in GROUPS:
        fn = CHARTS[g]
        src_p = os.path.join(HERE, "web", "raise", fn)
        doc_p = os.path.join(DOCS, "web", "raise", fn)
        if not os.path.isfile(doc_p):
            fail.append("S4 缺 docs 大图：%s" % fn)
            continue
        if read(src_p) != read(doc_p):
            fail.append("S4 docs 大图 != web 源：%s" % fn)
        D = chart_data(doc_p)
        cs = {str(s.get("c")) for s in (D.get("sats") or [])}
        tn = {str(s.get("norad")) for s in (tle[g].get("sats") or [])}
        if len(D.get("sats") or []) != len(tn):
            fail.append("S5 %s 大图 sats=%d != tle %d" % (g, len(D.get("sats") or []), len(tn)))
        if cs != tn:
            fail.append("S5 %s 大图 norad 集合 != tle：缺 %s 多 %s" % (g, sorted(tn - cs)[:5], sorted(cs - tn)[:5]))
        hid = [c for c in cs if c in HIDDEN]
        if hid:
            fail.append("S6 %s 大图仍含 HIDDEN：%s" % (g, hid[:5]))
        print("  S5/S6 %s 大图 sats=%d ✓" % (g, len(D.get("sats") or [])) if not hid else "  S6 失败")

    if fail:
        print("\n校验失败：%d 项" % len(fail))
        for f in fail:
            print("  ✗ " + str(f))
        return 1
    print("\n站点一致性通过 ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())