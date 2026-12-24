# -*- coding: utf-8 -*-
"""发射任务表合并：卫星百科自动同步（cache/launches_auto.json）+ 人工维护（data/*.json）。

规则（2026-10-28 定）：
  · 以自动同步表为**底**（每 24 小时由 wiki_launch_sync 更新，新发射当天就会进来）；
  · 再用人工表**逐字段覆盖非空值**（人工核对过的口径优先，但不会把自动值清空）；
  · rocket 统一成「长征八号甲 Y12」的写法（自动源是「长征八号甲Y12」，大图按空格拆分型号/遥号）。

注意：两张表都用 COSPAR 前 8 位（2026-243）作键。
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
AUTO_FP = os.path.join(HERE, "cache", "launches_auto.json")
DERIVED_FP = os.path.join(HERE, "cache", "launches_derived.json")  # 自动识别的新批次占位


def norm_rocket(s):
    """'长征八号甲Y12' → '长征八号甲 Y12'；已带空格的原样返回。"""
    s = (s or "").strip()
    if not s:
        return s
    return re.sub(r"\s*[Yy](\d+)$", r" Y\1", s)


# ---------------------------------------------------------------- 批次名归一（2026-12-21）
# 卫星百科「星网」词条里业务星批次的官方写法是「卫星互联网低轨NN组」，但程序界面
# 自 2024-240 起一直简写成「星网低轨NN组」（27 条历史数据都是简称）。自动同步带来的
# 新批次（2026-243 起）带全称，混在同一张表里就从「低轨27组」直接跳到
# 「卫星互联网低轨28组」，一眼就能看出不齐（用户 2026-12-21 反馈）。
# 这里统一回简称；试验星（星网试验NN组）与高轨（星网高轨0N星）的写法不动。
_MISSION_GW_LO = re.compile(r"^卫星互联网低轨\s*(\d+)\s*组$")


def norm_mission(s, group_key=""):
    s = (s or "").strip()
    if group_key == "gw":
        m = _MISSION_GW_LO.match(s)
        if m:
            return "星网低轨%s组" % m.group(1)
    return s


def load_merged(group_key, hand_fp):
    # 三层优先级（低 → 高）：自动识别占位 < 卫星百科同步 < 人工表
    #   · derived：enroll_new_batches.py 发现的新批次（只有 cospar/日期是确定的）
    #   · auto   ：卫星百科任务表（有组次/火箭/场站，覆盖 derived 的空字段）
    #   · hand   ：人工核对过的表（最高）
    out = {}
    try:
        with open(DERIVED_FP, encoding="utf-8") as f:
            derived = (json.load(f) or {}).get(group_key) or []
    except Exception:
        derived = []
    try:
        with open(AUTO_FP, encoding="utf-8") as f:
            auto = (json.load(f) or {}).get(group_key) or []
    except Exception:
        auto = []
    for r in derived:
        k = (r.get("cospar") or "")[:8]
        if k:
            out[k] = dict(r)
    for r in auto:
        k = (r.get("cospar") or "")[:8]
        if not k:
            continue
        base = out.get(k) or {}
        for kk, vv in r.items():
            if vv:
                base[kk] = vv
        out[k] = base
    try:
        with open(hand_fp, encoding="utf-8") as f:
            hand = json.load(f) or []
    except Exception:
        hand = []
    for r in hand:
        k = (r.get("cospar") or "")[:8]
        if not k:
            continue
        base = out.get(k) or {}
        for kk, vv in r.items():
            if vv:
                base[kk] = vv
        out[k] = base
    # 2026-12-24 根治「研制方标错」：dev 以卫星百科（auto）为准。
    #   之前 hand 中的 dev 过时（低轨30/31组曾写「五院」，wiki 实为「中国科学院微小卫星创新研究院」），
    #   却因为 hand 优先级最高把 wiki 的正确值盖住。此后 wiki 再改研制方，同步后自动生效。
    for r in auto:
        k = (r.get("cospar") or "")[:8]
        if k in out and r.get("dev"):
            out[k]["dev"] = r["dev"]
    rows = []
    for r in out.values():
        r["mission"] = norm_mission(r.get("mission"), group_key)
        # 2026-12-24：derived 占位 group='新批次' 在拿到真 mission 后要清掉，否则
        #   server._upsert_launch 的 group or mission 会把「新批次」当组名（45 颗回归）
        if r.get("group") in ("新批次", "") and r.get("mission"):
            r["group"] = r["mission"]
        r["dev"] = norm_dev(r.get("dev"))
        r["rocket"] = norm_rocket(r.get("rocket"))
        r["site"] = norm_site(r.get("site"))
        rows.append(r)
    rows.sort(key=lambda x: (x.get("time") or "", x.get("cospar") or ""))
    return rows

def model_of(rocket):
    """从火箭串里取出**型号**，用于「运载火箭构成」统计。

    ★ 2026-10-28：'长征六号甲（遥号未公开）' 里没有「空格+遥」，
    原来用 split(' 遥')[0] 会把这整串当成型号，于是它和大部队「长征六号甲」
    被算成两个不同的火箭，在表头单独列一项。这里统一去掉括号说明与遥号。
    """
    s = (rocket or "").strip()
    s = s.split("/")[0].strip()                 # 有上面级时只取主级（长征五号B Y6 / 远征二号 Y2）
    s = re.split(r"[（(]", s)[0]
    s = re.split(r"\s*遥", s)[0]
    # ★ 2026-12-21：遥号已统一成 Y 阿拉伯数字（长征六号甲 Y21），这里也要去掉，
    #   否则每发的完整串都不一样，「运载火箭构成」会变成一发一项。
    s = re.sub(r"\s*[Yy]\d+\s*$", "", s)
    return s.strip()



# ---------------------------------------------------------------- 卫星显示名
_ALIAS = None
_ALIAS_OLD = None   # 兼容旧格式（存的是完整名）：仍然直接替换


def _alias_of(norad):
    """返回 (后缀, 完整名替换, 状态覆盖)。

    后缀用于「千帆极轨XX组?星」这种新命名规则；完整名替换是旧存档格式；
    状态覆盖用于个别不适用常规判定的卫星（如技术试验星）。
    """
    global _ALIAS, _ALIAS_OLD
    if _ALIAS is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "data", "sat_alias.json"), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
        _ALIAS, _ALIAS_OLD = {}, {}
        for k, v in (d or {}).items():
            if isinstance(v, dict):
                _ALIAS[str(k)] = (v.get("suffix") or "", v.get("status") or "")
            elif isinstance(v, str) and v.startswith("（"):
                _ALIAS[str(k)] = (v, "")       # 新格式：只是个后缀
            else:
                _ALIAS_OLD[str(k)] = v         # 旧格式：完整显示名
    suffix, st = _ALIAS.get(str(norad)) or ("", "")
    return suffix, _ALIAS_OLD.get(str(norad)), st


def display_rename(group_kind, sats, name_field="name", norad_field="norad",
                   cospar_field=None, group_of=None):
    """就地改写 sats[i][name_field]，返回 sats。

    group_kind: "qianfan" / "gw"
    group_of:   {cospar8: 组名} 可选，覆盖从 meta 里推断的组名
    """
    by = {}
    for s in sats:
        if cospar_field:
            cs = str(s.get(cospar_field) or "")[:8]
        else:
            cs = str(((s.get("meta") or {}).get("cospar")) or "")[:8]
        if not cs:
            continue
        by.setdefault(cs, []).append(s)

    prefix = "千帆" if group_kind == "qianfan" else "卫星互联网"
    for cs, arr in by.items():
        arr.sort(key=lambda x: int(str(x.get(norad_field) or 0).strip() or 0))
        m0 = (arr[0].get("meta") or {})
        grp = ((group_of or {}).get(cs) or (arr[0].get("gn") or "")
               or (m0.get("group") or "") or (m0.get("mission") or "")).strip()
        # 2026-12-21：组名可能自带「千帆…」「星网…」前缀或「…卫星」后缀，
        # 不清理会拼出「千帆千帆极轨21组卫星S星」这种。
        grp = re.sub(r"^(千帆|卫星互联网|星网)", "", grp).strip()
        grp = re.sub(r"卫星$", "", grp).strip()
        if not grp:
            continue
        for i, s in enumerate(arr):
            norad = s.get(norad_field)
            suffix, whole, force_st = _alias_of(norad)
            if whole:                       # 旧格式：完整名优先，不再套新规则
                s[name_field] = whole
                continue
            raw = str(s.get(name_field) or "")
            letter = None
            mm = re.search(r"OBJECT\s+([A-Z])\b", raw)
            if mm:
                letter = mm.group(1)
            if not letter:
                # 2026-12-24：TLE 缓存若已被写成展示名（「千帆极轨26组K星」），就找不到 OBJECT K；
                #   原来会落到 NORAD 序号兜底 → 26组删掉 H 星 100709 后，100711 被显示成 H 星。
                #   先从现名的「X星」取字母；再从 meta.obj_name 的「OBJECT X」取。
                mm_name = re.search(r"([A-Z])星", raw)
                if mm_name:
                    letter = mm_name.group(1)
            if not letter:
                mm_obj = re.search(r"OBJECT\s+([A-Z])\b", str((s.get("meta") or {}).get("obj_name") or ""))
                if mm_obj:
                    letter = mm_obj.group(1)
            if not letter:
                csm = re.search(r"([A-Z])$", str(((s.get("meta") or {}).get("cospar")) or ""))
                if csm:
                    letter = csm.group(1)
            if not letter and group_kind != "qianfan":
                # 2026-12-24：国网大图 sats 有完整 COSPAR（ides，如 2024-240J）——用它取字母，
                #   否则 25 颗星的字母会落到 chr(65+i) 与 API 的 COSPAR 字母不一致。
                #   千帆按既有口径用序号字母（不改）。
                _idm = re.search(r"([A-Z])$", str(s.get("ides") or ""))
                if _idm:
                    letter = _idm.group(1)
            if not letter:
                letter = chr(65 + i) if i < 26 else str(i + 1)
            s[name_field] = "%s%s%s星%s" % (prefix, grp, letter, suffix)
            if force_st:
                s.setdefault("meta", {})["force_status"] = force_st
    return sats

# ---------------------------------------------------------------- 站点名归一
# 2026-10-28：三份源对同一发射场的写法各不相同 ——
#   人工表（千帆）  : 海南商发 LC-1      ← 与其它两处不一致
#   人工表（星网）  : 海南商发 LCC-1
#   卫星百科自动同步 : 海商 LCC-1
# 统一成「海南商发 LCC-n」。只对「海南商发/海商」前缀生效，
# 避免把「文昌 LC-101」「太原 LC-9A」这类误改成 LCC。
_SITE_PREFIX = ("海商 ", "海南商发 ")
_SITE_LC = ("海南商发 LC-", "海南商发 LCC-")


# ---------------------------------------------------------------- 研制单位归一（2026-12-21）
# 卫星百科的「研发机构」列里，「上海微小卫星工程中心」与「中国科学院微小卫星创新研究院」
# 是同一家（前者是后者的工程总体单位），同一张表里出现两种写法很扎眼。按用户口径统一写
# 「微小」；其余单位（五院、格思航天、银河航天等）原样保留。
_DEV_MICRO = ("上海微小卫星工程中心", "中国科学院微小卫星创新研究院",
              "中科院微小卫星创新研究院", "微小卫星创新研究院",
              "上海微小卫星", "中科院微小卫星")


def norm_dev(s):
    s = (s or "").strip()
    if not s:
        return s
    for k in _DEV_MICRO:
        if k in s:
            return "微小"
    return s


def norm_site(s):
    s = (s or "").strip()
    for a, b in zip(_SITE_PREFIX[::2], _SITE_PREFIX[1::2]):
        if s.startswith(a):
            s = b + s[len(a):]
            break
    if s.startswith(_SITE_LC[0]):
        s = _SITE_LC[1] + s[len(_SITE_LC[0]):]
    return s
