# 产品迭代路线（2026-09 ～ 2026-12）

本页面记录 **星座轨道实时查看器（Constellation Orbit Viewer）** 从最初的单页静态爬升图，一路演进为支持 **3D 地球 / 2D 轨迹 / 轨道爬升图 / 组网进度 / 过境预报**、桌面免安装双源 `.exe` 与每日自动更新在线版的完整过程。

> 每个关键节点均已归档至 [GitHub Releases](https://github.com/V-ora/ConstellationOrbitViewer/releases)，标有 `archive-*` 的为历史回溯归档版本，**日常使用请下载标有 `Latest` 的最新版**。

---

## 演进总览

| 阶段 | 日期 | 标签 / 下载 | 核心变化 |
| :--- | :--- | :--- | :--- |
| **0. 第 1 天初代大图** | `2026-09-27` | [`archive-2026.09.27`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.09.27) | 项目起源：《千帆星座（Qianfan / G60）轨道爬升情况大图》原始渲染图（当时 **257 颗 / 16 次发射**，ECharts 三图 + 发射表） |
| **1. 单页交互大图** | `2026-09-30` | [`archive-2026.09.30`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.09.30) | 最早期单页版《千帆星座轨道爬升交互大图》HTML（内嵌 ECharts，2.0 MB） |
| **2. 桌面化起步（软盘默认图标时代）** | `2026-10-03` | [`archive-2026.10.03`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.03) | 首次打包免安装 Windows `.exe`（PyInstaller 默认 Python 软盘图标的浏览器版与 WebView2 桌面版）、当晚迭代 `_i` 及**国网初版 ECharts 交互大图 HTML** |
| **3. 审计与早期前端** | `2026-10-06` | [`archive-2026.10.06`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.06) | 完成首轮安全/稳定性审计后的桌面版 |
| **4. 球面覆盖圆演进** | `2026-10-07` | [`archive-2026.10.07`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.07) | 留存早期 `web/index.html` 快照（96 KB / 128 KB）与球面覆盖圆改动前桌面版 |
| **5. 双源与静态大图** | `2026-10-08～09` | [`archive-2026.10.09`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.09) | 早期 `Space-Track` 双源桌面版出现；同步保留「无过境预报」变体版及千帆/国网静态大图 PNG |
| **6. 双源稳定版** | `2026-10-10` | [`archive-2026.10.10`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.10) | CelesTrak 与 SpaceTrack 双源桌面版齐备 |
| **7. 交接里程碑 + 预览图** | `2026-10-21` | [`archive-2026.10.21`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.21) | 完整双源桌面版，**附当时 20 张实拍界面预览截图（`preview_01..20_*.png`）**，最直观呈现老版本外观 |
| **8. 图标统一前** | `2026-11-25` | [`archive-2026.11.25`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.11.25) | 图标体系与品牌视觉统一前的双源桌面版 |
| **9. 标注修正与开源前** | `2026-12-09` | [`archive-2026.12.09`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.12.09) | 数据源标注修正前的双源桌面版，紧接自动化发版时代 |
| **10. 自动化发版与细节打磨** | `2026-12-09～22` | [`v2026.12.09.1`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.09.1) ～ [`v2026.12.21.43`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.21.43) | 默认本机监听安全策略、`auto-data` 自动数据分支、移动端抽屉、组网进度页、星网 `50°/86.5°` 分色等 |
| **11. 桌面版 `v2` / `v3` 重构** | `2026-12-25～26` | [`v2026.12.25-orig`](https://github.com/V-ora/ConstellationOrbitViewer/tree/v2026.12.25-orig) / [`v2026.12.25-v2`](https://github.com/V-ora/ConstellationOrbitViewer/tree/v2026.12.25-v2) / [`v2026.12.26.3`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.26.3) | 保留原版与 `v2` 蓝本；`v3` 升级全画布铺底 + 悬浮毛玻璃侧栏、日/夜间双主题、爬升图与过境预报宽屏自适应、选星迷你爬升曲线、3D 平滑飞跃、过境 `.ics` 导出、Tag 自动发 Release |
| **12. 精细交互与分卡概览** | `2026-12-28` | [`v2026.12.28.1`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.28.1) | 修复单独爬升图主题切换重绘、新增 `0.18s` 明暗过渡、爬升图悬浮分段滑动切换条、右侧千帆/星网分卡实时概览（修正 50° 壳层红点） |
| **13. 高清图表导出与桌面版同步** | `2026-12-29～30` | [`v2026.12.30.1`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.30.1) | 组次「单独爬升图」与「组网进度」（千帆 / 星网 / 合图）均支持纯前端 **2× 高清 PNG 导出**，写入共用模板 `raise_batch_panel.html` 防回退，并同步发布最新双源桌面版 `.exe` |
| **14. 桌面版全自动数据同步** | `2026-12-30` | [`v2026.12.30.2`（Latest）](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/v2026.12.30.2) | 独立桌面版 `.exe` 新增 `auto-data` 在线同步两张爬升交互大图（写入 `%LOCALAPPDATA%\...\web_live\raise\`，多镜像容错 + SHA-256 校验跳过未变），并将发射表 GitHub 兜底分支从 `main` 切至 `auto-data` |

---

## 说明

- 历史归档版本均附带 `SHA256SUMS.txt` 校验值，仅供回溯与对比查看，数据与安全性以最新 `Latest` 版本为准。
- 如果你想快速对比老版本的真实 UI 界面，推荐直接打开 [`archive-2026.10.21`](https://github.com/V-ora/ConstellationOrbitViewer/releases/tag/archive-2026.10.21) 下载/查看 `预览_*.png`，并与仓库首页的当前 `v3` 截图对照。
- 保留的历史源码分支：[`v2`](https://github.com/V-ora/ConstellationOrbitViewer/tree/v2)、[`v2.1`](https://github.com/V-ora/ConstellationOrbitViewer/tree/v2.1)（实验分支）、[`v3`](https://github.com/V-ora/ConstellationOrbitViewer/tree/v3)。
