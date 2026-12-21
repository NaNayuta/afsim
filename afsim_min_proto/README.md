# 绝对决心最小原型（afsim_min_proto）

**目标**：跑通 AFSIM 侧的 `探测 → 交战 → 毁伤 → 计分` 闭环，验证 CMO 七项任务分能被脚本观察者正确采集。

**状态**：✅ 已跑通（2026-12-14）；周期写盘技术债已还，计分改为仿真外离线生成。

## 怎么跑

```bash
cd E:/AFSIM/CMO_Operation_Absolute_Resolve/afsim_min_proto
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" ar_min.txt
python post_score.py
```

预期：`mission.exe` 退出码 139（已知退出段错误，非失败标志），但 `output/` 下三个文件完整生成：
- `ar_min.evt` — 事件流（WEAPON_FIRED / HIT / BROKEN 等）
- `ar_min.csv` — CSV 事件流
- `ar_min.aer` — 动画回放（可用 mystic.exe 打开）

第二条命令从 `ar_min.evt` 离线生成 `ar_min_score.csv`。仿真进程内不写分数文件、不插入任何事件。

## 为什么离线计分

原实现在 `observers/score_observer.txt` 里用 `execute at_interval_of 10 sec` 周期调用 `WriteScore()`。这个周期事件进入仿真事件队列，会改变随机数抽取顺序。实测证据：带周期事件时 `blue_6` 在 890.8 s 被击毁；去掉周期事件后同一 seed 下 `blue_6` 存活，蓝方本体损失由 4 变 3。对 2×2 对比实验来说，这是策略之外的噪声源。

本机 `mission.exe` 退出段错误又让 `SIMULATION_COMPLETE` 不稳定，不能在结束事件里兜底写盘。因此把写盘整个移出仿真：仿真只产出它本来就有的 `ar_min.evt`，计分是事件日志的确定性后处理。目录结构不变，只多了 `post_score.py`；工作流从“仿真内直接写分数”变成“仿真写事件日志 → 外部脚本算分”。

## 底座来源

交战链路来自 AFSIM 自带 `demos/brawler_exp_s1_demo_b_clue`，已在本机验证可产出 45 次发射 / 7 次命中。原型目录自包含，不引用安装目录外的文件。

## 计分规则（照抄 CMO 原想定）

七项全部记在美方 EEUU 名下：

| 项 | 分值 | CMO 原文 → 中文 |
|---|---|---|
| 敌方雷达被压制 | +50 | `Enemy radar neutralized.` |
| S-300VM 雷达被摧毁 | +75 | `S-300VM Radar Destroyed.` |
| Kingmaker 目标已控制 | +250 | `Objective Kingmaker Secured. Package ready for extraction.` |
| 运输直升机被击落 | −75 | `CRITICAL FAILURE: Transport Helo Down.` |
| 支奴干安全回收 | +65 | `Chinook recovered safely. Mission Success.` |
| 误杀平民 | −50 | `A_Penalty: Killing Civilians`（固定扣分，不按人数计） |
| 任务失败 | −5000 | `A_Defeat_Points`（等价失败标志） |

## 原型阶段的角色占位（重要）

用平台名前缀标记角色，物理平台仍是战斗机（占位的 `RED_COMBINED_PLATFORM` / `COMBINED_PLATFORM`），**不是真的雷达/HVT/平民**：

| 平台名前缀 | 映射角色 | 计分 |
|---|---|---|
| `RADAR_GENERIC_*` | 敌方雷达 | +50 |
| `SAM_S300VM_*` | S-300VM 雷达 | +75 |
| `HVT_KINGMAKER` | Kingmaker 高价值目标 | +250 |
| `CIVILIAN_*` | 平民 | −50 |
| `MH47G_*` | 运输直升机 | −75 |
| 蓝方损失 ≤3 | 安全返航（简化） | +65 |
| 蓝方损失 >3 | 任务失败（简化） | −5000 |

真正的一体化防空（IADS）平台、地面 HVT、低空突防链路在下一阶段引入。

## 最新一次运行结果（2026-12-14，seed 6453，无周期事件）

```
radar_neutralized,0,0
s300_destroyed,75,1
hvt_secured,250,1
helo_down,-75,1
safe_return,65,1
civilian_killed,-50,1
defeat,0,0
TOTAL,265,0
```

事件计数：45 次发射、7 次命中、7 条有效平台毁伤记录（52 条 `PLATFORM_BROKEN` 中其余是弹体）。返航/失败分现在由离线脚本按同一阈值结算，不再依赖未触发的 `SIMULATION_COMPLETE`。

## 已知技术债（后续必须处理）

1. ~~**周期写盘扰动随机数**~~ **已解决**：观察者已从场景 include 中移除，文件保留为退役说明。`post_score.py` 从事件日志离线计分，仿真内零新增事件、零文件 I/O。
2. **返航/失败分是近似**：原型用蓝方损失阈值代替 CMO 的"直升机安全落地"和"任务失败"事件，下一阶段要用真实平台事件触发。
3. **无地形**：`terrain` 为空（平坦地球），未建模雷达视距遮蔽与低空突防。报告里必须声明。
4. **角色是改名占位**：HVT/平民/雷达在物理上是战斗机，下一阶段替换为真实地面平台与空地武器链路。
5. **未接入策略文件**：本原型只有原生 brawler 策略，尚未做 `blue_naked` / `blue_cmo_seq` / `red_naked` / `red_cmo_iads` 四个独立策略件，也未跑 2×2。
