# -*- coding: utf-8 -*-
"""给「组次单独爬升图」（raise_batch_panel.html）加时间范围滑块（2026-12-21 用户要求）。

大图底部那条滑块可以拖两端改窗口、拖中段平移；单独爬升图原来只能看全时段，
新批次只有十几天还好，老批次跨度一两年就挤成一条。这里复用同一套交互：
  · BP.tmin / BP.tmax  当前窗口（天，相对 DATA.t0）
  · BP.slim            量程 = 该批次数据的最小~最大
  · 拖把手/拖中段 → 重画；窗口外的曲线用 clip 裁掉
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "raise_batch_panel.html")

CSS = """  /* ---------- 时间范围滑块（2026-12-21）：与大图同款，拖两端改窗口 / 拖中段平移 ---------- */
  .bptbar{position:relative;height:28px;margin:8px 2px 0;user-select:none;touch-action:none;cursor:pointer}
  .bptbar .tk{position:absolute;left:0;right:0;top:11px;height:6px;background:#e2e8f2;border-radius:3px}
  .bptbar .tsel{position:absolute;top:11px;height:6px;background:#2f5597;opacity:.5;border-radius:3px}
  .bptbar .th{position:absolute;top:3px;width:13px;height:22px;margin-left:-6.5px;background:#fff;
              border:2px solid #2f5597;border-radius:5px;cursor:ew-resize;
              box-shadow:0 1px 4px rgba(20,40,80,.28);z-index:2}
"""

TBAR_HTML = """  <div class="bptbar" id="bpTbar" title="拖两端改时间窗口，拖中段平移">
    <div class="tk"></div><div class="tsel" id="bpTsel"></div>
    <div class="th" id="bpThL"></div><div class="th" id="bpThR"></div>
  </div>
"""

JS_STATE = """
  /* ---- 时间滑块状态（2026-12-21）---- */
  var bpTbar = document.getElementById('bpTbar');
  var bpTsel = document.getElementById('bpTsel');
  var bpThL = document.getElementById('bpThL'), bpThR = document.getElementById('bpThR');
  var _bpDrag = null, _bpX0 = 0, _bpA0 = 0, _bpB0 = 0;
  function bpSbw() { return bpTbar ? (bpTbar.clientWidth || 1) : 1; }
  function bpSyncTbar() {
    if (!bpTbar || !BP.slim) return;
    var w = bpSbw(), sp = BP.slim[1] - BP.slim[0] || 1;
    var a = Math.max(0, Math.min(1, (BP.tmin - BP.slim[0]) / sp));
    var b = Math.max(0, Math.min(1, (BP.tmax - BP.slim[0]) / sp));
    bpThL.style.left = (a * w) + 'px'; bpThR.style.left = (b * w) + 'px';
    bpTsel.style.left = (a * w) + 'px';
    bpTsel.style.width = Math.max(0, (b - a) * w) + 'px';
  }
  function bpClampT() {
    if (!BP.slim) return;
    var sp = BP.slim[1] - BP.slim[0];
    var w = BP.tmax - BP.tmin;
    if (w >= sp) { BP.tmin = BP.slim[0]; BP.tmax = BP.slim[1]; return; }
    if (BP.tmin < BP.slim[0]) { BP.tmin = BP.slim[0]; BP.tmax = BP.tmin + w; }
    if (BP.tmax > BP.slim[1]) { BP.tmax = BP.slim[1]; BP.tmin = BP.tmax - w; }
  }
  function bpSbDown(which, e) {
    _bpDrag = which; _bpX0 = e.clientX; _bpA0 = BP.tmin; _bpB0 = BP.tmax;
    e.preventDefault(); e.stopPropagation(); document.body.style.cursor = 'ew-resize';
  }
  if (bpTbar) {
    bpThL.addEventListener('pointerdown', function (e) { bpSbDown('L', e); });
    bpThR.addEventListener('pointerdown', function (e) { bpSbDown('R', e); });
    bpTsel.addEventListener('pointerdown', function (e) { bpSbDown('M', e); });
    bpTbar.addEventListener('pointerdown', function (e) { if (_bpDrag === null) bpSbDown('M', e); });
    window.addEventListener('pointermove', function (e) {
      if (!_bpDrag || !BP.slim) return;
      var sp = BP.slim[1] - BP.slim[0] || 1;
      var dt = (e.clientX - _bpX0) / bpSbw() * sp;
      var minW = Math.max(2, sp * 0.04);          // 最小窗口，保证把手抓得住
      if (_bpDrag === 'M') { BP.tmin = _bpA0 + dt; BP.tmax = _bpB0 + dt; bpClampT(); }
      else if (_bpDrag === 'L') {
        BP.tmin = Math.min(_bpA0 + dt, BP.tmax - minW);
        if (BP.tmin < BP.slim[0]) BP.tmin = BP.slim[0];
      } else {
        BP.tmax = Math.max(_bpB0 + dt, BP.tmin + minW);
        if (BP.tmax > BP.slim[1]) BP.tmax = BP.slim[1];
      }
      bpDraw();
    });
    window.addEventListener('pointerup', function () { _bpDrag = null; document.body.style.cursor = ''; });
    window.addEventListener('pointercancel', function () { _bpDrag = null; document.body.style.cursor = ''; });
    window.addEventListener('resize', function () { if (bpEl.style.display !== 'none') { bpDraw(); } });
  }
"""


def patch():
    t = io.open(P, encoding="utf-8").read()
    n = 0

    # 1) CSS
    if ".bptbar{" not in t:
        i = t.find("#bpEmpty{")
        j = t.find("\n", i) + 1
        t = t[:j] + CSS + t[j:]
        n += 1

    # 2) HTML：插在 .bwrap 之后
    if 'id="bpTbar"' not in t:
        anchor = '<div class="bwrap" id="bpWrap"><canvas id="bpCv"></canvas></div>'
        i = t.find(anchor)
        if i < 0:
            raise SystemExit("找不到 bwrap")
        j = i + len(anchor)
        t = t[:j] + "\n" + TBAR_HTML + t[j:]
        n += 1

    # 3) BP 状态里加窗口字段
    old = "var BP = { key: null, series: [], hoverT: null, geom: null };"
    if "tmin: 0, tmax: 0" not in t:
        t = t.replace(old, "var BP = { key: null, series: [], hoverT: null, geom: null,\n"
                           "             tmin: 0, tmax: 0, slim: null };", 1)
        n += 1

    # 4) 滑块逻辑：插在 bpHide 之前
    if "function bpSyncTbar" not in t:
        anchor = "  function bpHide() {"
        i = t.find(anchor)
        if i < 0:
            raise SystemExit("找不到 bpHide")
        t = t[:i] + JS_STATE + "\n" + t[i:]
        n += 1

    # 5) bpHide 里重置窗口
    old_hide = ("    bpEl.style.display = 'none';\n"
                "    BP.key = null; BP.series = []; BP.hoverT = null; BP.geom = null;")
    if old_hide in t:
        t = t.replace(old_hide,
                      "    bpEl.style.display = 'none';\n"
                      "    BP.key = null; BP.series = []; BP.hoverT = null; BP.geom = null;\n"
                      "    BP.slim = null;", 1)
        n += 1

    # 6) bpDraw：时间范围改用窗口，高度范围仍取全量（拖动时 Y 轴不跳）
    old_t = """    var t0 = Infinity, t1 = -Infinity, a0 = Infinity, a1 = -Infinity;
    S.forEach(function (s) {
      t0 = Math.min(t0, s.pts[0][0]);
      t1 = Math.max(t1, s.pts[s.pts.length - 1][0]);
      s.pts.forEach(function (p) { a0 = Math.min(a0, p[1]); a1 = Math.max(a1, p[1]); });
      if (s.target) { a0 = Math.min(a0, s.target); a1 = Math.max(a1, s.target); }
    });"""
    new_t = """    // 高度范围取全量（拖动时间轴时 Y 轴不跟着跳），时间范围取当前窗口
    var a0 = Infinity, a1 = -Infinity;
    S.forEach(function (s) {
      s.pts.forEach(function (p) { a0 = Math.min(a0, p[1]); a1 = Math.max(a1, p[1]); });
      if (s.target) { a0 = Math.min(a0, s.target); a1 = Math.max(a1, s.target); }
    });
    if (!BP.slim) {
      var _lo = Infinity, _hi = -Infinity;
      S.forEach(function (s) {
        s.pts.forEach(function (p) { _lo = Math.min(_lo, p[0]); _hi = Math.max(_hi, p[0]); });
      });
      if (_lo === Infinity) { _lo = 0; _hi = 1; }
      BP.slim = [_lo, _hi];
      BP.tmin = _lo; BP.tmax = _hi;
    }
    var t0 = BP.tmin, t1 = Math.max(BP.tmax, BP.tmin + 1);"""
    if old_t in t:
        t = t.replace(old_t, new_t, 1)
        n += 1

    # 7) 曲线裁剪：窗口外的点画到坐标区外会盖住轴
    old_curve = """    // 主曲线
    ctx.lineJoin = 'round';"""
    new_curve = """    // 主曲线（裁剪到坐标区：拖小时间窗后，窗外点不能画到轴外）
    ctx.save();
    ctx.beginPath(); ctx.rect(L, T, pw, ph); ctx.clip();
    ctx.lineJoin = 'round';"""
    if old_curve in t:
        t = t.replace(old_curve, new_curve, 1)
        # 在曲线循环结束后 restore
        old_end = """      ctx.stroke();
    });
    // 悬停竖线"""
        new_end = """      ctx.stroke();
    });
    ctx.restore();
    // 悬停竖线"""
        if old_end in t:
            t = t.replace(old_end, new_end, 1)
            n += 1
        n += 1

    # 8) bpDraw 末尾同步滑块
    old_tail = """    ctx.restore();
  }

  function bpOpen(x, tr) {"""
    new_tail = """    ctx.restore();
    bpSyncTbar();
  }

  function bpOpen(x, tr) {"""
    if old_tail in t:
        t = t.replace(old_tail, new_tail, 1)
        n += 1

    # 9) bpOpen：打开时重置窗口到全量
    old_open = """    BP.key = key; BP.hoverT = null;"""
    new_open = """    BP.key = key; BP.hoverT = null; BP.slim = null;"""
    if old_open in t:
        t = t.replace(old_open, new_open, 1)
        n += 1

    io.open(P, "w", encoding="utf-8", newline="").write(t)
    return n


if __name__ == "__main__":
    print("raise_batch_panel.html 改动 %d 处" % patch())