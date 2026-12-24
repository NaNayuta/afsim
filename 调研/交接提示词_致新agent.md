# 任务交接：CMO《Operation Absolute Resolve》→ AFSIM 迁移底座

你是接任 agent。先通读全文，**不要凭假设重做已完成的工作**。

## 一、项目定位与铁律

把 CMO 想定《绝对决心》迁移到 AFSIM，用 **2×2 控制变量**做因果归因：
- 自变量：蓝方策略（full 完整 / naked 裸）× 红方策略（full / naked）
- 四格：AA 裸/裸、AB 蓝全/红裸、BA 蓝裸/红全、BB 双方全
- 净贡献：蓝=AB−AA、红=BA−AA、交互=BB−AB−BA+AA
- 蓝方＝美军（进攻方，原剧本 EEUU），红方＝委内瑞拉（防守方，VENEZUELA）；分数记美方名下。

**铁律（违反即作废）**：
1. 平坦版 `afsim_ar_flat/` 永不改动（对照锚点，其 post_score.py 仍是去重口径）。
2. 改任何仿真文件（策略/平台/场景/setup）必须四格重跑**两轮**，EVT md5 逐字节一致才采信。
3. seed 固定 6453；编成必须四格对称施加，不与策略耦合。
4. 计分是离线后处理，仿真内禁止新增周期事件或文件写盘（会扰动随机数）。
5. 改前先备份旧基线到 `output/<阶段>_anchor/`，保留回退锚点。

## 二、工作区与运行

- 主工作区 `E:/AFSIM/CMO_Operation_Absolute_Resolve/`；地形版主分支 `afsim_ar_real/`（后续改动都在此）；原型 `afsim_min_proto/`（不动）。
- AFSIM：`E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe`；API 文档 `.../documentation/html/_sources/docs/script/*.rst.txt`。
- 调研文档：`调研/`（路线分析、阶段报告、双方策略机制、想定走势、差距报告等）。

```bash
cd "E:/AFSIM/CMO_Operation_Absolute_Resolve/afsim_ar_real"
"E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" case_AB.txt > output/case_AB.log 2>&1  # 单格
for c in case_AA case_AB case_BA case_BB; do "E:/AFSIM/afsim-2.9.0-win64/bin/mission.exe" $c.txt > output/$c.log 2>&1; echo "$c EXIT=$?"; done  # 四格一轮
python post_score.py case_AA case_AB case_BA case_BB  # 计分
```

## 三、当前基线（seed=6453，地形版，累加口径，硬事实；2026-12-21 P1 制空维度后）

| 格 | TOTAL | blue_fired | radar_kills | site_kills | 说明 |
|---|---|---|---|---|---|
| AA | 0 | 0 | 0 | 0 | 无交战 |
| AB | **+865** | 33 | 5 | 4 | 活捉+返航+SEAD 全灭红方防空（含舰载联队 24 发 fox3） |
| BA | **−5075** | 0 | 0 | 0 | 直升机被 Buk 击落，defeat 主导 |
| BB | **+315** | 24 | 0 | 0 | 红方 CAP+Scramble 在 SEAD 前击落蓝 UCAV（打击发射 0）；直升机仍存活 |

净贡献：蓝 +865、红 −5075、交互 +4525。

EVT md5（P1 基线，两轮逐字节一致；锚点链：…/p0_anchor/ → pre_p05_anchor/）：
```
AA a880102ecb6d7b389564436762ee12cb   AB 782bbb543d73c479a457a0e1f1e31aed
BA fdbeb0fba6487e59eb92cc90a354b13e   BB 8b1568d26f8c1acb4844010253d98c95
```

## 四、计分口径（Q1 已定：精确累加）

`post_score.py` 离线后处理，七项全记美方名下，仿真内零事件、零 IO：
- `radar_neutralized` +50、`s300_destroyed` +75 —— 按数量累加（每个雷达/营本体各计一次，Buk 与 S-300 同级）
- `hvt_secured` +250、`safe_return` +65、`helo_down` −75、`civilian_killed` −50、`defeat` −5000 —— 均二值
- 同时输出 `TOTAL_dedup` 与 `radar_kills`/`site_kills` 供比对。**只改计分脚本无需重跑，用现有 EVT 重算即可。**

## 五、已完成里程碑（不要重做）

1. **地形物理层**（阶段 0–3）：`setup.txt` 挂 `terrain{geotiff terrain/theater_dem_s16.tif}`（CMO 同源 30 弧秒 DEM）；直升机 120 m AGL（离地高度）贴地跟随；SAM 发射解算用目标真实 MSL（平均海平面高度）。
2. **火力扩编**（阶段 5，Q5「最小充分」）：红方加 Buk-M2E 中近程 SAM（长/中分层）；蓝方改「先雷达后阵地」目标区分语义。
3. **问题 1/2/4 修复**：蓝方航线对齐各自 track；`IsPredefined()` 过滤杜绝跨机重复；`fireAt` 加 `QuantityRemaining()>0` 使弹尽正确回退。
4. **策略文件解耦重构**（12-21）：4 个派生 platform_type 只在 `strategies/base_naked.txt` 定义一次，处理器由 `$<宏:默认值>` 选中；full 格仅多 include 一个增量文件（blue/red_strategy.txt，须在 `include setup.txt` 之前）。四格差异＝AA 零 / AB 1 / BA 1 / BB 2 个策略文件；两轮验证 EVT md5 一致、零 ERROR。详见 `调研/策略文件解耦重构_单增量文件设计.md`。
5. **Mystic 可视化打通**（12-18）：`basemap/theater_basemap.earth` 为无注释纯 XML（`#` 注释会让 osgEarth 解析失败、启动崩溃），已挂 elevation 层指向 `../terrain/theater_dem_s16.tif`；DEM 的 GeoKey 已修正。配置 `activeMap=Absolute Resolve Theater`，可看安第斯山真实起伏并回放 `.aer`。详见 `底图合成/README_底图合成说明.md`。
6. **P0 时间轴对齐**（12-21）：蓝打击机起点 13:28N→11:00N（`laydown.txt` 两机各 route 首航点+position，删旧 11:30N 航点），投放窗口 03:57–06:40 与直升机窗口 [120,424]s 重叠、中段空窗消除；`post_score.py` 加 return_fragile 诊断（修复 return_marker→击落 3.9s 盲区）。四格×两轮 EVT md5 一致、零 ERROR。关键发现：SEAD 竞速裕度对起点距离结构性不变，保护性耦合需防区外 SEAD（P0.5 候选）。详见 `调研/P0时间轴对齐实施报告.md`。
7. **P0.5 防区外 SEAD**（12-21）：`blue_strike_tasker` 的 `fireAt` 增加投放距离参数，雷达类滑翔弹 9→25 km（射程标定：40/30 km 全脱靶、25 km 4/5、≤20 km 5/5；"28 km 环外防区外"在本气动模型下不可实现）。BB **直升机首次存活**：buk_bn_2 弹库被防区外弹药饱和耗尽 + sam_bn_1_acq 致盲（红方拦截 2 架来袭弹）；AB 恢复 +865。锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`。详见 `调研/P0时间轴对齐实施报告.md` §八。

## 六、文件结构导览（afsim_ar_real/）

- `setup.txt` 全局配置+terrain 块+seed；`case_AA/AB/BA/BB.txt` 四格入口
- `scenarios/laydown.txt` 布阵 + 蓝方 track 白名单 + 航线
- `strategies/`：`base_naked.txt`（公共裸态）、`blue_strategy.txt`/`red_strategy.txt`（增量）、`blue_strike_tasker.txt`（蓝打击核心）、`red_engage_tasker.txt`/`_med.txt`（红交战）；旧 `*_full/*_naked` 已不引用
- `platforms/`：S-300 四件套（large_sam_*）+ Buk（medium_sam_*）+ 直升机 + UCAV；`weapons/`：SAM、GPS 炸弹、滑翔炸弹
- `post_score.py`（离线计分）、`terrain/theater_dem_s16.tif`（DEM）、`basemap/theater_basemap.earth`（Mystic 地图）

## 七、下一步主线：复刻保真路线图（P1 扩大版制空 → P1.5 直升机叙事 → P2 EMCON → P2.5 IADS 协同 → P3）

**已完成（12-21 同日）**：
- **P0 时间轴对齐**：蓝打击机起点 13:28N→11:00N，投放窗口与直升机窗口重叠，中段空窗消除（锚点 `output/P0_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`）。
- **P0.5 防区外 SEAD**：雷达类滑翔弹投放窗 9→25 km（标定：40/30 km 全脱靶、25 km 4/5、≤20 km 5/5；28 km 环外防区外在当前气动模型下不可实现；锚点 `output/pre_p05_anchor（2026-12-24 已从交付树移除，可从 Git 历史恢复）/`）。BB **直升机首次存活**——机理是防区外弹药把 buk_bn_2 的 4 发弹库耗尽（红方拦截来袭弹 2 发）+ sam_bn_1_acq 致盲，对应原剧本 LUCAS"饱和"教义；AB 恢复满额 +865。

**新基线（两轮 EVT md5 一致、零 ERROR）**：AA=0、AB=+865、BA=−5075、BB=+365；净贡献 蓝 +865、红 −5075、交互 +4575（数值与旧锚点巧合相同，机理已完全不同：BB 由"事后打击"变为"饱和掩护下直升机存活"）。

**下一步（2026-12-21 主线修订，用户确认）**：核心主线改为"**依照 CMO 原剧本完善复刻保真度，验收方为熟知空战但不熟悉计算机的专家，内行眼里不玩具、无一眼可见纰漏**"。执行序列：**P1 扩大版制空+编成**（舰载联队 F-35C/F-18F 近似 + Su-30 Scramble 链 + AIM-120/9 空空交战 + SOJ 伴随干扰）→ **P1.5 直升机叙事**（真实突入 route + 旋翼机运动 + 15 分钟地面窗口 + end_time 延长）→ **P2 EMCON** → **P2.5 IADS 协同** → **P3 加油/蜂群/节奏**，P4 降级。资产盘点已完成：本机有 `demos/brawler/`（含 8v16）、AIM-120/9 定义、wsf_brawler 插件、F-35/Su-30 模型。**验收展示格 = BB（双方 full）**。详见 `调研/复刻保真路线图_专家验收主线.md`（专家验收 checklist + 每步范围/风险/验收方式）。技术债：真防区外（>28 km）需 ARM/增程武器模型。所有新增单元四格对称施加；新增计分项只改 `post_score.py`。

**动手前先确认**：`cd afsim_ar_real && python post_score.py case_AA case_AB case_BA case_BB` 复现 0/+865/−5075/+365，再读 `调研/P0时间轴对齐实施报告.md`（P0 §一~七 + P0.5 §八）。遇基线不一致先停下核对，不要盲目覆盖。

## 八、开放问题与技术债

- **Q1 计分** ✅ 精确累加；**Q5 规模** ✅ 最小充分；**Q6 硬伤**基本解决（33s 活捉→击落窗口已消；P0.5 后 BB 直升机存活，3.9s 返航竞速消失；BA 仍 defeat 主导属实验设计内）；**Q2 EMCON / Q3 制空 / Q4 敏感装备** ❌ 未决。
- SEAD 任务已实现（GPS 炸弹打雷达/阵地），但**无**被动雷达导引头反辐射导弹模型（`harm2.txt` 仅注释残留）；**无**现成中近程 SAM（Buk 复用改）。
- route 顺序：直升机初始化在 route 首 waypoint（HVT 坐标），活捉 T≈120s 几乎与 creation_time 同步；真实突入需重排 route（会动时序，需单独确认）。
- 返航用「活捉后 300s」时间抽象，非几何返航；HVT 判定阈值 15 km；20 m AGL 陡坡短暂贴地属物理结果、不坠机。
- IADS（一体化防空系统）指挥所 `MakeAssignments()` 未纳入 `AR_RED_MED_SAM_BN`；红方 EMCON/Scramble 原 CMO 为死代码，需自研变量。
- 已知坑：DB3K 514 库不可得（480 CSV 够用）；GeoTIFF 单一巨型 strip 会崩（现用 int16 + 416 个 3 行 strip）；`.earth` 禁用 `#` 注释；AER（AFSIM 事件记录器）含时间戳，同格连跑 md5 会变，验证以 EVT 为准。
