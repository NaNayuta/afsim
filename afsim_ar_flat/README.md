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
│   └── red_engage_tasker.txt   # 红方交战处理器（可复用）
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
| Buk-M2E 排 #1/#2 | 10.444N / -66.795W、10.570N / -66.917W | `buk_m2e_1/2` | 静态占位 |
| C-802 岸防 | 10.619N / -66.725W | `c802_battery_1` | 静态占位 |
| S-32 潜艇 | 11.265N / -66.689W | `s32_caribe_sub` | 静态占位 |
| HVT (Kingmaker/Fuerte Tiuna) | 加拉加斯外围 | `hvt_kingmaker` | 活捉判据 |
| 平民 | 加拉加斯外围 | `civilian_1` | 计分占位 |
| CVN-78 福特号 | 16.101N / -66.877W | `cvn78_ford` | 静态占位 |
| LPH-2 硫磺岛号 | 13.467N / -66.450W | `lph2_iwo_jima` + `blue_strike_1/2` 从此方向突入 | 静态占位 + 突入 |
| RQ-170 / F-16A | 15.820N / -68.555W、10.143N / -67.211W | `rq170_sentinel` / `f16a_falcon` | 静态占位 |
| MH-47G 运输直升机 | 突入航线 | `mh47_extortion_1` | 活捉/返航/损失判据 |

**P1 静态占位说明**：上表"静态占位"8 个平台（`tier_a_static.txt` 定义的 `TIER_A_SHIP/AIRCRAFT/GROUND/SUB`）
只按解包真实坐标还原布阵，**不挂传感器/武器/策略/处理器**，不参与探测链与交战，因此不改变四格计分。
加入后四格两轮 EVT 逐字节一致，TOTAL 与净贡献不变（底层发射/命中计数因平台实体改变随机数
消耗顺序而有微差，属预期）。这些占位是为 Mystic 回放与后续"带行为平台"扩展提供骨架。

平台类型全部来自本机 `demos/iads`（`LARGE_SAM_BATTALION`/`ACQ_RADAR`/`LARGE_SAM_TTR`/
`LARGE_SAM_LAUNCHER`/`EW_RADAR`/`TARGET`/`UCAV`）和 `demos/hellfire`（HELO_MOVER）。
地形：平坦地球（无 DEM），未建模雷达视距遮蔽与低空地形遮蔽；接入可行性见
`调研/DEM接入可行性探查.md`（结论可做，待拍板）。

## 四格结果（四格均显式 `random_seed 6453`）

| 格 | 蓝发射 | 蓝命中 | 红SAM发射 | 里程碑 | 计分项（scored_items） | TOTAL |
|---|---|---|---|---|---|---|
| AA 裸/裸 | 0 | 0 | 0 | 无 | 无 | 0 |
| AB 蓝全/红裸 | 2 | 4 | 0 | 活捉+返航 | hvt_secured + radar_neutralized + s300_destroyed + safe_return | +440 |
| BA 蓝裸/红全 | 0 | 0 | 8 | 无（直升机被击落） | defeat + helo_down | −5075 |
| BB 双方全 | 0 | 0 | 8 | 活捉（后被击落） | helo_down + hvt_secured | +175 |

2×2 净贡献（基于 TOTAL）：蓝方 +440、红方 −5075、交互项 +4810。

> **计分来源**：AB 由真实事件触发四项——`hvt_secured`(+250，直升机飞抵目标区)、
> `radar_neutralized`(+50) + `s300_destroyed`(+75，GPS 炸弹命中) 、`safe_return`(+65，撤离里程碑)。
> **BA/BB 严重依赖失败判据**：两格直升机均在 T≈153s 被红方 SAM 击落；BA 未活捉 → `defeat`
> (−5000) 主导，红方净贡献 −5075 主要是失败罚分而非战损。BB 里活捉(T=120s) 早于击落
> (T=153s) 仅 33 秒窗口 → 判 `hvt_secured` 不判 `defeat`。**这一 33 秒时序是确定但脆弱的**，
> 改 seed、改起点或改 SAM 部署都可能翻转 BB 的符号，报告中必须标注其条件性，不可当战役结论。
> `post_score.py` 已在各 `<case>_score.csv` 输出 `hvt_to_helo_down_gap_s` 与 `timing_fragile`
> 字段，脆弱格自动标 1（不影响分数），便于 P2 多 seed 统计时自动筛出不可信样本。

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
   BA/BB 在 ~153s 即被击落；③平民误伤( −50)无武器指向，未触发。
3. ~~**无 seed 显式固定**~~ **已解决（2026-12-14）**：四个 case 入口均已写
   `random_seed 6453`（复用 `afsim_min_proto` 与决策记录 8.6 的值）。两轮重跑的
   四格 EVT 与计分 CSV 逐字节一致，结果稳定可复跑。
4. **地形平坦**：无委内瑞拉 DEM，雷达视距遮蔽未建模。
5. **蓝方策略为自研**：CMO 原想定美方是玩家实时指挥，无可搬的策略代码；
   `blue_full` 按剧情骨架自研。红方策略映射 CMO 的 SAM 交战/EMCON 触发逻辑。
6. **IADS 指挥所的类型检查已改**：`platforms/iads_cmdr.txt` 里 `MakeAssignments()`
   增加对派生类型 `AR_RED_SAM_BN` 的识别，否则指挥所不分配任务。

## Mystic 回放

用 `mystic.exe` 打开 `output/case_BB.aer`，能看到委内瑞拉坐标下的两套 S-300 阵地、
预警雷达、HVT 点，以及从加勒比海方向进入的两条突入航线——这是与占位原型
（`afsim_min_proto` 的 8v16 空战）的本质区别。
