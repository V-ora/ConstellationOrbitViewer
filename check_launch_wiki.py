# -*- coding: utf-8 -*-
"""卫星百科（自动同步 cache/launches_auto.json）与手工发射表的口径差异巡检。

背景（2026-12-24）：
  用户发现低轨30组/31组的研制方写成了「五院」，卫星百科其实是「中国科学院微小卫星创新研究院」。
  根因：launch_table.load_merged 的优先级是 手工表 > 卫星百科 > 自动识别，手工表里的旧 dev
  把 wiki 的正确值盖住了。修复：dev 改为以 wiki（auto）为准（见 launch_table.load_merged）。
  本脚本负责「把剩下的差异摆到台面上」，避免以后再有静默漂移。

用法：
    python check_launch_wiki.py            # 只报告（默认，永远退出 0）
    python check_launch_wiki.py --strict   # 有差异时退出 1
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import launch_table as lt  # noqa: E402

GROUPS = [("gw", os.path.join(HERE, "data", "gw_launches.json")),
          ("qianfan", os.path.join(HERE, "data", "launches.json"))]
FIELDS = ("dev", "time", "rocket", "site", "orbit")


def _norm(field, s):
    """跟 load_merged 相同的归一（只用于比较，不改数据）。"""
    s = (s or "").strip()
    if field == "dev":
        return lt.norm_dev(s)
    if field == "rocket":
        return lt.norm_rocket(s)
    if field == "site":
        return lt.norm_site(s)
    return s.replace(" ", "")


def main():
    strict = "--strict" in sys.argv
    auto_fp = os.path.join(HERE, "cache", "launches_auto.json")
    try:
        auto_all = json.load(io.open(auto_fp, encoding="utf-8"))
    except Exception as e:
        print("  读不到 %s（%s），跳过" % (auto_fp, e))
        return 0

    total = 0
    for group, hand_fp in GROUPS:
        rows = {r["cospar"][:8]: r for r in lt.load_merged(group, hand_fp)}
        for r in auto_all.get(group) or []:
            k = (r.get("cospar") or "")[:8]
            m = rows.get(k)
            if not m:
                continue
            for f in FIELDS:
                a = r.get(f) or ""
                b = m.get(f) or ""
                if not a or not b:
                    continue
                if _norm(f, a) != _norm(f, b):
                    total += 1
                    print("  [%s] %s %s: wiki=%r | 显示=%r" % (group, k, f, a, b))

    print("  卫星百科 vs 显示值 差异 %d 处（仅提示，不阻断）" % total)
    if strict and total:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())