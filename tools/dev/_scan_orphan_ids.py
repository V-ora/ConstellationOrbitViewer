# -*- coding: utf-8 -*-
"""扫描生成的大图：JS 里引用了、但 HTML 里并不存在的元素 id。

2026-12-21 的教训：删「只显示最新观测点」按钮时，按钮删了、`b2.onclick = …`
却留了下来 —— 顶层直接抛 TypeError，整段脚本中断，图表一片空白。
这个脚本就是用来在部署前抓这类「删了一半」的问题。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILES = [
    os.path.join(HERE, "web", "raise", "千帆星座轨道爬升交互大图.html"),
    os.path.join(HERE, "web", "raise", "国网低轨卫星轨道爬升交互大图.html"),
]

PAT_ID = re.compile(r'\bid="([^"]+)"')
PAT_GETID = re.compile(r'getElementById\(\s*[\'"]([\w-]+)[\'"]\s*\)')
PAT_JQ = re.compile(r'\$\(\s*[\'"]#([\w-]+)[\'"]\s*\)')
PAT_QS = re.compile(r'querySelector\(\s*[\'"]#([\w-]+)[\'"]\s*\)')

# 这些 id 是 JS 运行时动态创建的元素（不是静态 HTML），不算孤儿
DYNAMIC_OK = {"bpAll"}

bad_total = 0
for path in FILES:
    if not os.path.isfile(path):
        print("缺文件:", path)
        continue
    t = io.open(path, encoding="utf-8").read()
    ids = set(PAT_ID.findall(t))
    scripts = "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", t, re.S))
    refs = set(PAT_GETID.findall(scripts)) | set(PAT_JQ.findall(scripts)) | set(PAT_QS.findall(scripts))
    missing = sorted((refs - ids) - DYNAMIC_OK)
    print("%s" % os.path.basename(path))
    print("  HTML id %d 个 / JS 引用 %d 个" % (len(ids), len(refs)))
    if missing:
        bad_total += len(missing)
        print("  !! HTML 里不存在的 id：%s" % ", ".join(missing))
    else:
        print("  孤儿引用：无")

sys.exit(1 if bad_total else 0)