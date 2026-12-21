# tools/dev —— 开发期自检脚本（**不参与 CI**）

这些脚本是当初开发/验收时用的，GitHub Actions 不跑、程序也不调用。
2026-12-07 从仓库根目录挪到这里，只为让根目录干净些，功能和历史都在 git 里。

| 类型 | 文件 | 用途 |
|---|---|---|
| 数据一致性 | `_audit_consistency.py`、`_audit_data.py`、`_audit_qf.py` | 静态表 vs 自动表、大图 vs 数据、成品是否齐套 |
| 安全 | `_audit_security.py` | 起本地服务，跑 XSS / CORS / 路径穿越等检查 |
| 单测 | `_unit_hist.py`、`_unit_dev.py` | `sat_hist` 增量存储、开发者工具 |
| 浏览器检查 | `_chk_*.mjs`、`_shot_*.mjs`、`_selfcheck.mjs` | 用无头浏览器打开页面、截图、查渲染 |
| 打包校验 | `_verify_exe_payload.py` | 检查 exe 里内嵌的 `web/` 是否最新 |
| 一次性迁移 | `_clean_hist.py`、`_patch_dev.py` | 早期数据清洗与补丁 |

## 怎么跑

从**仓库根目录**执行，例如：

```bat
python tools\dev\_audit_consistency.py
python tools\dev\_unit_hist.py
node tools\dev\_chk_qf.mjs          :: 部分检查需要先起本地服务
```

- Python 脚本的路径已经改好（自动回溯到仓库根），不需要再设 `PYTHONPATH`。
- 有 4 个 `.mjs` 靠 `process.cwd()` 找文件，**必须在仓库根目录下执行**。
- 另有 4 个 `.mjs` 里写着本机绝对路径（`D:\Work Buddy 工作区\...`），换机器要改。

## 注意

- 这些脚本会写文件、起服务、截图，跑之前先看一眼它做什么。
- `制作记录/`、`制作日志.md`、`数据与代码自检报告_*.md` 已合并成一份**只放本地**（`D:\Work Buddy 工作区\00_工作日志\制作记录_合并_20261211.md`），
  仓库里不再跟踪；历史日志里提到的脚本路径是它们**原来的路径**（仓库根目录），对不上是正常的。
