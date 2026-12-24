# 地形物理层 · 阶段 1 数据准备完成说明

> 完成日期 2026-12-17。用户决策：地形版与平坦版**并存**，分辨率 **30 弧秒**；本阶段只做数据准备，
> **不挂 terrain 块、不改直升机高度、不重跑四格**——阶段 2 实测须等用户另行下令。
>
> **2026-12-24 交付清理注记**：下表 `smoke_test/smoke.txt`、`smoke_test/smoke_stdout.txt` 及
> `theater_dem_s16.tif.bak_geokey_fix` 已从 GitHub 交付树移除，结论与数值不变，原始文件可从 Git 历史恢复。

---

## 一、交付产物

| 文件 | 说明 |
|---|---|
| `convert_dem.py` | 转换脚本（纯标准库），从资源包 `elevation_wgs84.tif`（int32）生成 AFSIM 可读 DEM |
| `theater_dem_s16.tif` | 成品：1908×1248、int16 有符号、无压缩、EPSG:4326、416 条带 × 3 行，4,766,086 字节 |
| `smoke_test/smoke.txt` + `smoke_stdout.txt` | 隔离加载烟测场景与成功输出（可复现证据） |

**源数据**：`地图复现资源包(1)/地图复现资源包/06_高程晕渲/elevation_wgs84.tif`（30 弧秒 = 0.008333°，战区 bbox W=-77.5 / E=-61.6 / S=7.9 / N=18.3）。

## 二、关键发现：AFSIM 2.9.0 对 GeoTIFF 有两个隐藏约束

`terrain.rst` 第 239–243 行只写了三条要求（无压缩 / 地理经纬度投影 / 2字节整数或4、8字节浮点），但实测还有两条文档没写：

### 坑 1：float32 会崩溃（SampleFormat=3）

严格按文档做 float32 版本（SampleFormat=3），独立解析核验全部正确（四至、抽样值、标签都对），但 AFSIM 用 `WsfTerrain.TerrainElevInterp()` 查询时**触发致命异常** `GeoLatLonGridTile::~GeoLatLonGridTile` 读越界（`mission-exception.log`）。

### 坑 2：真正根因是"单一巨型条带"

改用 int16（对齐 AFSIM 官方样本 `n37_w120_3arc_v2.tif` 的 16-bit signed int）**仍然崩溃**。逐 IFD 标签对比官方样本后发现真正差异：

| 项 | 官方样本（正常） | 我方初版（崩溃） |
|---|---|---|
| RowsPerStrip | **3**（401 个 strip） | **1248**（1 个 4.7MB 巨型 strip） |
| ImageWidth/Height 类型 | SHORT | LONG |
| GeoKey 数量 | 7 keys | 3 keys |

AFSIM 的地形 tile 管理对单个超大 strip 有 bug（`_chkstk` 栈溢出特征）。**改为 416 个 3 行 strip、并对齐官方 GeoKey 结构后，一次性通过**。

> 结论：数据类型不是主因（float32/int16 都符合文档），**条带结构才是**。最终采用 int16 是因其为 AFSIM 官方样本同款格式，最稳妥；战区高程 −5590~5453 m 在 int16 值域内，无损。

### 对照实验证据链（方法可复现）

1. 纯加载场景（无脚本查询）→ exit=0，说明 GeoTIFF 能被解析；
2. float32 + 脚本查询 → 崩溃；int16 单条带 + 脚本查询 → 崩溃；
3. AFSIM 官方样本 GeoTIFF + **完全相同的脚本查询** → exit=0、`AFFSAMPLE_H=2490` 正确读出 → 证明脚本写法无误；
4. int16 + 416 条带 + 同样脚本 → exit=0，四个点高度精确读出。

## 三、独立核验结果

用全新解析器读回成品（不复用转换脚本逻辑）：

- 尺寸 1908×1248，SampleFormat=2（signed int），BitsPerSample=16，Compression=1（无压缩）；
- 四至 W=-77.5 / N=18.3 / E=-61.6 / S=7.9，与源 int32 一致；
- 416 strips × 3 rows，offset 连续，最后 strip 末尾 = 文件大小 4,766,086（一致）；
- **AFSIM 实读高度 vs 源 int32 抽样**（决定性证据）：

| 点 | 源 int32 (m) | AFSIM TerrainElevInterp (m) | 判定 |
|---|---|---|---|
| HVT / 加拉加斯 (10.5, -66.7) | 626 | **626** | ✓ |
| S-300 营 1 (10.45, -66.7) | 775 | **775** | ✓ |
| 加勒比海中心 (13.0, -70.0) | −1452 | **−1452** | ✓ |
| 加勒比海西部 (12.0, -72.0) | 45 | **45** | ✓ |

## 四、四格基线未受影响（阶段 0/1 边界）

- `afsim_ar_real/output/case_*.evt` 四个 md5 与冻结锚点完全一致（AA=1e2c31… / AB=90fd933… / BA=c60618… / BB=0382a6…）；
- `setup.txt` 仍无 terrain 块（第 12–14 行注释保持不变）；
- 平坦版副本 `afsim_ar_flat/` 已冻结，见其 `BASELINE_平坦版锚点.md`；
- 分数仍是 AA=0 / AB=+440 / BA=−5075 / BB=+175。

## 五、阶段 2 待办（等用户下令）

按路线分析第三节决策点 1，阶段 2 要**实测直升机高度语义**：

1. 在 case_AA 上临时挂 `terrain { geotiff terrain/theater_dem_s16.tif }`，验证加载（本阶段已用隔离场景证明可行）；
2. 用 `WsfTerrain.TerrainElevInterp()` 读 HVT（10.4083N/-66.8833W）与 LZ 中心的实际海拔，量化"1500 ft msl ≈ 457m 钻地"程度；
3. 对比 A. 抬 msl 到 3000ft vs B. 改 agl 120m 贴地，看哪个能正常飞抵；
4. 产出"地形加载 + 高度语义最小验证"结论，**到此处停下向用户汇报**，再决定是否全量推进阶段 3。

**阶段 2 尚未执行。**
