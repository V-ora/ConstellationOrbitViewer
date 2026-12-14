# -*- coding: utf-8 -*-
"""静态站快照新鲜度闸（CI 硬失败，必须在 build_pages.py **之后**跑）。

为什么单独一个脚本
------------------
`check_data.py` 查的是 `data/`（发射口径 / 壳层 / 历史单点），管不到烘出来的 `docs/`；
而 `build_pages.py` 自己的中止逻辑是「生产端自检」——它可能被 `--allow-stale` 绕过，
也可能有人本地手跑一遍 `build_pages.py` 再手动推 `docs/`。
这个脚本是**对产物本身的独立复核**：只读 `docs/api/tle-*.json`，
不看服务端状态、不重新联网，纯离线判「这份快照到底新不新」。

根除的错误（2026-12-13 实际发生）：
  12-13 那次构建里千帆组没在 180 秒窗口内取到新根数，`build_pages.py` 就按 4 天前的
  缓存烘了快照，并把「构建时未取到最新根数」横幅一起写进 `docs/` 推上线。
  当时整条流水线**全绿**（`check_data.py` 不查新鲜度），所以没人发现，
  线上页面顶部挂着黄条、千帆历元停在 12-09，而星网两组是 12-13 的。

判据只用**数据自己的时间**（`epoch_max` / `epoch_age_days`），
不用文件时间戳、不用构建日志 —— 用旧缓存重组一遍，文件时间戳照样是新的。

用法：
    python check_docs_fresh.py            # 检查 docs/（默认）
    python check_docs_fresh.py --max-age 3
退出码非 0 = 这份快照不能发。
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS_API = os.path.join(HERE, "docs", "api")

fails, warns = [], []


def bad(msg):
    fails.append(msg)
    print("  ✗ " + msg)


def warn(msg):
    warns.append(msg)
    print("  ⚠ " + msg)


def ok(msg):
    print("  ✓ " + msg)


def read_json(p):
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"__err__": "%s: %s" % (type(e).__name__, e)}


def main():
    ap = argparse.ArgumentParser(description="检查烘好的 docs/ 快照是否新鲜")
    ap.add_argument("--max-age", type=float, default=3.0,
                    help="历元最大允许龄期（天），默认 3")
    ap.add_argument("--dir", default=DOCS_API, help="docs/api 目录")
    a = ap.parse_args()

    print("静态站快照新鲜度闸  %s" % a.dir)

    groups_p = os.path.join(a.dir, "groups.json")
    if not os.path.isfile(groups_p):
        bad("F0 找不到 %s —— docs/ 没烘出来？" % groups_p)
        return _finish()
    groups = read_json(groups_p)
    if not isinstance(groups, dict) or not groups:
        bad("F0 groups.json 读不出来或为空：%s" % groups.get("__err__", ""))
        return _finish()
    ok("F0 分组：%s" % "、".join(groups.keys()))

    for g in groups:
        p = os.path.join(a.dir, "tle-%s.json" % g)
        if not os.path.isfile(p):
            bad("F1 %s：缺快照文件 %s" % (g, os.path.basename(p)))
            continue
        d = read_json(p)
        if "__err__" in d:
            bad("F1 %s：快照读不出来（%s）" % (g, d["__err__"]))
            continue

        # F2 stale —— 构建期没取到新根数
        if d.get("stale"):
            bad("F2 %s：stale=true，构建时没取到新根数（%s）"
                % (g, d.get("error") or "无错误文案"))

        # F3 历元龄期 —— 数据自己的时间，唯一可信判据
        age = d.get("epoch_age_days")
        if age is None:
            bad("F3 %s：没有 epoch_age_days，无法判新鲜度" % g)
        elif age > a.max_age:
            bad("F3 %s：历元 %.1f 天前（超 %.1f 天），这不是新数据（epoch_max=%s）"
                % (g, age, a.max_age, d.get("epoch_max") or "-"))

        # F4 颗数 —— 空快照等于没发
        n = len(d.get("sats") or d.get("objects") or [])
        if n == 0:
            bad("F4 %s：快照里 0 颗" % g)

        # F5 错误文案不该留在快照里（stale 的横幅文案由 F2 负责）
        err = (d.get("error") or "").strip()
        if err and not d.get("stale"):
            bad("F5 %s：非 stale 却带错误文案「%s」" % (g, err[:60]))

        if not any(g in f for f in fails):
            ok("F2-F5 %s：%d 颗，历元 %s，数据龄 %.2f 天，stale=%s"
               % (g, n, d.get("epoch_max") or "-", age if age is not None else -1,
                  bool(d.get("stale"))))

    return _finish()


def _finish():
    print("\n" + "=" * 62)
    if fails:
        print("失败 %d 项、提示 %d 项 —— 这份快照不能发布（Pages 会保留上一次成功的快照）"
              % (len(fails), len(warns)))
        return 1
    print("通过：快照新鲜，0 项失败、%d 项提示" % len(warns))
    return 0


if __name__ == "__main__":
    sys.exit(main())
