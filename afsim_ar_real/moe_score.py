#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双方对称 MOE（Measure of Effectiveness，效能度量）离线后处理。

口径声明
  - MOE 属于「实验扩展指标」，CMO 原剧本无此项；与 TOTAL（原剧本任务分，2026-12-28
    起平民误伤降级为诊断量、不扣分）、PQI（Process Quality Index，过程质量指标）
    分开列示，不得混入验收分。
  - 只读 EVT（Event stream file，事件流文件）与 stdout，不写任何仿真输入、
    不调用 mission.exe、不触碰 PRNG（伪随机数发生器）序列。
  - TOTAL_ref 列仅按 post_score.py 的累加口径从 EVT 复算作对照，不参与 MOE 计算。

用法
  python moe_score.py case_BB                         # 读 output/case_BB.evt
  python moe_score.py case_AA case_AB case_BA case_BB # 输出 output/moe_score.csv
  python moe_score.py --evt <path> --stdout <path> --label B65  # 读任意存档 EVT
"""
import argparse, csv, hashlib, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"

# 弹药/导弹类实体：PLATFORM_BROKEN 中这些是弹药耗尽或命中自毁，不是实体平台战损
AMMO_TYPES = {
    "MEDIUM_RANGE_RADAR_MISSILE", "BLUE_GLIDE_BOMB_1", "BLUE_GPS_BOMB_1",
    "BLUE_GPS_BOMB_2", "LARGE_SAM", "MEDIUM_SAM", "MANPADS_MISSILE",
}
# 红方防空营本体（laydown 初始 4 个）与雷达资产（4 ACQ + 4 TTR + 1 EW_RADAR = 9）
RED_SITE_NAMES = {"sam_bn_1", "sam_bn_2", "buk_bn_1", "buk_bn_2"}
RED_RADAR_TYPES = {"ACQ_RADAR", "LARGE_SAM_TTR"}
RED_EW_NAME = "red_ew_radar"
HELO = "mh47_extortion_1"
MANPADS_PHYSICAL_RANGE_M = 2778  # 540 kts * 10 s，MANPADS 物理射程

BLUE_SHOOTER = ("blue_", "f35c_", "f18f_", "mh47", "lucas_")
RED_SHOOTER = ("red_", "sam_bn", "buk_bn", "su30_")

HEAD_RE = re.compile(r"^(\d\d):(\d\d):(\d\d\.\d)\s+(\w+)\s+(.*)$")
BROKEN_RE = re.compile(r"^(\S+)\s+Type:\s+(\S+)\s+Side:\s+(\w+)")
FIRE_RE = re.compile(r"^(\S+)\s+(\S+)\s+(\S+)\s+Engagement:")
SENSOR_RE = re.compile(r"^(\S+)\s+Sensor:\s+(\S+)")


def t_sec(s):
    p = s.split(":")
    return int(p[0]) * 3600 + int(p[1]) * 60 + float(p[2])


def read_events(path):
    events = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = HEAD_RE.match(ln)
        if m:
            events.append((t_sec(f"{m.group(1)}:{m.group(2)}:{m.group(3)}"),
                           m.group(4), m.group(5)))
    return events


def analyze(evt_path, stdout_path=None, label=None):
    evt_path = Path(evt_path)
    data = evt_path.read_bytes()
    events = read_events(evt_path)
    out_txt = (Path(stdout_path).read_text(encoding="utf-8", errors="replace")
               if stdout_path and Path(stdout_path).exists() else "")

    broken = []          # (name, type, side)
    blue_fired = red_fired = 0
    blue_hits_on_red = red_hits = 0
    hvt_t = ret_t = helo_down_t = None

    for t, kind, body in events:
        if kind == "PLATFORM_BROKEN":
            m = BROKEN_RE.match(body)
            if m:
                broken.append((m.group(1), m.group(2), m.group(3)))
                if m.group(1) == HELO and helo_down_t is None:
                    helo_down_t = t
        elif kind == "WEAPON_FIRED":
            m = FIRE_RE.match(body)
            if m:
                shooter = m.group(1)
                if shooter.startswith(BLUE_SHOOTER): blue_fired += 1
                elif shooter.startswith(RED_SHOOTER): red_fired += 1
        elif kind == "WEAPON_HIT":
            m = FIRE_RE.match(body)
            if m:
                shooter, target = m.group(1), m.group(2)
                if shooter.startswith(BLUE_SHOOTER): blue_hits_on_red += 1
                elif shooter.startswith(RED_SHOOTER): red_hits += 1
        elif kind == "SENSOR_TURNED_ON":
            m = SENSOR_RE.match(body)
            if m and m.group(1) == HELO:
                if m.group(2) == "hvt_marker" and hvt_t is None: hvt_t = t
                elif m.group(2) == "return_marker" and ret_t is None: ret_t = t

    # 实体平台 vs 弹药严格分离（修正旧 blue_broken 混入弹药的口径）
    blue_ent, blue_ammo, red_ent, lucas_broken = [], [], [], []
    for name, typ, side in broken:
        is_ammo = typ in AMMO_TYPES
        if name.startswith("lucas_"):
            lucas_broken.append(name)
        elif side == "blue":
            (blue_ammo if is_ammo else blue_ent).append((name, typ))
        elif side == "red" and not is_ammo:
            red_ent.append((name, typ))

    red_ent_names = {n for n, _ in red_ent}
    red_sites_destroyed = len(RED_SITE_NAMES & red_ent_names)
    red_sites_survived = 4 - red_sites_destroyed
    red_radar_destroyed = sum(1 for n, typ, _ in broken if typ in RED_RADAR_TYPES or n == RED_EW_NAME)
    red_radar_survived = 9 - red_radar_destroyed

    helo_down = helo_down_t is not None
    hvt_secured = (hvt_t is not None) and (not helo_down or hvt_t < helo_down_t)
    safe_return = (ret_t is not None) and (not helo_down or ret_t < helo_down_t)

    # 史实结局锚点：TOTAL_ref 复刻 post_score.py 累加口径（只读）
    # 与 post_score.py 严格同口径：只计名称含 acq/radar 的实体，不含 TTR
    radar_kills = sum(1 for n, typ, _ in broken if ("acq" in n or "radar" in n))
    site_kills = sum(1 for n, typ, _ in broken
                     if (n in RED_SITE_NAMES) and not any(x in n for x in ("_acq", "_lnch", "_ttr")))
    # 平民误伤数：仅作 MOE 诊断列，不扣分、不参与权重与排名（2026-12-28 拍板，方案 A）
    civilian_killed = sum(1 for n, typ, _ in broken if ("civilian" in n or n.startswith("civil_")))
    total_ref = (250 if hvt_secured else 0) + (65 if safe_return else 0) \
                + 50 * radar_kills + 75 * site_kills \
                + (-75 if helo_down else 0) \
                + (-5000 if (helo_down and not hvt_secured) else 0)

    # MANPADS 近距迫近（从 stdout 的 GROUND_SKIRMISH 行读取，射程 <= 2778 m 为有效迫近）
    gnd = [(int(m.group(1)), int(m.group(2))) for m in
           (re.search(r"GROUND_SKIRMISH fired at mh47_extortion_1 range=(\d+) t=(\d+)", ln)
            for ln in out_txt.splitlines()) if m]
    close_shots = [r for r, _ in gnd if r <= MANPADS_PHYSICAL_RANGE_M]
    min_range = min(close_shots, default=-1)
    close_first_t = min((t for r, t in gnd if r <= MANPADS_PHYSICAL_RANGE_M), default=-1)
    close_last_t = max((t for r, t in gnd if r <= MANPADS_PHYSICAL_RANGE_M), default=-1)

    m_lz = re.search(r"mh47_extortion_1 MILESTONE arrived LZ t=(\d+)", out_txt)
    arrived_lz_t = int(m_lz.group(1)) if m_lz else -1
    hvt_window_excess = (int(hvt_t - arrived_lz_t - 900)
                        if (hvt_secured and arrived_lz_t >= 0) else -1)
    lz_denial_s = (2700 - arrived_lz_t) if (not hvt_secured and arrived_lz_t >= 0) else 0

    blue_nonhelo_kills = sum(1 for n, _ in blue_ent if n != HELO)
    # 实验代理标量：等权、按当前基线量级归一化，权重未标定，仅作排序参考，不得当验收分
    red_proxy = round(100.0 * (
        min(blue_nonhelo_kills / 2.0, 1.0)
        + min(len(blue_ammo) / 39.0, 1.0)
        + red_sites_survived / 4.0
        + min(len(close_shots) / 11.0, 1.0)
        + ((1.0 - min_range / 3000.0) if min_range >= 0 else 1.0)
    ) / 5.0, 2)
    blue_proxy = round(100.0 * (
        (1.0 if hvt_secured else 0.0)
        + (1.0 if safe_return else 0.0)
        + red_sites_destroyed / 4.0
        + max(0.0, 1.0 - len(blue_ent) / 3.0)
        + (1.0 - arrived_lz_t / 2700.0 if arrived_lz_t >= 0 else 0.0)
    ) / 5.0, 2)

    return dict(
        case=label or evt_path.stem.replace(".evt", ""),
        evt_md5=hashlib.md5(data).hexdigest(),
        TOTAL_ref=total_ref, hvt_secured=hvt_secured, safe_return=safe_return,
        helo_down=helo_down, civilian_killed=civilian_killed,
        history_guard=(hvt_secured and safe_return),
        # 红方 MOE（实验扩展量，CMO 原剧本无）
        red_blue_entity_kills=len(blue_ent), red_blue_nonhelo_kills=blue_nonhelo_kills,
        blue_ammo_lost=len(blue_ammo), red_ammo_fired=red_fired, red_hits=red_hits,
        red_sites_survived=red_sites_survived, red_radar_assets_survived=red_radar_survived,
        manpads_close_shots=len(close_shots), manpads_min_range_m=min_range,
        manpads_first_t=close_first_t, manpads_last_t=close_last_t,
        lz_denial_s=lz_denial_s, red_pressure_proxy=red_proxy,
        # 蓝方 MOE（实验扩展量，CMO 原剧本无）
        blue_entity_kills=len(red_ent), blue_ammo_fired=blue_fired,
        blue_hits_on_red=blue_hits_on_red, blue_red_sites_destroyed=red_sites_destroyed,
        blue_time_to_lz_s=arrived_lz_t, blue_hvt_window_excess_s=hvt_window_excess,
        lucas_broken=len(lucas_broken), blue_efficiency_proxy=blue_proxy,
    )


def main():
    ap = argparse.ArgumentParser(description="双方对称 MOE 离线后处理（只读 EVT/stdout）")
    ap.add_argument("cases", nargs="*", default=["case_BB"])
    ap.add_argument("--evt", help="单个 EVT 路径（用于读存档）")
    ap.add_argument("--stdout", help="配套 stdout 路径")
    ap.add_argument("--label", help="单个存档的标签名")
    ap.add_argument("--batch-dir", help="批量扫描目录：其下每个子目录含 case_BB.evt 与 case_BB_stdout.txt")
    ap.add_argument("--out", default=str(OUT / "moe_score.csv"), help="输出 CSV 路径")
    a = ap.parse_args()

    rows = []
    if a.evt:
        rows.append(analyze(a.evt, a.stdout, a.label))
    elif a.batch_dir:
        bd = Path(a.batch_dir)
        for d in sorted(p for p in bd.iterdir() if p.is_dir() and (p / "case_BB.evt").exists()):
            rows.append(analyze(d / "case_BB.evt", d / "case_BB_stdout.txt", d.name))
    else:
        for c in a.cases:
            rows.append(analyze(OUT / f"{c}.evt", OUT / f"{c}_stdout.txt", c))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    for r in rows:
        print(f"{r['case']:6s} TOTAL_ref={r['TOTAL_ref']:6} guard={str(r['history_guard']):5s} | "
              f"RED: ent_kill={r['red_blue_entity_kills']} nonhelo={r['red_blue_nonhelo_kills']} "
              f"ammo_lost={r['blue_ammo_lost']} sites_surv={r['red_sites_survived']} "
              f"hits={r['red_hits']} close={r['manpads_close_shots']} "
              f"minR={r['manpads_min_range_m']:4d} proxy={r['red_pressure_proxy']:5.1f} | "
              f"BLUE: ent_kill={r['blue_entity_kills']} sites_kill={r['blue_red_sites_destroyed']} "
              f"to_LZ={r['blue_time_to_lz_s']:4d} proxy={r['blue_efficiency_proxy']:5.1f}")
    print(f"SAVED {out}（MOE 为实验扩展指标，与 TOTAL/PQI 分开列示）")


if __name__ == "__main__":
    main()
