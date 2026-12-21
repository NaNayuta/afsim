#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
战损比统计脚本 —— 读取 AFSIM csv_event_output 生成的 CSV，量化战损比与武器效果。

用法：
    python stat_loss.py [csv文件路径]

    - 不带参数：默认读当前目录下最新的 *.csv
    - 带参数：读指定 CSV 文件

输出：
    1. 事件总量统计
    2. 飞机战损（过滤掉导弹/子弹自毁），按阵营汇总 + 每架损毁时间线
    3. 武器效果（发射/命中/脱靶/命中率）
    4. 战损比结论

判断飞机战损的规则：
    PLATFORM_BROKEN 事件的 type 字段含 "PLATFORM" 且不含 "MISSILE"/"BULLET" 才算真飞机战损；
    否则是弹药耗尽/自毁，不计入战损。
"""
import csv
import sys
import glob
import os
import collections

# 导弹/子弹等非飞机平台的关键字，命中即判为弹药而非飞机
AMMO_KEYWORDS = ("MISSILE", "BULLET", "BOMB", "ROCKET")


def is_aircraft(broken_type: str) -> bool:
    """type 含 PLATFORM 且不含弹药关键字 → 判定为飞机战损。"""
    t = broken_type.upper()
    if "PLATFORM" not in t:
        return False
    if any(k in t for k in AMMO_KEYWORDS):
        return False
    return True


def load_rows(path: str):
    """读取 CSV，跳过表头行（以 ! 开头），返回事件行列表。"""
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("!"):
                continue
            rows.append(line.split(","))
    return rows


def main():
    # 1. 定位 CSV
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        candidates = sorted(glob.glob("*.csv"), key=os.path.getmtime, reverse=True)
        if not candidates:
            print("当前目录没有 .csv 文件，请用参数指定路径。")
            return
        path = candidates[0]

    if not os.path.exists(path):
        print(f"文件不存在: {path}")
        return

    rows = load_rows(path)
    print(f"==== 战损统计 ====")
    print(f"文件: {os.path.basename(path)}")
    print(f"事件总行数: {len(rows)}")
    print()

    # 2. 事件类型总量
    evc = collections.Counter(r[1] for r in rows)
    print("---- 事件类型总量 ----")
    for k, v in evc.items():
        print(f"  {k:<18} {v}")
    print()

    # 3. 飞机战损
    broken = [r for r in rows if r[1] == "PLATFORM_BROKEN"]
    aircraft = [r for r in broken if is_aircraft(r[4])]
    ammo = [r for r in broken if not is_aircraft(r[4])]

    print("---- 平台损毁（PLATFORM_BROKEN）拆分 ----")
    print(f"  总计 {len(broken)} 条")
    print(f"    真飞机战损: {len(aircraft)} 条")
    print(f"    弹药自毁/耗尽: {len(ammo)} 条（不计入战损）")
    print()

    print("---- 飞机战损明细 ----")
    by_side = collections.Counter(r[3] for r in aircraft)
    print(f"  按阵营: {dict(by_side)}")
    for r in aircraft:
        t = float(r[0])
        print(f"    t={t:>8.1f}s  side={r[3]:<5} platform={r[2]:<12} type={r[4]}")
    print()

    # 4. 武器效果
    fired = [r for r in rows if r[1] == "WEAPON_FIRED"]
    hit = [r for r in rows if r[1] == "WEAPON_HIT"]
    miss = [r for r in rows if r[1] == "WEAPON_MISSED"]
    n_fired, n_hit, n_miss = len(fired), len(hit), len(miss)
    hit_rate = n_hit / n_fired * 100 if n_fired else 0.0

    print("---- 武器效果 ----")
    print(f"  发射: {n_fired}")
    print(f"  命中: {n_hit}")
    print(f"  脱靶: {n_miss}")
    print(f"  命中率: {hit_rate:.1f}%  ({n_hit}/{n_fired})")
    print()

    # 5. 战损比结论
    blue = by_side.get("blue", 0)
    red = by_side.get("red", 0)
    print("==== 结论 ====")
    print(f"  蓝方损毁: {blue} 架")
    print(f"  红方损毁: {red} 架")
    print(f"  战损比:   蓝:红 = {blue}:{red}")
    if blue == red:
        verdict = "持平"
    elif blue < red:
        verdict = "蓝方占优（损失更少）"
    else:
        verdict = "红方占优（损失更少）"
    print(f"  判定:     {verdict}")


if __name__ == "__main__":
    main()
