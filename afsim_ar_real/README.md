# 绝对决心真实场景 + 策略解耦底座（afsim_ar_real）

**目标**：在 AFSIM 里搭一个"看得出是委内瑞拉、看得见地面防空阵地和低空突入"的真实场景，
并把双方策略解耦成可单独替换的文件，支撑 2×2 控制变量实验。

**与 `afsim_min_proto` 的关系**：
- `afsim_min_proto`：占位原型，验证计分管线（平台是战斗机改名），保留用于随机数稳定性验证，不动。
- `afsim_ar_real`（本目录）：真实场景，用 IADS 真实地面阵地 + CMO 真实经纬度 + 独立策略文件。
  这是"策略解耦 + 2×2"的主战场。

**状态**：✅ 四格全部跑通（2026-12-14），策略切换生效，计分闭环成立。
✅ 战区底图已合成并接入 Mystic（2026-12-16，纯视觉层，不改四格结果；详见 `basemap/` 与 `../底图合成/README_底图合成说明.md`）。
✅ 底图已叠加 CMO 原生高程晕渲（2026-12-16）：由 `w100n40.bgd`（int32 解码）导出的 z=2 晕渲按经纬度重采样后 Multiply 到地表色层；复跑四格 EVT 逐字节一致、分数不变。详见 `../调研/高程晕渲包v1_验收报告.md`。
✅ **地形物理层已接入（2026-12-17，阶段 0/1/2/3 完成）**：`setup.txt` 挂载 CMO 同源 30 弧秒 DEM（`terrain/theater_dem_s16.tif`），直升机高度按 DEM 显式 MSL 逐点定高（2026-12-24 修复旋翼机穿山，见台账 §13.7；此前 120 m AGL 方案因 AFSIM 只在 waypoint 换算 MSL 且 `WsfRotorcraftMover` 无地形下限钳位，导致进近/返航钻地最深 1151.6 m），SAM 发射解算改用目标真实 MSL。地形版四格两轮 EVT 逐字节一致（确定性成立）。**平坦版永久保留为对照分支 `afsim_ar_flat/`，本目录为地形版主分支。** 详见 `terrain/README_阶段1数据准备.md`、`terrain/README_阶段2实测结论.md` 与 `../调研/阶段4_地形版因果归因报告.md`。
✅ **火力扩编（2026-12-17，阶段 5，Q5 最小充分）**：红方加 Buk-M2E 中近程 SAM（长/中分层），蓝方打击改「目标区分语义」（先雷达后阵地、武器适配）。扩编后四格两轮 EVT 逐字节一致。详见 `../调研/阶段5_火力扩编归因报告.md`。
✅ **问题 1/2 修复（2026-12-17）**：蓝方航线对齐自身 track，`blue_strike_tasker` 加 `IsPredefined()` 过滤 ESM 动态航迹、杜绝跨机/重复打击（AB blue_fired 11→7 全干净，red_ew_radar/sam_bn_1 营/buk_bn_2 营等此前漏打目标全部被毁）。BB 因蓝方在对抗格也能摧毁 Buk 从 +240 升到 +365。详见 `../调研/阶段5_火力扩编归因报告.md` 第七节。
 ✅ **P0 时间轴对齐（2026-12-21）**：蓝打击机起点 13:28N→11:00N（`laydown.txt` 纯几何），投放窗口 ~03:57–06:40 与直升机窗口 [120,424]s 重叠，中段 15 分钟空窗消除。四格×两轮 EVT 逐字节一致、零 ERROR。**BB 现象**：红方 IADS 抢先于 SEAD，双 UCAV 在首投前 11.0/1.1s 被击落（蓝零投放），BB +365→+240；结构性发现——SEAD 竞速裕度对起点距离不变，保护性耦合需防区外 SEAD（P0.5 候选）。旧基线锚点 `output/P0_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。详见 `../调研/P0时间轴对齐实施报告.md`。
 ✅ **P0.5 防区外 SEAD（2026-12-21）**：雷达类滑翔弹投放窗 9→25 km（射程标定：40/30 km 全脱靶、25 km 4/5、≤20 km 5/5；28 km 环外防区外在当前气动模型下不可实现）。BB **直升机首次存活**（+240→+365）：防区外弹药饱和耗尽 buk_bn_2 弹库（红方拦截来袭弹 2 发）+ sam_bn_1_acq 致盲——对应原剧本 LUCAS"饱和"教义；AB 恢复 +865。四格×两轮 EVT md5 一致、零 ERROR。旧锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。详见 `../调研/P0时间轴对齐实施报告.md` §八。
 ✅ **P1 制空维度（2026-12-21 第一版）**：新增战斗机编成（蓝 F-35C×4 + F/A-18F×2 舰载护航；红 Su-30 CAP×4 + Scramble×3 快速升空），13 架战机 + 完整 BVR 空空交战链路。全部**自写**（`platforms/fighter.txt`、`weapons/aam/mrm.txt`、`strategies/blue+red_fighter_tasker.txt`），摆脱 CUI brawler 栈。四格×两轮 EVT md5 一致、零 ERROR。**制空效果**：BB 里红方 CAP+Scramble 在蓝打击机完成 SEAD 前将其击落（打击机发射 0、radar_kills 0），BB +365→+315、交互 +4575→+4525——「制空是强制前提」首次成为实验变量。旧锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。

## 当前最新锚点（2026-12-25，D19=A + D20=A + F-16A 误编清除 + RQ-170 高度对齐 + D22=G5 红方 L2 博弈优化 + D23-A 撤离航段与显示层语义对齐）

当前最新锚点为顶层 `output/case_BB.evt`（EVT md5 `2a638bad37e229adaa5f020be1b9c0ac`，两轮逐字节一致；原快照目录 `output/d19d20_anchor/` 已于 2026-12-25 交付树清理移除，未入库，本地备份于仓库外）：
BB 单格墙钟 15.5 / 23.5 s（两轮日志，环境波动）、EVT 2.30 MB、AER 6.1 MB；PQI 85.39、coverage 0.983、active_min 1.000、longest_gap 60.5 s、concentration 0.520、alternation 1.0、red_engagement_share 0.688、TOTAL 865、hard_error 1（H2 59）。
编成 141 个布阵块（+24 蓝方 LUCAS 蜂群 +17 真实坐标海军/民航背景 +5 CMO 通报/阶段可见标记；已删除误编为蓝方静态占位的 `f16a_falcon`）；维持 45 min、不追 708 单位。
5 条 CMO 无线电通报文本与阶段标注已核实进入 AER 回放；任务链 S3 t=318 → LZ t=732 → hvt_marker t=1632（严格 900 s）→ return_marker t=2006。
**D22 红方 L2 博弈优化（G5，2026-12-25 用户拍板落地）**：① SAM 目标过滤与优先级（排除 `msg_`/`civil_`/`mh47`，来袭弹药 > 蓝方平台 > LUCAS 蜂群；`strategies/red_engage_tasker*.txt`）；② EMCON 去抖 `min_active_s 20→50`、`passive_time_s 30→45`（`strategies/red_emcon_tasker.txt`，对应 CMO 原版雷达主动↔被动条令）；③a MANPADS 射程门限 `9000→2700 m` 对齐 540 kts×10 s = 2778 m 物理射程、pk `0.02→0.05`（`strategies/red_ground_skirmish_tasker.txt`、`weapons/sam/manpads.txt`）。实测 SAM 误打消息标记 2→0、EMCON 开关 21→14、MANPADS 有效射击 1/15→11/11，史实结局不变（TOTAL 865、四项计分全达成）。7 组参数扫描与权衡曲线见 `../调研/复刻保真缺口台账.md` §十六；原始实验脚本与逐组复验数据 `output/exp_red_game/`、G0 基线备份 `output/anchor_20261225_pre_g5/` 已于 2026-12-25 交付树清理移除（未入库，本地备份于仓库外）。
**D23-A 撤离观感与语义对齐（2026-12-25 用户拍板 A1）**：删去 `scenarios/s1_alert_chain.txt` 中 `s3_helo_insert` 原终点 `stop`，追加沿硫磺岛号方位（北偏东 8.19°）78 km 持续撤离航段（DEM 显式 MSL 120 m、最小插值 AGL 332.2 m、坡度 0%，终点需 ~1013 s @77 m/s 覆盖 t=2014..2700 s，45 min 场景内不再停飞）；`visual_elements.txt` 中随行标注改为纯机名，阶段语义由 `msg_lz_touchdown`(t=732) → `msg_extraction_rtb`(t=1632) → `msg_safe_return`(t=2014) 接力；`msg_safe_return` 预置标记由 13:20N（距飞机 305 km 的硫磺岛号 LZ）移至撤离航段旁 10:48N 66:50W，AER 显示层文本改为「EXTORTION 1 CLEAR OF LZ, EXTRACTION EN ROUTE TO IWO JIMA」，CMO 原版「欢迎回舰」台词仍保留在 `case_BB_stdout.txt`。详见 `../调研/复刻保真缺口台账.md` §十七。
**注意**：新增或删除任何平台（哪怕纯显示、零传感器/武器）都会改变同时间戳事件队列并引发全局 PRNG 漂移，必须重锚定并两轮 EVT md5 验证；详见 `../调研/复刻保真缺口台账.md` §十四、§十五。改前锚点备份 `output/anchor_20261224_pre_d19d20/`、`output/anchor_20261225_pre_f16_cleanup/`、`output/anchor_20261225_pre_alt_units/`、`output/anchor_20261225_pre_g5/` 与 `output/anchor_20261225_pre_d23a/` 已于 2026-12-25 交付树清理移除（未入库，本地备份于仓库外），D24 两档强度带宽实测见 `../调研/复刻保真缺口台账.md` §十八。

## 怎么跑

```bash
cd E:/AFSIM/CMO_Operation_Absolute_Resolve/afsim_ar_real
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" case_AA.txt
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" case_AB.txt
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" case_BA.txt
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" case_BB.txt
python post_score.py
```

`mission.exe` 退出码 0（IADS 底座无 brawler 的退出段错误）。每格产出
`output/<case>.evt`（事件流）、`.aer`（Mystic 回放）、`.log`（日志）。
`post_score.py` 从 EVT 离线生成 `<case>_score.csv` 并打印 2×2 净贡献。

## 目录结构

```
afsim_ar_real/
├── setup.txt              # 公共设置：类型 include、事件输出（不含策略）
├── case_AA.txt            # 2×2 入口：蓝裸/红裸（基线）
├── case_AB.txt            # 蓝完整/红裸
├── case_BA.txt            # 蓝裸/红完整
├── case_BB.txt            # 蓝完整/红完整
├── strategies/
│   ├── blue_naked.txt     # 蓝裸策略：UCAV 空壳 task_mgr + 直升机不挂里程碑
│   ├── blue_full.txt      # 蓝完整策略：脚本 tasker 自动投弹 + 直升机突击里程碑
│   ├── blue_strike_tasker.txt  # 蓝方打击处理器（可复用）
│   ├── helo_naked.txt     # 直升机裸策略：MH47G_BASE 空壳，不触发活捉/返航
│   ├── helo_full.txt      # 直升机完整策略：挂 AR_HELO_MILESTONE，触发活捉/返航
│   ├── red_naked.txt      # 红裸策略：SAM 空壳 task_mgr，不开火
│   ├── red_full.txt       # 红完整策略：脚本 tasker 主动 SAM 交战
│   ├── red_engage_tasker.txt   # 红方 S-300 交战处理器（可复用）
│   └── red_engage_tasker_med.txt # 红方 Buk 中近程交战处理器（阶段 5）
├── platforms/ sensors/ signatures/ weapons/   # 本机 IADS/hellfire 真实类型（自包含）
│   ├── mh47_helo.txt      # 真实运输直升机 MH-47G（MH47G_BASE + 里程碑处理器）
│   └── tier_a_static.txt  # P1 Tier A 关键平台静态占位类型（不挂策略/传感器/武器）
├── scenarios/
│   ├── laydown.txt        # 真实坐标布阵（含 CMO 解包经纬度）
│   └── nets_zones.txt     # 交战区
├── event_output.txt event_pipe.txt            # 事件开关（照抄本机 IADS 演示）
├── post_score.py          # 离线计分
└── output/                # EVT/AER/LOG/计分
```

## 策略解耦原理

每个 case 入口只做一件事：include 一对策略文件。策略文件定义**同名 platform_type**，
各版本只改挂载的处理器：

- `AR_BLUE_STRIKE`（打击机）：`delete processor task_mgr` + 重建 → 换投弹策略
- `AR_RED_SAM_BN`（防空营）：`delete processor task_mgr` + 重建 → 换交战策略
- `AR_MH47G`（运输直升机）：派生自 `MH47G_BASE`，full 挂 `AR_HELO_MILESTONE`（活捉/返航
  里程碑），naked 不挂 → 换突击策略
- 平台实体、传感器、武器、坐标、地形、计分规则全部共用，不动

换策略 = 换几行 include。这是 `blue_flight_lead.txt` 之于蓝方的同类做法，
扩展到红方与直升机后形成六个独立策略件。

L1 裸策略口径：去掉编队级指挥（task_mgr 空壳 / 不挂里程碑），保留本机传感器与武器实体。

## 真实场景要素

坐标来自 CMO 原想定解包文件 `AR_scenario_decoded.xml` 的真实经纬度：

| 目标 | CMO 真实坐标 | AFSIM 布阵 | 角色 |
|---|---|---|---|
| S-300VM 营 #1 | 10.447N / -66.705W | `sam_bn_1` + ACQ/TTR/发射车 | 真实交战 |
| S-300VM 营 #2 | 10.318N / -66.872W | `sam_bn_2` + ACQ/TTR/发射车 | 真实交战 |
| Buk-M2E 排 #1/#2 | 10.444N / -66.795W、10.570N / -66.917W | `buk_bn_1/2` + ACQ/TTR/发射车 | **真实交战（阶段 5）** |
| C-802 岸防 | 10.619N / -66.725W | `c802_battery_1` | 静态占位（`TIER_A_SSM`，图标 `sa-10_launcher`） |
| S-32 潜艇 | 11.265N / -66.689W | `s32_caribe_sub` | 静态占位 |
| HVT (Kingmaker/Fuerte Tiuna) | 10.4495N / -66.9013W（CMO LZ 四边形中心 `10:26:58.3n 66:54:04.6w`） | `hvt_kingmaker` | 活捉判据（`mh47_extortion_1` 在 2 km 圈内持续 900 s） |
| 平民 | 加拉加斯外围 | `civilian_1` | 计分占位 |
| CVN-78 福特号 | 16.101N / -66.877W | `cvn78_ford` | 静态占位 |
| LPH-2 硫磺岛号 | 13.467N / -66.450W | `lph2_iwo_jima`（`blue_strike_1/2` 原从此突入，P0 后起点前移 11:00N） | 静态占位 |
| RQ-170（原与 F-16A 同列） | 15.820N / -68.555W | `rq170_sentinel` | 纯 ISR 侦察巡逻（`AR_RQ170_ISR`，图标 `ucav`，36000 ft msl，不打击）；F-16A 误编静态占位已于 2026-12-25 删除 |
| MH-47G 运输直升机 | 突入航线 | `mh47_extortion_1` | 活捉/返航/损失判据 |

**P1 静态占位说明**：上表"静态占位"5 个平台（`tier_a_static.txt` 定义的 `TIER_A_SHIP/AIRCRAFT/GROUND/SUB`；原 6 个含 RQ-170）
只按解包真实坐标还原布阵，**不挂传感器/武器/策略/处理器**，不参与探测链与交战，因此不改变四格计分。
2026-12-24 起地面静态占位由单一 `TIER_A_GROUND` 拆为 5 类兵种专用类型（`TIER_A_GROUND` 真雷达 8、`TIER_A_SSM` 导弹排 7、`TIER_A_INFANTRY` 步兵排 8、`TIER_A_AAA` 高炮/防空 6、`TIER_A_ARTY` 自行火炮 1，含 P3 转录 29 个），仅换图标不改物理与行为，详见台账 §13.6。
`rq170_sentinel` 已于 2026-12-24 方案 B 升级为 `AR_RQ170_ISR`（`platforms/rq170_isr.txt`）：200 km 几何 ISR 传感器 +
战区西缘闭环巡逻、`icon ucav`，不挂武器/任务器，仍不参与交战与计分；2026-12-25 按 CMO XML `CA 10972.8 m = 36000 ft` 由 25000 ft 对齐至 36000 ft；详见 `调研/复刻保真缺口台账.md` §十二、§十五。
方案 A 可见判据层（§十三）：`scenarios/visual_elements.txt` 预定义 Mystic 文本标注与 LZ 兴趣点，`platforms/hvt_capture_marker.txt`
在 `mh47_extortion_1`（MH-47G）守满 900 s 活捉瞬间动态创建蓝方 `kingmaker_secured` 标记（`icon infantry`，2D 可见），并把 CMO 原版 5 条无线电通报输出到 `case_BB_stdout.txt`（2026-12-24 起另经 `AR_CMO_MSG_MARKER` 与 `scenarios/visual_elements.txt` 写入 AER，Mystic 回放文本可见）。详见台账 §十三、§13.4。2026-12-24 已按 CMO 原版 LZ 四边形中心修正坐标、判定圈由 15 km 收紧为 2 km，盘旋 9 圈覆盖完整 900 s（实测守候全程最大偏离 1871.2 m），详见台账 §13.5；同日按 DEM 加密 52 个显式 MSL 航点修复进近/返航穿山（实测最小 AGL +68.8 m、零负值），详见台账 §13.7。
加入后四格两轮 EVT 逐字节一致，TOTAL 与净贡献不变（底层发射/命中计数因平台实体改变随机数
消耗顺序而有微差，属预期）。这些占位是为 Mystic 回放与后续"带行为平台"扩展提供骨架。

平台类型全部来自本机 `demos/iads`（`LARGE_SAM_BATTALION`/`ACQ_RADAR`/`LARGE_SAM_TTR`/
`LARGE_SAM_LAUNCHER`/`EW_RADAR`/`TARGET`/`UCAV`）和 `demos/hellfire`（HELO_MOVER）。
地形：**真实 DEM（CMO 同源 30 弧秒）**，`terrain/theater_dem_s16.tif`；雷达视距与低空地形
遮蔽生效。平坦对照版见 `../afsim_ar_flat/`（其 `setup.txt` 无 terrain 块）。

## 四格结果（地形版主基线，四格均显式 `random_seed 6453`）

| 格 | 蓝发射 | 蓝命中 | 红发射 | 里程碑 | 计分项（scored_items） | TOTAL |
|---|---|---|---|---|---|---|
| AA 裸/裸 | 0 | 0 | 0 | 无 | 无 | 0 |
| AB 蓝全/红裸 | 33 | 17 | 0 | 活捉+返航 | hvt_secured + safe_return + radar×5 + site×4 | +865 |
| BA 蓝裸/红全 | 0 | 0 | 27 | 无（直升机被 Buk 击落） | defeat + helo_down | −5075 |
| BB 双方全 | 24 | 11 | 40 | 活捉+返航（直升机存活） | hvt_secured + safe_return | +315 |

2×2 净贡献（地形版，基于 TOTAL）：蓝方 +865、红方 −5075、交互项 +4525。

> **P0 时间轴对齐后（2026-12-21）**：起点 13:28N→11:00N。AA/AB/BA 计分不变（AB 投放时刻
> 23:09–25:37 → 03:57–06:40）；BB 中红方 IADS 在双 UCAV 首投前 11.0/1.1s 将其击落
> （blue_fired 2→0），BB +365→+240、交互 +4575→+4450。SEAD 竞速裕度对起点距离结构性
> 不变（几何无法让 SEAD 抢先），保护性耦合需防区外 SEAD（P0.5 候选，见实施报告 §六）。
> 旧基线锚点 `output/P0_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`（EVT md5 = 原 2d99e/02960/f8f9a/29845 系列）。
> `post_score.py` 新增 `return_fragile` 诊断：return_marker→击落 3.9s 竞速在 P0 基线的 BB 存在。
>
> **P0.5 防区外 SEAD 后（2026-12-21）**：雷达类投放窗 9→25 km。AB 恢复 +865（4 发滑翔
> 命中 + GPS 附带）；BB 双 UCAV 仍被击落，但 3 发防区外弹使 buk_bn_2 的 4 发弹库耗尽
> （红方拦截来袭弹 2 发）且 sam_bn_1_acq 致盲 → 直升机 397.4s 被探测却无弹可射、
> **首次存活**，BB +240→+365，3.9s 返航竞速消失。旧锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。
>
> **P1 制空维度后（2026-12-21）**：`blue_fired`/`red_fired` 口径扩为含战机发射（此前只统计打击机
> /SAM）。新增 13 架战机，BB 里红方制空在蓝打击机完成 SEAD 前击落蓝 UCAV（blue_strike 发射 0、
> radar_kills 0），BB +365→+315、交互 +4575→+4525；空战链路自写（fighter/mrm/fighter_tasker），
> 空战传感器为几何传感器简化（诚实标注，后续可换真实 AESA）。旧锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。

> **计分口径（2026-12-18，Q1 已定：精确累加）**：`radar_neutralized`（每雷达 +50）与
> `s300_destroyed`（每营 +75）改为按数量累加，还原 CMO 原剧本可重复计分语义（`E_Radar_Kill`
> 每雷达各计一次）。AB 因此 +440 → +865（5 雷达 +250、4 营 +300，比去重多 425 分）；BB 恰各 1 个，
> 累加=去重=+365；BA/AA 不变。五项二值事件（hvt/helo/safe_return/civilian/defeat）本就去重=累加。
> 脚本同时输出 `TOTAL_dedup`（旧去重口径）与 `radar_kills`/`site_kills` 计数，供比对。

> **阶段 5 火力扩编前后对比（详见 `../调研/阶段5_火力扩编归因报告.md`）**：扩编前
> （阶段 4）地形版四格为 AA=0 / AB=+440 / BA=0 / BB=+315，直升机贴地突防成功、全程存活。
> 加 Buk 中近程 SAM 后，直升机在 HVT 附近进入 Buk 8nm 交战圈、T≈423.9s 被击落——**Buk 补上
> S-300 的低空盲区，是"低空突防"的战术克星**，BA 从 0 翻回 −5075、BB 从 +315 降到 +240。
> 蓝方策略改「目标区分语义」后 blue_fired 2→11（先雷达后阵地、武器适配），但七项计分去重，
> AB 分数仍 +440——计分体系对"打击质量"不敏感（见技术债 7）。

> **问题 1/2 修复后（2026-12-17，详见 `../调研/阶段5_火力扩编归因报告.md` 第七节）**：航线对齐 +
> track 来源过滤后，AB blue_fired 11→7（无重复、无跨机），red_ew_radar / sam_bn_1 营 / buk_bn_2 营等
> 此前漏打目标全部被毁；BB 因 blue_strike_2 在对抗格也能摧毁 buk_bn_2（+125）从 +240 升到 +365。

### 平坦版对照基线（`afsim_ar_flat/`，`setup.txt` 无 terrain 块）

| 格 | TOTAL | 计分项 |
|---|---|---|
| AA | 0 | 无 |
| AB | +440 | hvt_secured + radar_neutralized + s300_destroyed + safe_return |
| BA | −5075 | defeat + helo_down（直升机被击落） |
| BB | +175 | helo_down + hvt_secured（活捉后 33s 被击落，timing_fragile=1） |

平坦版 2×2 净贡献：蓝方 +440、红方 −5075、交互项 +4810。

计分规则照抄 CMO 七项：雷达压制 +50、S-300VM +75、HVT +250（**活捉，非炸毁**）、
直升机击落 −75、安全返航 +65、误伤平民 −50、任务失败 −5000，全记美方名下。
P0-3 后六项由真实 EVT 事件驱动（撤离/返航为压缩时间窗抽象，见技术债），
`civilian_killed`(−50) 因当前无武器指向平民而未触发。

## 已知技术债（必须标注，不可当战役结论）

1. ~~**蓝方 GPS 炸弹命中为 0**~~ **已解决（2026-12-14）**：根因是唯一的 GPS 炸弹
   （quantity=1）打向机载 ESM 在远距离探测的动态 track，坐标过期脱靶，弹量耗尽后对
   静态目标的请求全部 `WEAPON_FIRE_ABORTED`。修复在 `strategies/blue_strike_tasker.txt`
   （纯策略层，未动武器定义与 L1 骨架）：①静态目标白名单，只打布阵里定义了精确坐标
   track 的 `sam_bn_1/sam_bn_2/hvt_kingmaker`；②投放距离窗口 9 km，避免 GPS 炸弹在
   18.5 km 边界发射后长时间飞行落点漂移。验证：AB 命中 4、脱靶 0，四格固定 seed 两轮
   EVT 逐字节一致。
2. ~~**返航/失败/HVT 分未真实触发**~~ **已解决（2026-12-14，P0-3）**：新增真实运输直升机
   `mh47_extortion_1`（`MH-47G` 语义），里程碑处理器 `AR_HELO_MILESTONE` 在飞抵目标区/撤离时
   打开标记传感器，EVT 留 `SENSOR_TURNED_ON` 痕迹，离线计分据此判 `hvt_secured`(活捉)/
   `safe_return`。`helo_down` 改用该直升机平台 `PLATFORM_BROKEN`（不再用蓝机占位）；
   `defeat` 由"直升机被击落且未活捉"触发。**遗留**：①返航用"活捉后延迟 300s"时间抽象，
   非真实几何返航——本机 WSF_AIR_MOVER 的 route 在往返第二航段会卡住，待换回旋翼机模型
   并重做航线；②HVT 判定阈值为距目标 15km（非贴脸），且直升机出生点距 S-300 阵地过近，
   BA/BB 在 ~153s 即被击落（**仅平坦版**；地形版直升机 120 m AGL 贴地存活，见第 4 条）；
   ③平民误伤( −50)无武器指向，未触发。
3. ~~**无 seed 显式固定**~~ **已解决（2026-12-14）**：四个 case 入口均已写
   `random_seed 6453`（复用 `afsim_min_proto` 与决策记录 8.6 的值）。两轮重跑的
   四格 EVT 与计分 CSV 逐字节一致，结果稳定可复跑。
4. ~~**地形平坦**~~ **已解决（2026-12-17，阶段 0–3）**：`setup.txt` 挂载 CMO 同源 30 弧秒
   DEM，雷达视距与低空地形遮蔽生效；直升机高度语义改 120 m AGL 贴地跟随。**遗留**：①直升机
   初始化在 route 第一 waypoint（HVT）而非 position 起点，故"活捉 T=120s"与 creation_time
   几乎同步——平坦版同样存在，非地形引入；若追求真实突入航线需重排 route 顺序（会动活捉时序，
   待单独确认）；②20 m AGL 在陡坡处因 mover 爬升率不足会短暂贴地（AGL=0），不坠机，属物理
   结果；③`validate_terrain` 未跑（阶段 1 已用四点实读验证数据）。
5. **蓝方策略为自研**：CMO 原想定美方是玩家实时指挥，无可搬的策略代码；
   `blue_full` 按剧情骨架自研。红方策略映射 CMO 的 SAM 交战/EMCON 触发逻辑。
6. **IADS 指挥所的类型检查已改**：`platforms/iads_cmdr.txt` 里 `MakeAssignments()`
   增加对派生类型 `AR_RED_SAM_BN` 的识别，否则指挥所不分配任务。**阶段 5 注**：Buk 营
   （`AR_RED_MED_SAM_BN`）未加入该识别，但当前脚本版交战（`red_engage_tasker*`）遍历营自身
   `MasterTrackList` 自主开火、不依赖指挥所任务分配，故 Buk 照常交战。若将来回到状态机
   task_mgr 路线，需一并把 `AR_RED_MED_SAM_BN` 纳入 `MakeAssignments()` 类型检查。
7. ~~**计分去重（Q1）**~~ **已解决（2026-12-18，Q1 定精确累加）**：`post_score.py` 的
   `radar_neutralized`（每雷达 +50）/`s300_destroyed`（每营 +75）改为按数量累加，还原原剧本
   可重复计分；脚本同时输出 `TOTAL_dedup`（旧去重口径）与 `radar_kills`/`site_kills` 计数。
   AB 从 +440 升到 +715。
8. ~~**航线不匹配 + 跨机重复打击**~~ **已解决（2026-12-17）**：①`blue_strike_1/2` 航线已对齐各自
   track 的 9km 投放窗口（red_ew_radar / sam_bn_1 / buk_bn_1 / buk_bn_2 均被覆盖）；②
   `blue_strike_tasker` 加 `IsPredefined()` 过滤，只打 laydown `track` 块预置的静态航迹，ESM 动态
   航迹一律不投，blue_fired 11→7 全干净。详见阶段 5 报告第七节。
9. ~~**gps_bomb_2 弹量回退失效**~~ **已解决（2026-12-18）**：`fireAt` 加 `QuantityRemaining()>0`
   前置判断，弹尽时不再调用 `FireSalvo`（此前弹尽仍返回 true，堵死回退），`fireAtSite` 的
   gps_bomb_1 回退分支正确触发。修复后每机完整炸 2 个阵地营本体（重弹 1 + 中弹 1），AB
   site_kills 2→4、blue_fired 7→9、TOTAL +715→+865（累加口径）。

## Mystic 回放

用 `mystic.exe` 打开 `output/case_BB.aer`，能看到委内瑞拉坐标下的两套 S-300 阵地、
预警雷达、HVT 点，以及从加勒比海方向进入的两条突入航线——这是与占位原型
（`afsim_min_proto` 的 8v16 空战）的本质区别。
