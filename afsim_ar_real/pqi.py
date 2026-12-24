#!/usr/bin/env python3
"""过程质量指标（PQI）计算器 —— 「可观赏性」量化 + 贡献归因。

对应规划文档：
  - §7.3 前置③：把"可观赏性"量化（代理指标集）—— D2 已确认
  - §七·八 方案 B：共享过程指标 + 贡献归因分解 —— D1 已确认

本脚本是**离线后处理**，只读 EVT，不写仿真输入、不影响随机数抽取
（与 post_score.py 同口径；EVT 由 event_output 产生，本身不改 RNG 消耗）。

用法：
    python pqi.py                        # 默认四格
    python pqi.py case_BB                # 单案
    python pqi.py case_BB --end-time 1800

输出：
    output/<case>_pqi.csv    逐项指标（metric,value）
    stdout                   汇总 + 多案对比表
"""
import re
import sys
import csv
from pathlib import Path

try:                                    # Windows 控制台按 UTF-8 输出，避免中文乱码
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

OUT = Path("output")

# ---------------------------------------------------------------- 时间解析
TS_RE = re.compile(r"^(\d\d):(\d\d):(\d\d(?:\.\d+)?)\s")

# 未命中（无 HIT/MISSED 记录）的交战，按此窗口计入交战时长
UNRESOLVED_WINDOW_S = 30.0

# 阵营归属（与 post_score.py 同口径）
BLUE_PREFIX = ("blue_strike", "f35c", "f18f", "mh47")
RED_PREFIX = ("sam_bn", "buk_bn", "su30", "red_ground_")

# 关键任务平台：用于"无结局"硬伤检测
CRITICAL_PLATFORMS = ("mh47_extortion_1",)

# PQI 总分权重（D3 待拍板；此处给一版可改的默认值，等权起步）
WEIGHTS = {
    "coverage_ratio": 1.0,        # 交战时长占比
    "active_min_ratio": 1.5,      # 有交战的分钟占比（别全挤在几分钟）
    "alternation_rate": 1.5,      # 攻防来回率（不是单边压制）
    "hit_rate": 0.3,              # 命中率（低权重：天然偏向单边压制，仅作"打得实"的弱信号）
    "spread_score": 1.0,          # 事件分散度（1 - 集中度）
    "idle_score": 1.0,            # 空窗惩罚（1 - 最长空窗占比）
    "clean_score": 1.0,           # 无硬伤
}


def parse_ts(token):
    h, m, s = token.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def read_end_time(case):
    """从 case_<case>.txt 读 end_time，失败则返回 None。"""
    for name in (f"case_{case}.txt", f"{case}.txt"):
        p = Path(name)
        if p.exists():
            m = re.search(r"end_time\s+(\d+(?:\.\d+)?)\s*(\w+)", p.read_text(encoding="utf8", errors="replace"))
            if m:
                val = float(m.group(1))
                unit = m.group(2).lower()
                mult = {"sec": 1, "s": 1, "min": 60, "m": 60, "hr": 3600, "h": 3600}.get(unit, 1)
                return val * mult
    return None


def side_of(name, learned):
    """由平台名或 PLATFORM_BROKEN 的 Side 字段判定阵营。"""
    if name in learned:
        return learned[name]
    if name.startswith(BLUE_PREFIX):
        return "blue"
    if name.startswith(RED_PREFIX):
        return "red"
    return None


def merge_intervals(intervals):
    """合并重叠区间，返回 [(start, end), ...]。"""
    if not intervals:
        return []
    s = sorted(intervals)
    merged = [list(s[0])]
    for a, b in s[1:]:
        if a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


def analyze(case, sim_end_override=None):
    evt = OUT / f"{case}.evt"
    if not evt.exists():
        raise SystemExit(f"找不到 {evt}")

    fires = {}        # engagement_id -> dict
    resolutions = {}  # engagement_id -> (ts, 'HIT'|'MISSED')
    broken = []       # (ts, name, type, side)
    task_assigned = []
    task_canceled = []
    task_completed = []
    markers = {}      # platform -> set(marker names)
    op_level_changes = 0
    sensor_on = 0
    sensor_off = 0
    last_ts = 0.0

    lines = evt.read_text(encoding="utf8", errors="replace").splitlines()
    for ln in lines:
        m = TS_RE.match(ln)
        if not m:
            continue                      # 续行，跳过
        ts = parse_ts(m.group(0).strip())
        last_ts = max(last_ts, ts)
        parts = ln.split()
        etype = parts[1] if len(parts) > 1 else ""

        if etype == "WEAPON_FIRED":
            # ts WEAPON_FIRED <shooter> <target> <weapon> Engagement: <id> Start_Time: <t>
            shooter = parts[2] if len(parts) > 2 else ""
            target = parts[3] if len(parts) > 3 else ""
            weapon = parts[4] if len(parts) > 4 else ""
            wid = None
            for i, p in enumerate(parts):
                if p == "Engagement:" and i + 1 < len(parts):
                    wid = parts[i + 1]
                    break
            start = ts
            for i, p in enumerate(parts):
                if p == "Start_Time:" and i + 1 < len(parts):
                    try:
                        start = parse_ts(parts[i + 1])
                    except Exception:
                        start = ts
                    break
            if wid is not None:
                fires[wid] = {"start": start, "shooter": shooter, "target": target,
                              "weapon": weapon}
        elif etype in ("WEAPON_HIT", "WEAPON_MISSED"):
            wid = None
            for i, p in enumerate(parts):
                if p == "Engagement:" and i + 1 < len(parts):
                    wid = parts[i + 1]
                    break
            if wid is not None and wid not in resolutions:
                resolutions[wid] = (ts, "HIT" if etype == "WEAPON_HIT" else "MISSED")
        elif etype == "PLATFORM_BROKEN":
            name = parts[2] if len(parts) > 2 else ""
            ptype = ""
            pside = None
            for i, p in enumerate(parts):
                if p == "Type:" and i + 1 < len(parts):
                    ptype = parts[i + 1]
                if p == "Side:" and i + 1 < len(parts):
                    pside = parts[i + 1]
            broken.append((ts, name, ptype, pside))
        elif etype == "TASK_ASSIGNED":
            task_assigned.append((ts, parts[2] if len(parts) > 2 else "",
                                  parts[3] if len(parts) > 3 else ""))
        elif etype == "TASK_CANCELED":
            task_canceled.append((ts, parts[2] if len(parts) > 2 else "",
                                  parts[3] if len(parts) > 3 else ""))
        elif etype == "TASK_COMPLETED":
            task_completed.append((ts, parts[2] if len(parts) > 2 else "",
                                   parts[3] if len(parts) > 3 else ""))
        elif etype == "OPERATING_LEVEL_CHANGED":
            op_level_changes += 1
        elif etype == "SENSOR_TURNED_ON":
            sensor_on += 1
            plat = parts[2] if len(parts) > 2 else ""
            for i, p in enumerate(parts):
                if p == "Sensor:" and i + 1 < len(parts):
                    markers.setdefault(plat, set()).add(parts[i + 1])
        elif etype == "SENSOR_TURNED_OFF":
            sensor_off += 1

    # 武器名集合（由 WEAPON_FIRED 数据驱动，不靠类型名猜测）
    weapon_names = {f["weapon"] for f in fires.values() if f["weapon"]}
    # 曾被武器瞄准的目标（用于"关键平台无结局"判定）
    engaged_targets = {f["target"] for f in fires.values() if f["target"]}
    # 脚本级里程碑（脚本处理器 writeln 的 MILESTONE 行，SENSOR 口径可能漏）
    script_milestone = set()
    for ln in lines:
        if "MILESTONE" in ln:
            for p in ln.split():
                if p in CRITICAL_PLATFORMS:
                    script_milestone.add(p)

    # 从 PLATFORM_BROKEN 学到阵营（权威），供 shooter 判定
    learned = {name: side for _, name, _, side in broken if side}

    sim_end = sim_end_override or read_end_time(case) or max(last_ts, 1800.0)
    sim_end = float(sim_end)

    # ---------------------------------------------------------- 交战回合
    episodes = []
    for wid, f in fires.items():
        shooter = f["shooter"]
        side = side_of(shooter, learned)
        if wid in resolutions:
            end = resolutions[wid][0]
            outcome = resolutions[wid][1]
        else:
            end = f["start"] + UNRESOLVED_WINDOW_S
            outcome = "UNRESOLVED"
        episodes.append({
            "id": wid, "start": f["start"], "end": max(end, f["start"]),
            "shooter": shooter, "side": side, "outcome": outcome,
        })
    episodes.sort(key=lambda e: e["start"])

    merged = merge_intervals([(e["start"], e["end"]) for e in episodes])
    engagement_time = sum(b - a for a, b in merged)
    coverage_ratio = engagement_time / sim_end if sim_end else 0.0

    # 最长空窗（含首尾）
    gaps = []
    cursor = 0.0
    for a, b in merged:
        if a - cursor > 0:
            gaps.append((cursor, a))
        cursor = max(cursor, b)
    if sim_end - cursor > 0:
        gaps.append((cursor, sim_end))
    longest_gap = max((b - a for a, b in gaps), default=0.0)
    idle_time = sum(b - a for a, b in gaps)

    # 有交战的分钟
    minute_bins = set()
    for e in episodes:
        minute_bins.add(int(e["start"] // 60))
        minute_bins.add(int(e["end"] // 60))
    total_minutes = max(1, int(sim_end // 60))
    active_min_ratio = len(minute_bins) / total_minutes

    # 事件集中度：最忙的 20% 分钟占了多少比例的交战事件
    per_minute_events = {}
    for e in episodes:
        m = int(e["start"] // 60)
        per_minute_events[m] = per_minute_events.get(m, 0) + 1
    if per_minute_events:
        top_n = max(1, int(round(len(per_minute_events) * 0.2)))
        top_share = sum(sorted(per_minute_events.values(), reverse=True)[:top_n]) / len(episodes)
    else:
        top_share = 0.0
    spread_score = 1.0 - top_share

    # 攻防来回：按"发起方连续段(control block)"计，比按回合总数归一更贴近"来回"本意
    alternations = 0
    last_side = None
    blocks = 0
    side_seq = []
    for e in episodes:
        if e["side"] is None:
            continue
        if not side_seq or side_seq[-1] != e["side"]:
            blocks += 1
            side_seq.append(e["side"])
        if last_side is not None and e["side"] != last_side:
            alternations += 1
        last_side = e["side"]
    # 以"控制权段"为分母：R,R,R,B,B,B,R → 3 段 2 次切换 = 0.667；
    # 按回合总数归一只得 2/7=0.286，严重低估"来回"
    alternation_rate = alternations / (blocks - 1) if blocks > 1 else 0.0
    alternation_rate_raw = alternations / (len(episodes) - 1) if len(episodes) > 1 else 0.0

    # 命中率
    hits = sum(1 for v in resolutions.values() if v[1] == "HIT")
    misses = sum(1 for v in resolutions.values() if v[1] == "MISSED")
    unresolved = sum(1 for e in episodes if e["outcome"] == "UNRESOLVED")
    hit_rate = hits / (hits + misses) if (hits + misses) else 0.0

    # 硬伤检测
    hard_errors = []
    broken_names = {name for _, name, _, _ in broken}
    milestone_reached = {}
    for cp in CRITICAL_PLATFORMS:
        mk = markers.get(cp, set())
        reached = bool(mk) or cp in script_milestone
        milestone_reached[cp] = reached
        # 只有"投入了交战却没打出结果"才算硬伤；根本没被打到的（如裸态占位）不算
        if cp in engaged_targets and not reached and cp not in broken_names:
            hard_errors.append(f"H1 关键平台投入交战但无结局(未完成里程碑、未被击落): {cp}")
    hard_errors.append(f"H2 任务取消(TASK_CANCELED): {len(task_canceled)}")

    # 非战斗性消失：被毁但没有任何命中记录指向它（武器名集合由 WEAPON_FIRED 数据驱动）
    hit_targets = set()
    for ln in lines:
        if "WEAPON_HIT" in ln and TS_RE.match(ln):
            p = ln.split()
            if len(p) > 3:
                hit_targets.add(p[3])
    vanished = [name for _, name, _, _ in broken
                if name not in weapon_names and name not in hit_targets]
    if vanished:
        hard_errors.append(f"H3 无命中记录的被毁平台 x{len(vanished)}: {','.join(sorted(set(vanished))[:6])}")

    # 贡献归因（D1 方案 B）
    # 注意语义：PLATFORM_BROKEN 的 Side 字段 = **该平台属于哪一方**，
    # 故 Side==red 计的是"红方资产的损失"，不是"红方的战果"（勿反向解读）。
    attrib = {}
    for side in ("blue", "red"):
        other = "red" if side == "blue" else "blue"
        eps = [e for e in episodes if e["side"] == side]
        attrib[f"{side}_engagements"] = len(eps)
        attrib[f"{side}_eng_time_s"] = round(sum(e["end"] - e["start"] for e in eps), 1)
        attrib[f"{side}_losses"] = sum(1 for _, _, _, s in broken if s == side)
        attrib[f"{side}_losses_assets"] = sum(1 for _, name, _, s in broken
                                              if s == side and name not in weapon_names)
        attrib[f"{side}_kills_total"] = sum(1 for _, _, _, s in broken if s == other)
        attrib[f"{side}_kills_assets"] = sum(1 for _, name, _, s in broken
                                              if s == other and name not in weapon_names)
        attrib[f"{side}_tasks_assigned"] = sum(1 for _, a, _ in task_assigned
                                               if side_of(a, learned) == side)
        attrib[f"{side}_tasks_canceled"] = sum(1 for _, a, _ in task_canceled
                                                if side_of(a, learned) == side)
    total_eps = max(1, attrib["blue_engagements"] + attrib["red_engagements"])
    attrib["red_engagement_share"] = round(attrib["red_engagements"] / total_eps, 3)
    attrib["blue_engagement_share"] = round(attrib["blue_engagements"] / total_eps, 3)

    # ---------------------------------------------------------- 指标汇总
    m = {
        "sim_end_s": round(sim_end, 1),
        "engagement_episodes": len(episodes),
        "weapon_fired": len(fires),
        "weapon_hit": hits,
        "weapon_missed": misses,
        "weapon_unresolved": unresolved,
        "hit_rate": round(hit_rate, 3),
        # 诊断项（不进 PQI_score）：有效交战完成率 = (命中+未命中) / 发射数
        # 说明：方向与"精彩"相反（单边压制格反而高），且 unresolved 在空战中
        # 多为"目标被击落导致导弹失去判定"——那是成功拦截的副产品。故仅作对照。
        "resolved_ratio": round((hits + misses) / len(fires), 3) if fires else 0.0,
        "engagement_time_s": round(engagement_time, 1),
        "coverage_ratio": round(coverage_ratio, 3),
        "idle_time_s": round(idle_time, 1),
        "idle_ratio": round(idle_time / sim_end if sim_end else 0.0, 3),
        "longest_gap_s": round(longest_gap, 1),
        "longest_gap_ratio": round(longest_gap / sim_end if sim_end else 0.0, 3),
        "active_minutes": len(minute_bins),
        "total_minutes": total_minutes,
        "active_min_ratio": round(active_min_ratio, 3),
        "concentration_top20_share": round(top_share, 3),
        "spread_score": round(spread_score, 3),
        "alternations": alternations,
        "control_blocks": blocks,
        "alternation_rate": round(alternation_rate, 3),
        "alternation_rate_raw": round(alternation_rate_raw, 3),
        "platforms_broken": len(broken),
        "tasks_assigned": len(task_assigned),
        "tasks_canceled": len(task_canceled),
        "tasks_completed": len(task_completed),
        "operating_level_changes": op_level_changes,
        "sensor_turned_on": sensor_on,
        "sensor_turned_off": sensor_off,
        "milestone_hvt_reached": int(milestone_reached.get("mh47_extortion_1", False)),
        "hard_error_count": len(hard_errors),
    }
    m.update(attrib)

    # PQI 总分（权重见 WEIGHTS，D3 待拍板）
    idle_score = 1.0 - min(1.0, m["longest_gap_ratio"])
    clean_score = 1.0 if m["hard_error_count"] == 0 else max(0.0, 1.0 - 0.25 * m["hard_error_count"])
    comps = {
        "coverage_ratio": m["coverage_ratio"],
        "active_min_ratio": m["active_min_ratio"],
        "alternation_rate": m["alternation_rate"],
        "hit_rate": m["hit_rate"],
        "spread_score": m["spread_score"],
        "idle_score": idle_score,
        "clean_score": clean_score,
    }
    total_w = sum(WEIGHTS.values())
    m["PQI_score"] = round(100.0 * sum(WEIGHTS[k] * comps[k] for k in WEIGHTS) / total_w, 2)

    return m, hard_errors, episodes


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    end_override = None
    for i, a in enumerate(sys.argv):
        if a == "--end-time" and i + 1 < len(sys.argv):
            end_override = float(sys.argv[i + 1])
    cases = args or ["case_AA", "case_AB", "case_BA", "case_BB"]

    results = []
    for case in cases:
        m, errs, eps = analyze(case, end_override)
        results.append((case, m, errs, eps))
        with (OUT / f"{case}_pqi.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["metric", "value"])
            for k, v in m.items():
                w.writerow([k, v])
        print(f"=== {case} ===")
        for k in ("PQI_score", "coverage_ratio", "active_min_ratio", "alternation_rate",
                  "hit_rate", "longest_gap_s", "concentration_top20_share",
                  "hard_error_count", "milestone_hvt_reached",
                  "red_engagement_share", "red_engagements", "blue_engagements",
                  "red_kills_assets", "blue_kills_assets",
                  "red_losses_assets", "blue_losses_assets"):
            print(f"  {k:32s} {m[k]}")
        if errs:
            print("  硬伤:")
            for e in errs:
                print(f"    - {e}")

    if len(results) > 1:
        print("\n=== 对比表 ===")
        keys = ["PQI_score", "coverage_ratio", "active_min_ratio", "alternation_rate",
                "hit_rate", "longest_gap_s", "hard_error_count", "milestone_hvt_reached",
                "red_engagement_share", "red_kills_assets", "blue_kills_assets",
                "red_losses_assets", "blue_losses_assets"]
        header = f"{'metric':32s}" + "".join(f"{c:>12s}" for c, _, _, _ in results)
        print(header)
        for k in keys:
            row = f"{k:32s}"
            for _, m, _, _ in results:
                row += f"{str(m.get(k, '')):>12s}"
            print(row)


if __name__ == "__main__":
    main()
