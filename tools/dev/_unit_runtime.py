# -*- coding: utf-8 -*-
"""离线单元测试：2026-12-09 新加的三块运行时逻辑。

  · _ver_tuple            —— 版本号比较（补丁号不能被截断，否则老用户永远收不到更新提示）
  · lan_enabled_setting   —— 局域网开关的优先级（COV_LAN > settings.json > 默认关）
  · probe_st_credentials  —— SpaceTrack 版缺凭据时必须把「怎么办」摆到界面上

全是纯本地逻辑：不联网、不起服务、不碰真实设置（settings.json 指向临时目录）。
"""
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import server as S

ok = fail = 0


def chk(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print("PASS", name, extra)
    else:
        fail += 1
        print("FAIL", name, extra)


# ================================================================ _ver_tuple
chk("三段版本号", S._ver_tuple("v2026.12.09") == (2026, 12, 9), S._ver_tuple("v2026.12.09"))
chk("不带 v 也认", S._ver_tuple("2026.12.09") == (2026, 12, 9), S._ver_tuple("2026.12.09"))
chk("四段补丁号不截断", S._ver_tuple("v2026.12.09.1") == (2026, 12, 9, 1),
    S._ver_tuple("v2026.12.09.1"))
chk("补丁号大于基线", S._ver_tuple("v2026.12.09.1") > S._ver_tuple("v2026.12.09"))
chk("空串返回 None", S._ver_tuple("") is None)
chk("非数字返回 None", S._ver_tuple("v2026.12.beta") is None)
chk("空段与前后空白不影响", S._ver_tuple("  v2026..12.09 ") == (2026, 12, 9),
    S._ver_tuple("  v2026..12.09 "))


def has_new(cur, tag):
    """check_update_once() 里判定「有没有新版本」的那一行。"""
    c, n = S._ver_tuple(cur), S._ver_tuple(tag)
    return (n > c) if (c and n) else (tag.lstrip("vV") != cur)


chk("老用户能收到补丁更新", has_new("2026.12.09", "v2026.12.09.1") is True)
chk("已是最新不误报", has_new("2026.12.09.1", "v2026.12.09.1") is False)
chk("远端更旧不提示", has_new("2026.12.09.1", "v2026.12.09") is False)
chk("跨月更新", has_new("2026.12.09", "v2026.12.10") is True)

# ================================================================ lan_enabled_setting
_tmp = tempfile.mkdtemp(prefix="cov_unit_")
S.SETTINGS_PATH = os.path.join(_tmp, "settings.json")
_env_keep = os.environ.pop("COV_LAN", None)


def _write_setting(v):
    with io.open(S.SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump({"lan": v}, f)


def _clear_setting():
    if os.path.exists(S.SETTINGS_PATH):
        os.remove(S.SETTINGS_PATH)


try:
    _clear_setting()
    chk("没有设置文件 → 默认关", S.lan_enabled_setting() is False)

    _write_setting(False)
    chk("设置文件写 false → 关", S.lan_enabled_setting() is False)

    _write_setting(True)
    chk("设置文件写 true → 开", S.lan_enabled_setting() is True)

    os.environ["COV_LAN"] = "0"
    chk("环境变量 0 压过设置文件（开→关）", S.lan_enabled_setting() is False)

    _write_setting(False)
    os.environ["COV_LAN"] = "1"
    chk("环境变量 1 压过设置文件（关→开）", S.lan_enabled_setting() is True)

    for _v, _want in (("true", True), ("yes", True), ("on", True),
                      ("false", False), ("no", False), ("off", False)):
        os.environ["COV_LAN"] = _v
        chk("环境变量 %s → %s" % (_v, _want), S.lan_enabled_setting() is _want)

    os.environ["COV_LAN"] = "garbage"
    chk("环境变量不认得 → 回落设置文件", S.lan_enabled_setting() is False)
    os.environ["COV_LAN"] = ""
    chk("环境变量为空 → 回落设置文件", S.lan_enabled_setting() is False)
finally:
    if _env_keep is None:
        os.environ.pop("COV_LAN", None)
    else:
        os.environ["COV_LAN"] = _env_keep

# ================================================================ probe_st_credentials
_keep_src, _keep_log = S.DATA_SRC, S.log
S.log = lambda *a, **k: None          # 单测不该往缓存目录写日志


class _FakeST(object):
    def __init__(self, pair):
        self._pair = pair

    def credentials(self):
        return self._pair


class _BoomST(object):
    def credentials(self):
        raise RuntimeError("boom")


try:
    S.DATA_SRC = "celestrak"
    S.probe_st_credentials()
    chk("CelesTrak 版不检查凭据", S.ST_CRED_MISSING is False and S.ST_CRED_HINT == "")

    S.DATA_SRC = "spacetrack"
    S.st_source = _FakeST(("me@example.com", "pw"))
    S.probe_st_credentials()
    chk("凭据齐全 → 不提示", S.ST_CRED_MISSING is False and S.ST_CRED_HINT == "")

    S.st_source = _FakeST((None, None))
    S.probe_st_credentials()
    chk("缺凭据 → 置标记", S.ST_CRED_MISSING is True)
    chk("缺凭据 → 提示讲清怎么放文件", "spacetrack.txt" in S.ST_CRED_HINT)
    chk("缺凭据 → 提示讲清要注册账号", "注册" in S.ST_CRED_HINT)
    chk("缺凭据 → 提示建议改用 CelesTrak 版", "CelesTrak" in S.ST_CRED_HINT)

    S.st_source = _FakeST(("me@example.com", ""))
    S.probe_st_credentials()
    chk("只有账号没密码 → 同样算缺凭据", S.ST_CRED_MISSING is True)

    S.st_source = _BoomST()
    S.probe_st_credentials()
    chk("读凭据抛异常 → 也按缺凭据处理（不能静默）", S.ST_CRED_MISSING is True)
finally:
    S.DATA_SRC, S.log = _keep_src, _keep_log

print()
print("== 运行时逻辑单测: %d 通过 / %d 失败 ==" % (ok, fail))
sys.exit(1 if fail else 0)
