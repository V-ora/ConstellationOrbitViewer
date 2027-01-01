/* ============================================================================
   移动端 / 触屏配套脚本（2026-10-20）
   ----------------------------------------------------------------------------
   只做四件 index.html 内联脚本里没有的事，不碰原有业务逻辑：
     ① 窄屏抽屉：给左右面板造开关按钮 + 遮罩（桌面宽度下按钮由 CSS 隐藏）
     ② 双指捏合缩放：内联脚本只监听了 wheel（鼠标滚轮），手机上没有滚轮
     ③ 全屏按钮：浏览器在手机上隐藏地址栏，能多出 ~90px 给地球
     ④ 「手机访问」卡片：把局域网地址显示出来，省得去翻命令行

   加载位置：index.html 的 </body> 前，必须在内联主脚本**之后** ——
   这样才能读到大脚本里的顶层 const S（全局词法作用域，后续 classic script 可见）。
   ========================================================================== */
(function () {
  "use strict";

  var S_ = (typeof S !== "undefined") ? S : null;   // 主脚本的状态对象
  var stage = document.getElementById("stage");
  var footer = document.querySelector("footer");
  if (!stage || !footer) return;

  function clamp(v, a, b) { return v < a ? a : (v > b ? b : v); }
  // ★ 必须与 mobile.css 的单栏断点一致（≤900px），否则抽屉状态与布局会各说各话
  function narrow() { return window.innerWidth <= 900; }

  /* ------------------------------------------------------------------ ① 抽屉 */
  var btnL = document.createElement("button");
  var btnR = document.createElement("button");
  var btnF = document.createElement("button");
  btnL.id = "mbLeft"; btnR.id = "mbRight"; btnF.id = "mbFull";
  btnL.type = btnR.type = btnF.type = "button";
  btnL.textContent = "☰"; btnL.title = "星座 / 筛选 / 卫星列表";
  btnR.textContent = "ℹ"; btnR.title = "选中卫星 / 图例 / 数据状态";
  btnF.textContent = "⤢"; btnF.title = "全屏（手机上可多出一截视野）";
  btnL.style.order = "-1"; btnR.style.order = "9"; btnF.style.order = "10";
  footer.appendChild(btnL); footer.appendChild(btnR); footer.appendChild(btnF);

  var mask = document.createElement("div");
  mask.id = "mbMask";
  document.body.appendChild(mask);

  function closeDrawers() {
    document.body.classList.remove("mb-l", "mb-r");
    btnL.classList.remove("on"); btnR.classList.remove("on");
  }
  btnL.addEventListener("click", function () {
    var on = document.body.classList.contains("mb-l");
    closeDrawers();
    if (!on) { document.body.classList.add("mb-l"); btnL.classList.add("on"); }
  });
  btnR.addEventListener("click", function () {
    var on = document.body.classList.contains("mb-r");
    closeDrawers();
    if (!on) { document.body.classList.add("mb-r"); btnR.classList.add("on"); }
  });
  mask.addEventListener("click", closeDrawers);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeDrawers();
  });

  // 抽屉顶部抓手条（下拉关闭）与右上角 ✕ 关闭按钮
  ["left", "right"].forEach(function (id) {
    var a = document.getElementById(id);
    if (!a) return;
    var grab = document.createElement("div");
    grab.className = "mb-grab";
    grab.title = "下拉收起";
    a.appendChild(grab);

    var x = document.createElement("button");
    x.type = "button"; x.className = "mb-x"; x.textContent = "✕"; x.title = "收起面板";
    x.addEventListener("click", closeDrawers);
    a.appendChild(x);

    // 触屏下拉抓手收起底部抽屉（不干扰列表内部滚动）
    var sy = null;
    grab.addEventListener("touchstart", function (e) {
      if (e.touches && e.touches.length === 1) sy = e.touches[0].clientY;
    }, { passive: true });
    grab.addEventListener("touchmove", function (e) {
      if (sy == null || !narrow() || !e.touches || e.touches.length !== 1) return;
      var dy = e.touches[0].clientY - sy;
      if (dy > 0) a.style.transform = "translateY(" + dy + "px)";
    }, { passive: true });
    grab.addEventListener("touchend", function (e) {
      if (sy == null) return;
      var ey = (e.changedTouches && e.changedTouches[0]) ? e.changedTouches[0].clientY : sy;
      var dy = ey - sy;
      sy = null;
      a.style.transform = "";
      if (dy > 64) closeDrawers();
    }, { passive: true });
  });

  // 窄屏文案精简：顶栏标签、按钮与右下浮层短字（回到宽屏自动还原）
  var _shortMap = [
    ["#btnNow", "现在", "回到现在"],
    ["#btnFit", "适配", "适配视野"],
    ["#viewSeg button[data-v='3d']", "3D", "3D 地球"],
    ["#viewSeg button[data-v='2d']", "2D", "2D 地图"],
    ["#viewSeg button[data-v='raise']", "爬升", "轨道爬升图"],
    ["#viewSeg button[data-v='prog']", "进度", "组网进度"],
    ["#viewSeg button[data-v='phase']", "相位", "星座相位"],
    ["#viewSeg button[data-v='pass']", "过境", "过境预报"]
  ];
  function syncMobileText() {
    var m = narrow();
    _shortMap.forEach(function (it) {
      var el = document.querySelector(it[0]);
      if (el) el.textContent = m ? it[1] : it[2];
    });
    var bf = document.getElementById("btnFollow");
    if (bf) {
      var on = (bf.textContent || "").indexOf("开") >= 0;
      bf.textContent = (m ? "跟随：" : "跟随选中：") + (on ? "开" : "关");
    }
    var rf = document.getElementById("btnRefresh");
    if (rf && typeof window.__COV_STATIC__ !== "undefined") {
      rf.textContent = m ? "⏸ 快照" : "⏸ 数据快照";
    }
  }
  syncMobileText();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { setTimeout(syncMobileText, 0); });
  } else {
    setTimeout(syncMobileText, 0);
  }
  // 点击「跟随选中」后窄屏下保持短文案
  var bfEl = document.getElementById("btnFollow");
  if (bfEl) bfEl.addEventListener("click", function () { setTimeout(syncMobileText, 0); });

  // 转回宽屏时一定要把抽屉状态清掉并还原长文案
  window.addEventListener("resize", function () { if (!narrow()) closeDrawers(); syncMobileText(); });

  // 在列表里点一颗星 → 收起抽屉，让人立刻看到地球上的位置
  var list = document.getElementById("list");
  if (list) {
    list.addEventListener("click", function () {
      if (document.body.classList.contains("mb-l")) setTimeout(closeDrawers, 40);
    });
  }

  /* ------------------------------------------------ ③ 全屏（不支持的设备就藏按钮） */
  var de = document.documentElement;
  var fsOK = !!(de.requestFullscreen || de.webkitRequestFullscreen || de.mozRequestFullScreen);
  if (!fsOK) { btnF.style.display = "none"; }
  btnF.addEventListener("click", function () {
    try {
      var cur = document.fullscreenElement || document.webkitFullscreenElement;
      if (cur) { (document.exitFullscreen || document.webkitExitFullscreen).call(document); }
      else { (de.requestFullscreen || de.webkitRequestFullscreen || de.mozRequestFullScreen).call(de); }
    } catch (e) { /* 被浏览器策略挡了就算了，不报错 */ }
  });

  /* ------------------------------------------------------ ② 双指捏合缩放 */
  /* 难点：主脚本用 pointerdown 设了 drag、pointermove 里就拿它转地球，两指同时按下
     会「一边缩放一边乱转」。这里不去改主脚本，改用事件层面把它按住 ——
     第二根手指落下时补发一个 pointercancel，主脚本的 pointercancel 监听器会把
     drag 置空并摘掉 dragging 样式，于是捏合过程中不再旋转。

     ★ 为什么要「延到微任务」里再发，而不是当场发：
       主脚本的画布监听器是在 DOMContentLoaded 的 boot() 里注册的，
       比本文件（普通 script，解析完立刻执行）**更晚**；按注册顺序本文件反而更早。
       当场发 pointercancel 的话，主脚本的 pointerdown 监听器随后才跑，
       又把 drag 重新设上 —— 白取消一场（实测捏合时地球仍被转了 16.8°）。
       放微任务里 ⇒ 本轮 pointerdown 的所有监听器都跑完了才取消，与注册顺序无关。 */
  var live = new Map();
  var pinch = null;

  function fireCancelSoon() {
    var run = function () {
      try { stage.dispatchEvent(new Event("pointercancel")); } catch (e) { }
    };
    if (typeof queueMicrotask === "function") queueMicrotask(run);
    else Promise.resolve().then(run);
  }

  stage.addEventListener("pointerdown", function (e) {
    if (e.pointerType !== "touch") return;
    live.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (live.size === 2) {
      var p = Array.from(live.values());
      var d = Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y);
      var dist0 = (S_ && S_.cam && S_.cam.dist) || 3;
      pinch = { d0: d, dist0: dist0, lastD: 0 };
      fireCancelSoon();                   // 让主脚本停止旋转（见上面的说明）
    }
  });

  stage.addEventListener("pointermove", function (e) {
    if (!live.has(e.pointerId)) return;
    live.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (!pinch || live.size < 2 || !S_ || !S_.cam) return;
    if (S_.view !== "3d" && S_.view !== "2d") return;
    var p = Array.from(live.values());
    var d = Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y);
    // d0 / d 太小的时候比值会疯掉（两指几乎重合），加个下限
    if (pinch.d0 < 24 || d < 24) return;
    // 2D：捏合 = 缩放地图（2026-10-25）；3D：捏合 = 拉近拉远
    if (S_.view === "2d" && S_.zoom2D) {
      var cv2 = document.getElementById("cv2d"), r2 = cv2.getBoundingClientRect();
      var k2 = r2.width ? cv2.width / r2.width : 1;
      var mid = { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2 };
      var f = pinch.lastD ? d / pinch.lastD : 1;
      pinch.lastD = d;
      S_.zoom2D(f, (mid.x - r2.left) * k2, (mid.y - r2.top) * k2);
      return;
    }
    S_.cam.dist = clamp(pinch.dist0 * pinch.d0 / d, 1.14, 45);
  });

  function endPointer(e) {
    if (!live.has(e.pointerId)) return;
    live.delete(e.pointerId);
    if (live.size < 2) pinch = null;
  }
  stage.addEventListener("pointerup", endPointer);
  stage.addEventListener("pointercancel", endPointer);

  // 双指按在画布上时别让浏览器弹「长按选择 / 放大镜」
  stage.addEventListener("contextmenu", function (e) {
    if (e.target && e.target.tagName === "CANVAS") e.preventDefault();
  });

  /* --------------------------------------------------- ④ 「手机访问」卡片 */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  /* ★ 2026-12-09：局域网开关。默认只听本机（同 Wi-Fi 的其他设备访问不到本机服务），
     要手机访问就在这里显式打开；端口已占用时没法原地换绑定地址，
     所以保存后由程序自己重启一次。 */
  function lanToggleBtn(on) {
    var b = document.createElement("button");
    b.className = "btn sm";
    b.style.cssText = "margin-top:7px";
    b.textContent = (on ? "开启局域网访问" : "关闭局域网访问") + "（需重启服务）";
    b.addEventListener("click", function () {
      b.disabled = true;
      b.textContent = "正在保存…";
      fetch("/api/lan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ on: on, restart: true })
      }).then(function (r) { return r.json(); })
        .then(function (j) {
          if (j && j.ok) {
            b.textContent = j.restarting ? "已保存，程序正在重启…" : "已保存，重开程序后生效";
          } else {
            b.textContent = "保存失败，请重试";
            b.disabled = false;
          }
        })
        .catch(function () {
          b.textContent = "保存失败，请重试";
          b.disabled = false;
        });
    });
    return b;
  }

  function renderNet(d) {
    var host = document.getElementById("mbNet");
    if (!host) return;
    // 静态站（GitHub Pages）：没有本地服务，也就没有局域网地址这回事。
    // 2026-12-21 用户要求：这里不再放「静态演示版…」说明，直接留空。
    if (d && d.static) {
      host.innerHTML = '';
      return;
    }
    if (!d || !d.lan_enabled) {
      host.innerHTML = '<div class="mb-hint">局域网访问<b>未开启</b>。'
        + '默认仅监听本机地址（127.0.0.1），同一网络内的其他设备无法访问此服务。</div>';
      host.appendChild(lanToggleBtn(true));
      return;
    }
    var urls = (d.lan || []).filter(Boolean);
    if (!urls.length) {
      host.innerHTML = '<div class="mb-hint">已开启局域网访问，但未检测到可用局域网 IP。'
        + '请确认本机已接入网络。</div>';
      return;
    }
    host.innerHTML = '<div class="mb-hint">同一局域网内的设备可通过浏览器访问：</div>'
      + urls.map(function (u, i) {
        return '<div class="mb-url"><code>' + esc(u) + '</code>'
          + '<button class="btn sm" data-u="' + esc(u) + '">复制</button></div>'
          + (i === 0 ? '' : '');
      }).join("")
      + '<div class="mb-hint" style="margin-top:5px;color:var(--muted2)">'
      + '监听端口 ' + esc(d.port) + '，关闭本程序后连接将中断。</div>';
    host.appendChild(lanToggleBtn(false));
    Array.prototype.forEach.call(host.querySelectorAll("button[data-u]"), function (b) {
      b.addEventListener("click", function () {
        var t = b.getAttribute("data-u");
        var done = function () { b.textContent = "已复制"; setTimeout(function () { b.textContent = "复制"; }, 1200); };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(t).then(done, function () { fallbackCopy(t, done); });
        } else { fallbackCopy(t, done); }
      });
    });
  }

  function fallbackCopy(t, done) {
    // 非 https / 老 WebView 里 navigator.clipboard 不可用，退回 textarea + execCommand
    var ta = document.createElement("textarea");
    ta.value = t; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); done(); } catch (e) { }
    document.body.removeChild(ta);
  }

  var statusBox = document.getElementById("status");
  if (statusBox && statusBox.parentNode) {
    var pane = document.createElement("div");
    pane.id = "mbNet";
    pane.style.cssText = "margin-top:9px;padding-top:8px;border-top:1px dashed var(--line)";
    pane.innerHTML = '<div class="mb-hint">正在探测局域网地址…</div>';
    statusBox.parentNode.insertBefore(pane, statusBox.nextSibling);

    var st = document.createElement("style");
    st.textContent = "#mbNet .mb-hint{color:var(--muted);font-size:11.5px;line-height:1.6}"
      + "#mbNet code{background:var(--panel2);border:1px solid var(--line);border-radius:6px;"
      + "padding:1px 5px;font-size:11.5px;word-break:break-all}"
      + "#mbNet .mb-url{display:flex;align-items:center;gap:6px;margin:5px 0}"
      + "#mbNet .mb-url code{flex:1 1 auto;min-width:0}"
      + "#mbNet .mb-url .btn{flex:none;padding:3px 8px;font-size:11px}";
    document.head.appendChild(st);

    fetch("/api/net", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(renderNet)
      .catch(function () { pane.innerHTML = '<div class="mb-hint">局域网地址探测失败。</div>'; });
  }
})();
