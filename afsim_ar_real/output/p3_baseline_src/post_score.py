#!/usr/bin/env python3
"""离线计分：从 AFSIM EVT 日志计算 2x2 实验指标。
仿真内不写盘、不插无关周期事件（避免扰动随机数），计分完全在后处理完成。

用法：python post_score.py [case_AA case_AB case_BA case_BB]
输出：output/<case>_score.csv

计分语义（照抄 CMO 原剧本七项，全记美方 EEUU 名下）：
  radar_neutralized +50 / s300_destroyed +75 / hvt_secured +250 /
  helo_down -75 / safe_return +65 / civilian_killed -50 / defeat -5000

P0-3 真实事件链：
  - hvt_secured：真实运输直升机 mh47_extortion_1 触发 hvt_marker 里程碑（飞抵目标区）
                且未被击落 —— 对应"活捉 Kingmaker"，不再用"炸毁 HVT"推断。
  - safe_return：同一直升机触发 return_marker 且存活 —— 安全撤离（压缩时间窗抽象）。
  - helo_down  ：真实直升机平台 PLATFORM_BROKEN —— 替换原先"用蓝机损失占位"。
  - defeat     ：直升机被击落且未先完成活捉 —— 任务失败标志。
"""
import sys
import csv
from pathlib import Path

CASES = sys.argv[1:] or ["case_AA", "case_AB", "case_BA", "case_BB"]
OUT = Path("output")

POINTS = {
    "radar_neutralized": 50,
    "s300_destroyed": 75,
    "hvt_secured": 250,
    "helo_down": -75,
    "safe_return": 65,
    "civilian_killed": -50,
    "defeat": -5000,
}

# 实体目标平台前缀（用于识别真实毁伤，排除弹体自身）
ENTITY_PREFIX = ("sam_bn_", "buk_bn_", "hvt_", "civilian_", "red_ew_radar", "blue_strike_")
HELO = "mh47_extortion_1"


def analyze(case):
    evt = OUT / f"{case}.evt"
    lines = evt.read_text(encoding="utf8", errors="replace").splitlines() if evt.exists() else []
    counts = {k: 0 for k in ("WEAPON_FIRED", "WEAPON_HIT", "WEAPON_MISSED",
                             "PLATFORM_BROKEN", "TASK_ASSIGNED",
                             "LOCAL_TRACK_INITIATED", "OPERATING_LEVEL_CHANGED")}
    blue_fired = red_fired = 0
    broken_entities = []
    helo_broken = False
    helo_broken_t = None
    hvt_marker_t = None
    return_marker_t = None

    for ln in lines:
        for k in counts:
            if k in ln:
                counts[k] += 1
                break
        # 里程碑: SENSOR_TURNED_ON mh47_extortion_1 Sensor: hvt_marker
        if "SENSOR_TURNED_ON" in ln and HELO in ln:
            if "hvt_marker" in ln and hvt_marker_t is None:
                hvt_marker_t = ln.split()[0]
            if "return_marker" in ln and return_marker_t is None:
                return_marker_t = ln.split()[0]
        if "WEAPON_FIRED" in ln:
            parts = ln.split()
            shooter = parts[2] if len(parts) > 2 else ""
            # P1 制空维度：蓝方计入打击机(UCAV)+舰载联队战机；红方计入 SAM 营+战斗机
            if shooter.startswith(("blue_strike", "f35c", "f18f")):
                blue_fired += 1
            elif "sam_bn" in shooter or "buk_bn" in shooter or shooter.startswith("su30"):
                red_fired += 1
        if "PLATFORM_BROKEN" in ln:
            parts = ln.split()
            name = parts[2] if len(parts) > 2 else ""
            if name == HELO:
                helo_broken = True
                helo_broken_t = parts[0]
            is_weapon = any(x in name for x in ("_sam_", "_gps_bomb", "_glide_bomb", "_mrm", "_srm"))
            if not is_weapon and name.startswith(ENTITY_PREFIX):
                broken_entities.append(name)

    # 角色毁伤 -> CMO 计分
    # 精确累加口径（还原原剧本）：每雷达 +50、每营 +75，可重复计分。
    # 同时保留 set 去重口径（radar/site 各只计一次）供对比。
    destroyed = set()   # 去重口径（radar_neutralized / s300_destroyed 只 add 一次）
    radar_kills = 0     # 累加：被打掉的雷达数（acq / ew_radar）
    site_kills = 0      # 累加：被打掉的防空阵地本体数（营）
    for n in broken_entities:
        if "acq" in n or "radar" in n:
            destroyed.add("radar_neutralized")
            radar_kills += 1
        # 防空阵地本体（S-300 营 / Buk 营）被毁 -> s300_destroyed +75（Buk 与 S-300 同级）
        if "sam_bn_1" in n or "sam_bn_2" in n or "buk_bn_1" in n or "buk_bn_2" in n:
            if "acq" not in n and "lnch" not in n and "ttr" not in n:
                destroyed.add("s300_destroyed")
                site_kills += 1
        if "civilian" in n:
            destroyed.add("civilian_killed")
    # HVT 不再由"炸毁"推断：地面目标被炸不记活捉分（活捉必须活着）

    def t_sec(t):
        if not t:
            return 1e9
        p = t.split(":")
        return int(p[0]) * 3600 + int(p[1]) * 60 + float(p[2])

    # 活捉：直升机触发 hvt_marker 且此前未被击落
    if hvt_marker_t is not None and (not helo_broken or t_sec(hvt_marker_t) < t_sec(helo_broken_t)):
        destroyed.add("hvt_secured")
    # 安全返航：return_marker 触发且直升机未被击落
    if return_marker_t is not None and (not helo_broken or t_sec(return_marker_t) < t_sec(helo_broken_t)):
        destroyed.add("safe_return")
    # 直升机被击落 -> helo_down；若此前未完成活捉 -> 任务失败
    if helo_broken:
        destroyed.add("helo_down")
        if "hvt_secured" not in destroyed:
            destroyed.add("defeat")

    # 时序脆弱性诊断：活捉与被击落的时间差过小，结论依赖该窗口，标记警示（不改分数）。
    timing_gap = None
    if hvt_marker_t is not None and helo_broken:
        timing_gap = round(t_sec(helo_broken_t) - t_sec(hvt_marker_t), 1)
    fragile = 1 if (timing_gap is not None and 0 <= timing_gap < 60) else 0
    # 返航里程碑脆弱性诊断（标定 v2 6.1-3）：return_marker 与被击落的时间差过小（<60s），
    # safe_return +65 依赖该竞速窗口。只作警示，不改任何计分项。
    return_gap = None
    if return_marker_t is not None and helo_broken:
        return_gap = round(t_sec(helo_broken_t) - t_sec(return_marker_t), 1)
    return_fragile = 1 if (return_gap is not None and 0 <= return_gap < 60) else 0

    # 去重口径：雷达/营各只计一次（旧口径，保留对比）
    total_dedup = sum(POINTS[k] for k in destroyed)
    # 精确累加口径（主口径）：二值项不变，雷达/营按数量累加
    fixed_items = {k: POINTS[k] for k in destroyed
                   if k not in ("radar_neutralized", "s300_destroyed")}
    total_accum = (sum(fixed_items.values())
                   + radar_kills * POINTS["radar_neutralized"]
                   + site_kills * POINTS["s300_destroyed"])
    return (counts, blue_fired, red_fired, broken_entities, destroyed, total_accum,
            total_dedup, radar_kills, site_kills,
            hvt_marker_t, return_marker_t, helo_broken, timing_gap, fragile,
            return_gap, return_fragile)


rows = []
for case in CASES:
    (counts, bf, rf, ents, destroyed, total, total_dedup, radar_kills, site_kills,
     hvt_t, ret_t, hb, gap, fragile, rgap, rfragile) = analyze(case)
    out = OUT / f"{case}_score.csv"
    with out.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value"])
        for k, v in counts.items():
            w.writerow([k.lower(), v])
        w.writerow(["blue_fired", bf])
        w.writerow(["red_sam_fired", rf])
        w.writerow(["entity_destroyed", len(ents)])
        w.writerow(["entity_names", "|".join(ents)])
        w.writerow(["helo_broken", 1 if hb else 0])
        w.writerow(["hvt_marker_time", hvt_t or ""])
        w.writerow(["return_marker_time", ret_t or ""])
        w.writerow(["hvt_to_helo_down_gap_s", "" if gap is None else gap])
        w.writerow(["timing_fragile", fragile])
        w.writerow(["return_to_helo_down_gap_s", "" if rgap is None else rgap])
        w.writerow(["return_fragile", rfragile])
        w.writerow(["radar_kills", radar_kills])
        w.writerow(["site_kills", site_kills])
        w.writerow(["scored_items", "|".join(sorted(destroyed))])
        w.writerow(["TOTAL_dedup", total_dedup])
        w.writerow(["TOTAL", total])
    rows.append((case, bf, rf, counts["WEAPON_HIT"], len(ents), total))
    warn = ("  [TIMING-FRAGILE]" if fragile else "") + \
           ("  [RETURN-FRAGILE]" if rfragile else "")
    print(f"{case}: blue_fired={bf} red_fired={rf} hit={counts['WEAPON_HIT']} "
          f"entity_destroyed={len(ents)} radar_kills={radar_kills} site_kills={site_kills} "
          f"TOTAL={total} (dedup={total_dedup}) scored={'|'.join(sorted(destroyed))}{warn}")

print("\n2x2 策略净贡献（基于 TOTAL）：")
vals = {r[0]: r[5] for r in rows}
if all(k in vals for k in ("case_AA", "case_AB", "case_BA", "case_BB")):
    a, b, c, d = vals["case_AA"], vals["case_AB"], vals["case_BA"], vals["case_BB"]
    print(f"  蓝方净贡献 (AB-AA) = {b-a}")
    print(f"  红方净贡献 (BA-AA) = {c-a}")
    print(f"  交互项 (BB-AB-BA+AA) = {d-b-c+a}")
