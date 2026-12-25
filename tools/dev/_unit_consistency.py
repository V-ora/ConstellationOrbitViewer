# -*- coding: utf-8 -*-
"""离线回归单测：校验 check_site_consistency.py 的 S7 名字字母正则真正生效。

2026-12-25 曾发现 check_site_consistency.py:70 在原始字符串里误写了双转义
r"OBJECT\\\\s+([A-Z])\\\\b"，导致 S7 从不匹配、坏数据也会假通过。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ok = fail = 0


def chk(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print("PASS", name, extra)
    else:
        fail += 1
        print("FAIL", name, extra)


src_path = os.path.join(ROOT, "check_site_consistency.py")
with io.open(src_path, encoding="utf-8") as f:
    src = f.read()

m = re.search(r'_mo\s*=\s*re\.search\(r"([^"]+)",\s*_obj\)', src)
chk("能解析 S7 正则表达式", bool(m), m.group(1) if m else "")
if m:
    pat = m.group(1)
    chk("正则不含双转义 \\\\s 或 \\\\b", "\\\\s" not in pat and "\\\\b" not in pat, pat)
    m_bad = re.search(pat, "QIANFAN 26 OBJECT K")
    chk("能匹配正常 obj_name 并捕获字母 K", bool(m_bad) and m_bad.group(1) == "K",
        m_bad.group(1) if m_bad else None)

    def has_mismatch(nm, obj):
        mo = re.search(pat, obj)
        mn = re.search(r"([A-Z])星", nm)
        return bool(mo and mn and mo.group(1) != mn.group(1))

    chk("能抓到字母不符回归（OBJECT K vs H星）", has_mismatch("千帆极轨26组H星", "QIANFAN 26 OBJECT K") is True)
    chk("正常一致不误报（OBJECT K vs K星）", has_mismatch("千帆极轨26组K星", "QIANFAN 26 OBJECT K") is False)
    chk("多字母序号不误匹配（OBJECT AB）", re.search(pat, "QIANFAN 26 OBJECT AB") is None)

print("\n合计：PASS %d / FAIL %d" % (ok, fail))
sys.exit(1 if fail else 0)
