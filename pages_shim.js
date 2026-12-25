/* ============================================================================
   静态站适配层 —— 只在 GitHub Pages 构建产物（docs/）里出现
   ----------------------------------------------------------------------------
   为什么需要：本查看器原本是「网页 + 本地 Python 服务」两件套，页面一打开就向
   `/api/groups`、`/api/tle?group=…` 要数据。GitHub Pages 只托管文件、不跑 Python，
   那两个请求必然 404，界面会永远停在加载圈上。

   这层做的事（全部在前端，不改业务代码）：
     ① 拦截 fetch，把 /api/* 映射到构建时烘好的 JSON 快照；
     ② 两个 iframe 子页（batch.html / sat.html）用同一份 api/hist.json 现场切片，
        切片逻辑与 server.py 的对应分支一一对应（构建时会逐组与真接口比对，见 build_pages.py）；
     ③ 把「刷新 TLE / 退出程序」降级成提示，避免用户以为是坏掉了；
     ④ 在「数据状态」里说清楚「这是快照、截至哪天」。

   ★ 只在 docs/ 里生效：桌面版与源码版从不加载本文件。
   ========================================================================== */
(function () {
  "use strict";

  var META = window.__COV_STATIC__ || { date: "", counts: {}, total: 0 };
  // 桌面版 exe 的下载入口。用 `releases/latest` 而不是写死版本号，
  // 以后每发一版都不用再动这里。
  var DL_URL = "https://github.com/V-ora/ConstellationOrbitViewer/releases/latest";
  var IN_RAISE = /\/web\/raise\//.test(location.pathname);   // 是不是被大图 iframe 载入的子页
  var origFetch = window.fetch ? window.fetch.bind(window) : null;
  // 子页在 web/raise/ 下，回退两级才是 api/；主页就在 docs/ 根。两处都要相对，
  // 因为 Pages 是把仓库放在 user.github.io/<仓库名>/ 这个子路径下的。
  var API = IN_RAISE ? "../../api/" : "api/";

  function jsonRes(obj) {
    return new Response(JSON.stringify(obj), {
      status: 200,
      headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  }

  /* ★ 2026-10-25：静态站没有后台，但烘焙时如果正撞上服务端 SWR 的「刷新中」那一帧，
     payload 里会带着 refreshing=true / stale=true / error="后台正在刷新数据…"。
     原样交给页面 = 顶部常驻「正在后台刷新」红条 + 状态卡永远「缓存兜底 · 后台正在刷新」，
     用户看到以为数据没更新（其实历元已经是最新的）。这里在适配层把瞬时状态洗掉，
     改成静态站该有的说法：有数据就说有数据，真缺就明说「构建时没取到」。 */
  function sanitizeTle(d) {
    if (!d || typeof d !== "object") return d;
    d.refreshing = false;
    d.from_cache = false;
    if (d.stale) {
      d.error = "构建时未取到最新根数，本页为缓存快照（每天自动重烘一次）";
    } else {
      d.error = "";
    }
    if (!d.fetched_at) d.fetched_at = META.date;
    checkFresh(d);
    var _t = Date.parse(String(d.fetched_at).replace(" ", "T"));
    if (_t && !isNaN(_t)) paintAge(_t);
    return d;
  }

  /* ★ 2026-10-25：兜底告警 —— 快照超过 48 小时没更新（等于 Actions 连续 2 轮没跑成），
     说明自动更新链路已经坏了。页面平时只有一行日期，没人会注意，所以直接把黄条顶上去。
     阈值给到 48 h：偶尔延迟/失败一轮不该吓人，连续坏掉才提示。
     ★ 用**自建元素**而不是 #banner：那个元素归页面主脚本的状态机管，
       loadAll() 一路跑完会把它 display:none，抢过来必被覆盖（实测过）。 */
  var _warnedOld = false;
  function checkFresh(d) {
    if (_warnedOld || !d || !d.fetched_at) return;
    var t = Date.parse(String(d.fetched_at).replace(" ", "T"));
    if (!t || isNaN(t)) return;
    var hours = (Date.now() - t) / 3600000;
    if (hours < 48) return;
    _warnedOld = true;
    var old = document.getElementById("covStale");
    if (old) old.remove();
    var el = document.createElement("div");
    el.id = "covStale";
    el.style.cssText = "position:fixed;left:50%;top:64px;transform:translateX(-50%);z-index:99999;"
      + "background:#5c3a05;color:#ffd479;border:1px solid #b7791f;border-radius:10px;"
      + "padding:8px 34px 8px 14px;font-size:12.5px;line-height:1.6;max-width:min(760px,92vw);"
      + "box-shadow:0 8px 24px rgba(0,0,0,.4);text-align:center";
    el.innerHTML = "⚠ 这份快照已经 <b>" + Math.floor(hours) + " 小时</b>没更新了"
      + "（正常每天自动重烘一次）—— 自动更新可能已中断，数据仅供参考。";
    var x = document.createElement("span");
    x.textContent = "×";
    x.title = "知道了，关掉";
    x.style.cssText = "position:absolute;right:10px;top:4px;cursor:pointer;font-size:16px;opacity:.7";
    x.onclick = function () { el.remove(); };
    el.appendChild(x);
    document.body.appendChild(el);
  }

  /* ★ 2026-12-09：顶栏直接写「数据截至 X 小时前」，不必等 48 小时告警才发现自动更新停了。
     时间取 TLE 快照里的 fetched_at（带时分），比 META.date（只有日期）准。 */
  function ageText(t) {
    var h = (Date.now() - t) / 3600000;
    if (h < 0) return "";
    if (h < 1) return "不到 1 小时前";
    if (h < 48) return "约 " + Math.floor(h) + " 小时前";
    return "已 " + Math.floor(h / 24) + " 天没更新";
  }
  function paintAge(t) {
    var sub = document.querySelector("header .brand span");
    if (!sub) return;                      // 大图子页没有顶栏
    var txt = ageText(t);
    if (!txt) return;
    sub.textContent = "千帆 · 中国星网 · 快照 " + META.date + "（" + txt + "）";
  }

  /* ---------------------------------------------------------------- 路由解析 */
  /* 页面里写的是 /api/tle?group=qianfan 这种**绝对路径**。
     绝对路径在 `user.github.io/仓库名/` 子目录下会解析到域名根 → 404，
     所以这里在 fetch 这一层就把它拦下来，换成同目录的 JSON 文件。 */
  function route(url) {
    var s = String(url || "");
    var i = s.indexOf("/api/");
    if (i < 0) return null;
    var rest = s.slice(i + 5);
    var q = {};
    var qi = rest.indexOf("?");
    if (qi >= 0) {
      rest.slice(qi + 1).split("&").forEach(function (kv) {
        if (!kv) return;
        var p = kv.split("=");
        q[decodeURIComponent(p[0])] = decodeURIComponent((p[1] || "").replace(/\+/g, " "));
      });
      rest = rest.slice(0, qi);
    }
    return { path: rest, q: q };
  }

  /* -------------------------------------------------- 历史数据（按需单次加载） */
  /* api/hist.json 有 4~5 MB，只有用户真的点开「组次 / 单星爬升图」时才拉，
     不进首屏。拉一次后缓存住，两个子页共用。 */
  var HIST = null, HIST_P = null;
  function loadHist() {
    if (HIST) return Promise.resolve(HIST);
    if (!HIST_P) {
      HIST_P = origFetch(API + "hist.json")
        .then(function (r) { return r.json(); })
        .then(function (j) { HIST = j; return j; });
    }
    return HIST_P;
  }

  /* 与 server.py 的 /api/batch_hist 分支逐行对应：
     按 metamap 的 batch 过滤 → 取 sat_hist 的曲线 → 按 (launch, name) 排序。
     ★ 改这里必须同步改 server.py，并重跑 build_pages.py 的比对（它会逐组核对）。 */
  function batchHist(hist, grp, bat) {
    var bm = hist.batch_map || {}, sats = hist.sats || {};
    var out = [], label = "";
    Object.keys(bm).forEach(function (norad) {
      var m = bm[norad] || {};
      if ((m.batch || "") !== bat) return;
      var h = sats[norad];
      if (!h) return;
      if (!label) label = m.group || m.mission || ("第 " + (m.batch_index || "?") + " 批");
      out.push({
        norad: String(norad),
        name: h.name || m.obj_name || ("NORAD " + norad),
        launch: h.launch || m.launch_date || "",
        target: h.target,
        src: h.src || grp,
        pts: h.pts || []
      });
    });
    out.sort(function (a, b) {
      var x = a.launch || "", y = b.launch || "";
      if (x < y) return -1;
      if (x > y) return 1;
      return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0);
    });
    return {
      group: grp, batch: bat, label: label || bat,
      base: hist.base, now: hist.now, count: out.length, sats: out
    };
  }

  /* ---------------------------------------------------------------- fetch 接管 */
  if (origFetch) {
    window.fetch = function (input, init) {
      var url = (typeof input === "string") ? input : ((input && input.url) || "");
      var r = route(url);
      if (r) {
        if (r.path === "groups") return origFetch(API + "groups.json");
        if (r.path === "tle") {
          var g = r.q.group || "qianfan";
          // force=1 不再有意义：数据就是构建时那一份
          // ★ 必须过 sanitizeTle：否则烘焙时残留的「刷新中」状态会让页面永远说自己在刷新
          return origFetch(API + "tle-" + encodeURIComponent(g) + ".json")
            .then(function (resp) { return resp.json(); })
            .then(function (d) { return jsonRes(sanitizeTle(d)); });
        }
        if (r.path === "ping") {
          return Promise.resolve(jsonRes({
            boot: "static-" + META.date, server_time: META.date,
            static: true, network: { mode: "snapshot" }, cache: {}
          }));
        }
        if (r.path === "net") {
          return Promise.resolve(jsonRes({ bind: "", port: 0, lan_enabled: false, lan: [], static: true }));
        }
        if (r.path === "status") {
          // 静态站没有后端脚本，也就没有「大图自动更新」这回事 —— 这件事已由下面的
          // 「静态演示版」说明讲清楚，这里回 ok:true，避免同一条信息报两遍。
          return Promise.resolve(jsonRes({
            boot: "static-" + META.date, server_time: META.date,
            network: { mode: "snapshot" }, static: true,
            deliv: { ok: true, why: "", script: "" }
          }));
        }
        if (r.path === "sat_hist") {
          return loadHist().then(function (h) {
            var n = r.q.norad || "";
            var s = (h.sats || {})[n];
            if (!s) return jsonRes({ error: "no history", norad: n });
            var o = { norad: n, base: h.base, now: h.now };
            Object.keys(s).forEach(function (k) { o[k] = s[k]; });
            return jsonRes(o);
          });
        }
        if (r.path === "batch_hist") {
          return loadHist().then(function (h) { return jsonRes(batchHist(h, r.q.group || "", r.q.batch || "")); });
        }
      }
      if (String(url).indexOf("/quit") >= 0) return Promise.resolve(jsonRes({ ok: true }));
      return origFetch(input, init);
    };
  }

  /* 子页（大图里的组次 / 单星视图）只需要 fetch 接管，不再做界面改动 */
  if (IN_RAISE) return;

  /* ------------------------------------------------------------ 界面降级提示 */
  function toast(msg) {
    var b = document.getElementById("covToast");
    if (!b) {
      b = document.createElement("div");
      b.id = "covToast";
      b.style.cssText = "position:fixed;left:50%;bottom:58px;transform:translateX(-50%);z-index:99999;"
        + "background:#fff6e5;border:1px solid #f0d9a8;color:#8a5b00;border-radius:10px;"
        + "padding:8px 14px;font-size:12.5px;line-height:1.5;max-width:min(640px,92vw);"
        + "box-shadow:0 8px 24px rgba(16,32,52,.18);text-align:center;pointer-events:none;transition:opacity .18s";
      document.body.appendChild(b);
    }
    b.textContent = msg;
    b.style.display = "block";
    b.style.opacity = "1";
    clearTimeout(toast._t);
    toast._t = setTimeout(function () {
      b.style.opacity = "0";
      setTimeout(function () { if (b.style.opacity === "0") b.style.display = "none"; }, 190);
    }, 3200);
  }

  function decorate() {
    // 顶栏副标题直接把「快照 + 日期」写出来：桌面一眼可见，手机上这段本来就不显示、不占位
    var sub = document.querySelector("header .brand span");
    if (sub) sub.textContent = "千帆 · 中国星网 · 快照 " + META.date;

    // 「退出程序」在静态站上没有意义（没有本地服务可退）
    var quit = document.getElementById("btnQuit");
    if (quit) quit.style.display = "none";

    // 「刷新 TLE」改成静态提示。用 document 的捕获阶段拦，
    // 这样一定早于按钮自己注册的 click 监听器（主脚本是在 DOMContentLoaded 里注册的）。
    var rf = document.getElementById("btnRefresh");
    if (rf) {
      rf.innerHTML = "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><circle cx='12' cy='12' r='9'/><polyline points='12 7 12 12 15 14'/></svg><span>数据快照</span>";
      rf.title = "静态站数据由 GitHub Actions 每天自动更新一次；本页不能手动刷新，刷新浏览器可拿到最新快照";
    }

    /* ★ 2026-10-25：网页版天生只能「看」，想装到本地得有条路 —— 指向 GitHub Releases。
       只在静态站出现（本文件只被 docs/ 加载，exe 里没有它）；窄屏隐藏（手机上顶栏放不下，
       但右侧「数据状态」里还有同一个入口）。 */
    var dlcss = document.createElement("style");
    dlcss.textContent = "#dlExe{margin-left:8px;text-decoration:none}"
      + "#dlExe:hover{opacity:.85}"
      + "@media (max-width:900px){#dlExe{display:none}}";
    document.head.appendChild(dlcss);
    if (rf && rf.parentNode) {
      var dl = document.createElement("a");
      dl.id = "dlExe";
      dl.className = "btn";
      dl.href = DL_URL;
      dl.target = "_blank";
      dl.rel = "noopener";
      dl.innerHTML = "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M12 3v12'/><polyline points='7 10 12 15 17 10'/><path d='M5 20h14'/></svg><span>下载桌面版</span>";
      dl.title = "桌面版 exe（GitHub Releases，免安装）";
      rf.parentNode.insertBefore(dl, rf.nextSibling);
    }
    document.addEventListener("click", function (e) {
      var t = e.target;
      if (!t || !t.closest) return;
      if (t.closest("#btnRefresh") || t.closest("[data-act='refresh']")) {
        e.preventDefault();
        e.stopPropagation();
        toast("静态演示版：数据截至 " + META.date + "，由 GitHub Actions 每天自动更新一次；本页不能手动刷新，刷新浏览器即可拿到最新一份。");
      }
    }, true);

    // 「数据状态」里补一条说明
    var st = document.getElementById("status");
    if (st && st.parentNode) {
      var d = document.createElement("div");
      d.className = "hint";
      d.style.cssText = "margin-top:8px;padding-top:7px;border-top:1px dashed var(--line);color:var(--muted2)";
      // 2026-12-22 按用户要求：只保留「快照时间 + 数量」，去掉位置说明和下载桌面版两行
      d.innerHTML = "<b>静态演示版</b>　" + META.date + " 的快照，共 " + META.total
        + " 颗（千帆 " + (META.counts.qianfan || 0) + " / 星网低轨 " + (META.counts.gw || 0)
        + "）。";
      st.parentNode.appendChild(d);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", decorate);
  else decorate();
})();
