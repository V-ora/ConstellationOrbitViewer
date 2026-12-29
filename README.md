# 星座轨道实时查看器 · Constellation Orbit Viewer

> 千帆星座（QIANFAN）与国网 / 星网（HULIANWANG DIGUI）的**实时轨道查看器**：
> 3D 地球 / 2D 地面轨迹 / 轨道爬升大图 / 过境预报 四个视图，
> 数据取自 CelesTrak 公开根数，位置由 SGP4 在**本地**推算 —— 不上传任何东西，也不需要装依赖。
>
> A local, dependency-free viewer for China's LEO megaconstellations.
> Four views (3D globe / 2D ground track / orbit-raising charts / pass prediction),
> live TLE from CelesTrak, SGP4 propagation on your own machine. Works on desktop **and** phone.

<p align="center">
  <img src="预览_3D地球.png" width="72%" alt="3D 地球">
</p>
<p align="center">
  <img src="预览_手机竖屏_3D.png" width="24%" alt="手机竖屏">
  <img src="预览_手机竖屏_抽屉.png" width="24%" alt="手机抽屉">
  <img src="预览_手机横屏.png" width="42%" alt="手机横屏">
</p>

当前快照：**541 颗**在轨目标 —— 千帆 **274**、星网 **267**；
根数历元 **2026-12-24**。仓库里带了这份数据，**克隆下来直接就能看**。
（每天自动更新；实时数字以 docs/api/tle-*.json 的 count 为准。）

---

## 一、快速开始

### 方式 A：Windows 免安装 exe（推荐）

| 文件 | 说明 |
| --- | --- |
| `ConstellationOrbitViewer_Desktop_v<版本>.exe` | **推荐**。数据源 CelesTrak（公开根数，不需要账号）。双击弹独立窗口（WebView2，Win10/11 自带），关窗口即退出。约 13 MB |
| `ConstellationOrbitViewer_SpaceTrack_Desktop_v<版本>.exe` | 数据源 Space-Track.org。**需要先注册 Space-Track 账号**，并在 exe 同目录（或用户主目录）放 `spacetrack.txt`（两行 `identity=` / `password=`）；没有账号会取数失败、只能看本地缓存。**一般用户不建议下载** |

发布页（GitHub Releases）只提供这两个桌面版。首次启动会抓一次根数（约 10 秒），之后用磁盘缓存秒开。

### 方式 B：源码运行（Python 3.9+，零第三方依赖）

```bash
python server.py            # 默认 http://127.0.0.1:8770/
```

Windows 上也可以直接双击 `start.bat`（会自己找 Python 并打开浏览器）。

后端只用标准库，装不装依赖都能跑；**桌面版窗口（`desktop.py`）和打包 exe** 才需要
`requirements.txt` 里那四个包（pywebview / pythonnet / clr_loader / pyinstaller）：

```bash
pip install -r requirements.txt
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--port 8770` | 端口（被占用会自动往后找） |
| `--lan` | 允许手机 / 平板在同一 Wi-Fi 下访问（绑 `0.0.0.0`） |
| `--no-lan` | 强制只监听本机 |
| `--no-browser` | 不自动开浏览器 |
| `--proxy http://127.0.0.1:7890` | 手动指定代理（正常会自动探测） |

### 方式 C：手机 / 平板

桌面版、`start.bat` **默认只监听本机**（2026-12-09 起；原先默认开局域网）。
要让手机看，先显式打开：页面右栏「数据状态 → 手机访问」里点开关（写进 `settings.json`，下次启动生效，
可点「立即重启」当场生效），或者用 `--lan` / `COV_LAN=1` 启动。打开后地址有两个地方能看到：

1. 命令行窗口里会印 `手机 / 平板访问（与本机连同一个 Wi-Fi）：http://192.168.x.x:8770/`；
2. 电脑页面上，右栏最底「数据状态」→ **手机访问**，点「复制」。

手机浏览器打开那个地址即可。窄屏下自动切换成：

- 顶栏两行：控制键 + 可横滑的视图切换；
- 左右两栏变**抽屉**：底栏 **☰** 开「星座 / 筛选 / 卫星列表」，**ℹ** 开「选中卫星 / 图例 / 数据状态」；
- **双指捏合**缩放地球，单指拖动转地球；
- 底栏 **⤢** 全屏（iPhone Safari 不支持网页全屏，该按钮自动隐藏）；
- 「退出程序」在手机上故意隐藏 —— 那一按关的是电脑那端的服务。

> 前提：手机与电脑在**同一个局域网**，且电脑那端的程序开着。校园网 / 公司网常开「客户端隔离」，
> 手机连着 Wi-Fi 也打不开；最稳的办法是手机开热点让电脑连。

---

## 二、在线版：给别人一个网址就能看

把仓库发布到 GitHub Pages 之后，任何人（不需要装 Python、不需要你的电脑开着）打开
`https://<用户名>.github.io/<仓库名>/` 就能看到完整的 3D 地球 / 2D 轨迹 / 爬升大图 / 过境预报。

**代价只有一个**：数据是**快照**，不能点按钮即时刷新（按钮会变成「⏸ 数据快照」）；位置仍按快照那批
根数实时推算、地球照样转。不过仓库里的 `.github/workflows/update-data.yml` 会让 **GitHub Actions
每天一次（UTC 00:00 = 北京 08:00）自动重烘 `docs/` 并推到 `auto-data` 分支**（Pages 就是从这个分支发的），
所以线上数据不会一直停在发布那天。

<p align="center">
  <img src="预览_在线版.png" width="86%" alt="在线版（GitHub Pages 静态快照）">
</p>

### 怎么生成与发布

```bash
python build_pages.py      # 生成 docs/（约 5.5 MB，16 个文件）
```

然后 **不用命令行**，在 GitHub 网页上点：

> Settings → Pages → Source: **Deploy from a branch** → Branch: **auto-data** / Folder: **/docs** → Save

等 1~2 分钟即可。

> ★ 2026-12-09 起分支是 **auto-data** 不是 main：每天的自动重烘由 Actions **force-push 到 `auto-data`**，
> `main` 上的数据快照不再被机器人改写（main 只放代码 + 人工提交的那份快照，提交历史干净、不会被刷屏）。
> 第一次用要先建分支：`git push origin main:refs/heads/auto-data`，再去 Settings 里选它。

`build_pages.py` 做了四件事（细节见脚本头部注释）：

1. **烘快照** —— 起一个临时服务实例，把 `/api/groups`、`/api/tle?group=…`、逐日历史全落成 JSON；
2. **改路径** —— 页面里写的是绝对路径 `/web/…`，放在 `user.github.io/仓库名/` 这种子路径下
   会解析到域名根 → 404（这是 Pages 部署最常见的翻车），统一改成相对路径；
3. **装适配层** `pages_shim.js` —— 接管 `fetch`，把 `/api/*` 映射到上面的 JSON；
   大图里的「组次 / 单星」两个 iframe 子页共用同一份 `api/hist.json` 现场切片；
4. **比对** —— 把 shim 里复写的「组次筛选」逻辑与 `server.py` 的真接口**逐组比一遍**，
   不一致直接构建失败（两份实现最怕悄悄漂移）。

验收脚本：`node _chk_pages.mjs http://127.0.0.1:8891/orbit-viewer/`（20 项：零 4xx、
数据 482 颗、刷新按钮降级且数据不变、爬升大图与两个子页、手机单列布局）。
**注意要在子路径下测**（比如把 `docs/` 拷成 `_pages_test/orbit-viewer/` 再起静态服务），
放根目录测会漏掉绝对路径的坑。

---

## 三、四个视图

| 视图 | 看什么 |
| --- | --- |
| **3D 地球** | 482 颗星按壳层分色实时位置；可拖拽旋转、捏合缩放；选中后显示整圈轨道 + 覆盖圆 |
| **2D 地面轨迹** | 等经纬度世界地图 + 星下点 + 晨昏线夜半球；选中后画星下点轨迹 |
| **轨道爬升图** | 每颗星从发射到工作轨道的逐日高度曲线（千帆 / 星网各一张交互大图，可点行看组次） |
| **过境预报** | 填入观测点经纬度，算出「此刻头顶」与「未来 N 小时过境」列表 |

几个口径，避免误读：

- **覆盖圆**是按「最低仰角」算的**几何可视边界**，不是通信覆盖 —— 真正的可通信范围还要看星上波束、指向、链路预算，远比这个圈小。
- **过境预报**算的是**几何过境**，不考虑日照、不预报星等。想找真正肉眼可见的过境请查 Heavens-Above。
- 「抬升中止」＝ 发射超 1 年仍低于 1000 km；其余低于 1000 km 的记「爬升中」（含入轨停泊），≥1000 km 记「工作轨道」（含在轨调整）。

---

## 四、数据来源与致谢

| 用途 | 来源 |
| --- | --- |
| 轨道根数（TLE / OMM）、逐日高度 | [CelesTrak](https://celestrak.org)（GP / OMM / `graph-orbit-data`） |
| 发射任务、批次、研制方 | [卫星百科](https://sat.huijiwiki.com)（整理为本地静态表） |
| 地球海岸线 | [Natural Earth](https://www.naturalearthdata.com/)（公有领域） |
| SGP4 传播 | [satellite.js](https://github.com/shashwatak/satellite-js) v5.0.0（MIT，`web/satellite.min.js`） |

本项目与 CelesTrak、卫星百科均无隶属关系；**请遵守上游站点的使用条款与速率限制**。

`data/sat_hist.json` 是**抓取快照**（真实 TLE 的逐日高度历史），随仓库发布以保证「开箱即用」，
不代表实时数据。运行中程序会自己补齐与更新它。

**main 上的数据快照是「发版时刻」那一份**：每天的自动更新由 Actions 烘好、force-push 到 `auto-data` 分支
（线上站点就是从它发布的），**不会改写 `main`**。所以克隆 main 拿到的是发版时那份数据；
想看每天最新的，直接开线上站点，或 `git fetch origin auto-data` 取那个分支。

另有一个 `_SpaceTrack版` 变体，数据源换成 [Space-Track.org](https://www.space-track.org)，
需要先注册 Space-Track 账号并自备 `spacetrack.txt`（两行 `identity=` / `password=`），**一般用户不建议使用**。
**该文件已被 `.gitignore` 排除，不要提交。**

---

## 五、目录结构（核心部分）

```
server.py                 本地 HTTP 服务 + TLE 抓取 + 缓存（纯标准库）
desktop.py                桌面版入口（pywebview / WebView2）
web/
  index.html              单页前端（3D WebGL + 2D Canvas + 过境预报）
  mobile.css / mobile.js  ★ 窄屏与触屏适配（共享，两个页面各引一行）
  satellite.min.js        satellite.js v5.0.0（MIT）
  world.js                Natural Earth 海岸线（公有领域）
  raise/                  两张轨道爬升交互大图（生成的，随仓库发布）
data/
  sat_hist.json           逐日高度历史快照
  qianfan_analysis.json   千帆逐星元信息（倾角 / 就位日期 / 状态口径）
  launches*.json          发射任务表
make_qf_html.py           重生成千帆爬升大图
make_gw_html.py           重生成星网爬升大图
refresh_deliverables.py   一键更新：追平历史 → 两张图 → 同步覆盖层 → 截图
local_backfill.py         用批量根数把逐日历史末点追平到今天
```

### 程序会自己更新什么

- 根数（TLE）缓存 2 小时；前端每 24 小时整刷一次，也可以点「↻ 刷新 TLE」强制重取；
- 逐日高度历史每 24 小时补当天点（启动后 90 秒先跑一轮）；
- 两张爬升大图启动 60 秒后检查、每 24 小时重生成一轮（`refresh_deliverables.py`）；
- 补齐缺星（补回名字检索漏掉的已编目星）同一分组 24 小时内最多自动跑一次（手动「刷新 TLE」会立即重跑）；
- **发射任务表（新发射批次）**：启动 20 秒后抓卫星百科「星网 / 千帆星座」词条；这一轮没拿到就隔 15 分钟重试（最多 3 次），之后每 24 小时一次；
- **GitHub 兜底（可选）**：启动 45 秒后从仓库 `main` 分支拉一份 `cache/launches_auto.json`（GitHub Actions 每天追平的那份），并入本地缓存 —— 卫星百科被限流 / 封禁时也照样能拿到新批次。每 24 小时最多一次，失败后 30 分钟起退避（翻倍，封顶 6 小时）。纯后台线程，**不参与启动**，失败也只是这一轮没有兜底；
  - 关闭方法：环境变量 `COV_LAUNCH_FALLBACK=0`，或在缓存目录放 `launch_fallback.json` 写 `{"enabled": false}`；
- 「数据状态」面板会显示**上次同步时间与结果**（成功给时间，失败整块标红），不再只写日志。
- **exe 不会自动下载安装**，但会在后台查一次发布页（启动 15 秒后出发，24 小时内不重复联网，失败完全静默）；
  有新版本时页面顶部会提示「发现新版本」，自己去发布页拿新文件即可。

> 频率保护（别把数据源打爆）：卫星百科两个词条之间至少隔 12 秒；403 / 全部出口失败后退避 10 分钟，
> 连续失败翻倍（封顶 2 小时），一旦成功立刻清零。GitHub 兜底单次 12 秒超时、换镜像前歇 5 秒。

> exe 把 `web/` 打进包，**打包那一刻就冻结**。所以 `web_live\raise\` 做了一层磁盘覆盖层：
> 大图改了不用重打包，`/web/raise/…` 会优先读 exe 同目录下的 `web_live\raise\`。

---

## 六、自检

仓库里保留了开发时用的自检脚本（都是「关系断言」，不写死颗数，数据自然会变也不会假红）：

```bash
# 交互基线 36 项（选中 / 视图切换 / 轨迹开关 / 过境面板 …）
node _selfcheck.mjs http://127.0.0.1:8770/ 9370

# 移动端 35 项（390×844 / 820×1180 / 1440×900 三档视口、抽屉、双指捏合、/api/net）
node _chk_mobile.mjs http://127.0.0.1:8770/ 9371

# 打包内容比对 52 项（内嵌页面 / mobile.css / mobile.js / 历史库 / 数据源归属 / 覆盖层）
python _verify_exe_payload.py

# 安全专项 22 项（CSRF / DNS 重绑定 / 目录穿越 / force=1 跨站）
python _audit_security.py

# 多视口布局截图（Layout 验收，输出到 _shots/）
node _shot_mobile.mjs http://127.0.0.1:8770/ _shots 9351

# 静态站 20 项（零 4xx / 482 颗 / 刷新降级后数据不变 / 大图与两个子页 / 手机单列）
python build_pages.py
node _chk_pages.mjs http://127.0.0.1:8891/orbit-viewer/ 9380
```

---

## 七、已知限制

- 位置由公开根数推算，误差随历元变旧而增大；数据龄超 2 周建议先刷新。
- **手机竖屏看 2D 默认是一条横向长条**：2D 是 2:1 的等经纬度世界地图，竖屏只能按宽度铺满。
  **2026-10-25 起可以直接放大**：双指捏合（手机）/ 滚轮（电脑）缩放最高 10×，放大后按住拖动平移，
  双击复位；竖屏放大到约 3.6× 就铺满整屏。
- 地球底图是浅色示意风格，不是真实影像。
- 爬升大图的曲线按 `MAXPTS` 降采样，图内点数可能少于库内点数（同源，不是数据漂移）。
- 人工维护的发射表永远比现实慢半拍；界面缺最新一发时，先看 `data/*launches*.json` 最后一条再去数据源补录。

---

## 八、产品迭代路线（历史版本归档）

想看这个产品从 `2026-09-30` 的单页静态爬升图，一路演进到桌面双源版与 `v3` 双主题悬浮界面的完整历程，请查看：

- **[CHANGELOG.md · 产品迭代路线（2026-09 ～ 2026-12）](CHANGELOG.md)** —— 按时间线梳理全部 14 个演进阶段（从 `2026-09-27` 第 1 天初代千帆爬升大图到最新版），含各历史归档 Release 直达链接（`archive-2026.09.27` ～ `archive-2026.12.09`）与 `2026-10-21` 老版本全套界面预览截图。
- **[GitHub Releases](https://github.com/V-ora/ConstellationOrbitViewer/releases)** —— 所有历史 `.exe` 归档与最新桌面版下载（`archive-*` 标签仅为历史存档，日常使用请选择 `Latest`）。

---

## 九、许可证

[MIT](LICENSE) © 2026 张庭瑜 (Tingyu Zhang)

第三方组件各自遵循其原始许可证：satellite.js（MIT）、Natural Earth（公有领域）。
