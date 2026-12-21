# -*- coding: utf-8 -*-
"""
绝对决心最小原型：离线计分后处理。

仿真进程内不做任何写盘、不插入任何事件。mission.exe 只按 ar_min.txt 里的
event_output 产出 ar_min.evt；本脚本在仿真结束后从事件日志还原 CMO 七项任务分，
写出 output/ar_min_score.csv。

用法：
    python post_score.py [evt_path] [csv_path]
默认：
    python post_score.py output/ar_min.evt output/ar_min_score.csv
"""

import re
import sys
from pathlib import Path

BROKEN_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s+PLATFORM_BROKEN\s+(\S+)\s+Type:\s*(\S+)\s+Side:\s*(\S+)"
)

# 发射后的弹是独立平台，不能当成角色重复计分。
# EVT 里有 Type 可用，同时保留名字后缀兜底（短程弹 Type 未必带 MISSILE）。
WEAPON_NAME_MARKERS = ("_mrm_", "_srm_", "_gun_")


def is_weapon(name: str, ptype: str) -> bool:
    return "MISSILE" in ptype.upper() or any(m in name for m in WEAPON_NAME_MARKERS)


def role_of(name: str, side: str) -> str:
    if "SAM_S300VM" in name:
        return "S300_75"
    if "RADAR_GENERIC" in name:
        return "RADAR_50"
    if "HVT_KINGMAKER" in name:
        return "HVT_250"
    if "CIVILIAN" in name:
        return "CIVILIAN_-50"
    if "MH47G" in name:
        return "HELO_DOWN_-75"
    if side == "blue":
        return "BLUE_LOSS"
    if side == "red":
        return "RED_LOSS"
    return "OTHER"


def parse_broken(evt_path: Path):
    records = []
    with evt_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = BROKEN_RE.match(line)
            if not m:
                continue
            t, name, ptype, side = m.groups()
            if is_weapon(name, ptype):
                continue
            records.append((float(t), name, side, role_of(name, side)))
    return records


def score(records):
    points = {
        "radar_neutralized": 0,
        "s300_destroyed": 0,
        "hvt_secured": 0,
        "helo_down": 0,
        "safe_return": 0,
        "civilian_killed": 0,
        "defeat": 0,
    }
    counts = {k: 0 for k in points}
    blue_losses = 0

    for _t, _name, side, rule in records:
        if rule == "RADAR_50":
            points["radar_neutralized"] += 50
            counts["radar_neutralized"] += 1
        elif rule == "S300_75":
            points["s300_destroyed"] += 75
            counts["s300_destroyed"] += 1
        elif rule == "HVT_250":
            points["hvt_secured"] += 250
            counts["hvt_secured"] += 1
        elif rule == "HELO_DOWN_-75":
            points["helo_down"] -= 75
            counts["helo_down"] += 1
        elif rule == "CIVILIAN_-50":
            points["civilian_killed"] -= 50
            counts["civilian_killed"] += 1
        if side == "blue" and rule != "OTHER":
            blue_losses += 1

    # 原型简化规则：蓝方本体损失 <=3 视为安全返航，>3 视为任务失败。
    # 下一阶段要换成真实 MH47G 落地事件与 CMO 的 Defeat 事件。
    if blue_losses <= 3:
        points["safe_return"] = 65
        counts["safe_return"] = 1
    else:
        points["defeat"] = -5000
        counts["defeat"] = 1

    return points, counts, blue_losses


def write_csv(csv_path: Path, records, points, counts):
    order = [
        "radar_neutralized",
        "s300_destroyed",
        "hvt_secured",
        "helo_down",
        "safe_return",
        "civilian_killed",
        "defeat",
    ]
    total = sum(points.values())
    lines = ["item,points,count"]
    for key in order:
        lines.append("{0},{1},{2}".format(key, points[key], counts[key]))
    lines.append("TOTAL,{0},0".format(total))
    lines.append("time,event,platform,side,rule")
    for t, name, side, rule in records:
        lines.append("{0:.1f},BROKEN,{1},{2},{3}".format(t, name, side, rule))
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return total


def main():
    evt = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/ar_min.evt")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output/ar_min_score.csv")
    records = parse_broken(evt)
    points, counts, blue_losses = score(records)
    total = write_csv(out, records, points, counts)
    print("evt={0} records={1} blue_losses={2} total={3} csv={4}".format(
        evt, len(records), blue_losses, total, out
    ))


if __name__ == "__main__":
    main()
