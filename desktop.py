# -*- coding: utf-8 -*-
"""星座轨道实时查看器 —— 桌面版入口（不依赖浏览器，2026-10-01）

与 server.py（浏览器版）共用全部后端逻辑：本文件只做两件事——
  1. 在后台线程里把 HTTP 服务跑起来（复用 server.py 的 bind_server / load_launches /
     预取线程，跳过「开浏览器 + 复制剪贴板」那套）；
  2. 用 pywebview(WebView2) 开一个独立应用窗口加载页面。窗口关掉 = 程序退出；
     页面右下「退出程序」按钮（/quit）同样直接结束进程。

注意：webview.start() 必须在主线程；服务线程为 daemon，窗口关闭随之结束。
"""
import ctypes
import os
import sys
import threading
import webbrowser

# 打包成无控制台 exe 后，PyInstaller 的 sys.stdout 是 NullWriter（不是 None），
# server.py 里的 None 判断接不住 → 日志全被丢弃。这里在 import server 之前
# 主动重定向到带大小轮转的 run.log（上限 2 MB，保留 .1），避免长期运行无限增长。
class _RotatingLog(object):
    def __init__(self, path, max_bytes=2 * 1024 * 1024):
        self._path = path
        self._max = max_bytes
        self._lock = threading.Lock()
        self._f = open(path, "a", encoding="utf-8", buffering=1)

    def write(self, data):
        if not data:
            return 0
        with self._lock:
            try:
                if self._f.tell() > self._max:
                    self._f.close()
                    bak = self._path + ".1"
                    if os.path.exists(bak):
                        os.remove(bak)
                    os.replace(self._path, bak)
                    self._f = open(self._path, "a", encoding="utf-8", buffering=1)
                self._f.write(data)
            except Exception:
                pass
        return len(data)

    def flush(self):
        with self._lock:
            try:
                self._f.flush()
            except Exception:
                pass


def _msgbox(title, text, flags=0x40):
    """Windows 原生提示框（仅提示信息，不依赖 WebView2）。"""
    try:
        if os.name == "nt":
            ctypes.windll.user32.MessageBoxW(0, str(text), str(title), flags)
    except Exception:
        pass


_SINGLE_INSTANCE_HANDLE = None


def _acquire_single_instance():
    """防止双击两次 exe 启动两个后端争用缓存与日志。返回 True=首次实例。"""
    global _SINGLE_INSTANCE_HANDLE
    if os.name != "nt":
        return True
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\ConstellationOrbitViewer_SingleInstance")
        if not handle:
            return True
        if kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _SINGLE_INSTANCE_HANDLE = handle
        return True
    except Exception:
        return True


if getattr(sys, "frozen", False):
    _log_dir = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.dirname(sys.executable),
                            "ConstellationOrbitViewer")
    try:
        os.makedirs(_log_dir, exist_ok=True)
        _rot = _RotatingLog(os.path.join(_log_dir, "run.log"))
        sys.stdout = _rot
        sys.stderr = _rot
    except Exception:
        pass

import server   # 同目录，复用后端（模块级无副作用，main() 仅在直接运行时触发）

import webview


def start_backend(port=8770):
    """把 HTTP 服务跑起来（等价于 server.main() 去掉浏览器/剪贴板部分）。返回 url。"""
    # ★ 2026-12-09：默认只监听本机。原先默认绑 0.0.0.0 —— 同一个 Wi-Fi 下任何设备都能访问
    #   本机服务、甚至 POST /quit 把程序关掉。要让手机看：页面「数据状态 → 手机访问」里
    #   显式打开（写进 settings.json，以后自动生效），或启动前设环境变量 COV_LAN=1。
    lan = server.lan_enabled_setting()
    host = "0.0.0.0" if lan else "127.0.0.1"
    server.init_allowed_hosts(host)      # 同步 Host 白名单，否则手机访问会被 403
    srv, real_port = server.bind_server(port, host)
    url = "http://127.0.0.1:%d/" % real_port
    server.load_launches()
    server.probe_st_credentials()        # SpaceTrack 版缺凭据时，界面直接给出说明
    server.maybe_start_wiki_sync(delay=20.0)
    server.start_hist_backfill(delay=90.0)   # 并入本地补抓历史 + 每 24 小时自动补齐缺历史的新星
    server.maybe_start_deliverables_refresh(delay=60.0)   # 每 24 小时重生成两张爬升大图
    server.start_update_check(delay=15.0)   # 后台查新版本：不阻塞启动、失败静默
    if real_port != port:
        server.log("提示：端口 %d 被占用，已改用 %d" % (port, real_port))
    if lan:
        _urls = server.lan_urls(real_port)
        server.log("局域网模式：%s" % (", ".join(_urls) if _urls else "未探测到本机 IP"))
    else:
        server.log("仅本机模式：手机无法访问（页面「数据状态 → 手机访问」里可开启）")

    # 预取线程：与 server.main() 相同（出口判定 + 过期缓存刷新）
    def _prefetch_all():
        try:
            server.resolve_network()
        except Exception:
            pass
        for k in server.GROUPS:
            try:
                server.load_tle(k)
            except Exception as e:
                server.log("预取 %s 失败：%s" % (k, e))

    threading.Thread(target=_prefetch_all, daemon=True, name="prefetch").start()
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    return url


def _icon_path():
    """窗口图标：与 exe 图标同一个文件（打包时随 assets/ 一起进 _MEIPASS）。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, "assets", "logo.ico")
    return p if os.path.isfile(p) else None


def main():
    if not _acquire_single_instance():
        _msgbox("星座轨道实时查看器",
                "程序已在运行中，请查看任务栏或浏览器窗口；\n"
                "如需重启，请先关闭已有窗口。")
        return
    url = start_backend(8770)
    server.log("桌面版窗口启动：%s（关闭窗口即退出程序）" % url)
    webview.create_window(
        "星座轨道实时查看器",
        url,
        width=1400, height=860,
        min_size=(1000, 620),
        background_color="#f4f7fb",
    )
    icon = _icon_path()
    try:
        # 新版 pywebview 的 start() 支持 icon=；老版本没有这个参数 → 退回无图标启动。
        # exe 自身的图标已由 PyInstaller 写进资源，这里只是让窗口标题栏也用同一个。
        if icon:
            webview.start(icon=icon)
        else:
            webview.start()
    except TypeError:
        webview.start()
    except Exception as e:
        server.log("WebView2 启动失败，回退至系统浏览器：%s" % e)
        _msgbox("星座轨道实时查看器",
                "桌面窗口组件（WebView2）启动失败，已改为用默认浏览器打开。\n"
                "地址：%s\n详情：%s" % (url, e), flags=0x30)
        try:
            webbrowser.open(url)
            threading.Event().wait()
        except (KeyboardInterrupt, SystemExit):
            pass
    server.log("窗口已关闭，程序退出。")


if __name__ == "__main__":
    main()
