# 《绝对决心》战区底图合成说明

> 本目录把另一 agent 取回的 CMO 原始 GIS 素材合成为一张"贴合 CMO 观感"的战区底图，并接入 AFSIM 的 Mystic（AFSIM 配套三维回放观察器）作为背景地图。
> **这是纯视觉层工作，不触碰 AFSIM 四格计分基线，不改变任何仿真结果。** 日期：2026-12-16。

---

## 一、成品与位置

| 文件 | 位置 | 说明 |
|---|---|---|
| `theater_basemap.png` | 本目录 + `afsim_ar_real/basemap/` | 战区底图预览（1987×1285，WGS84） |
| `theater_basemap.jpg` | 同上 | 供 osgEarth 加载的影像 |
| `theater_basemap.earth` | 同上 | osgEarth 地图配置，带四至 |
| `build_basemap.py` | 本目录 | 合成脚本（可复现） |

**Mystic 已自动接入**（本次已完成，无需手动操作）：
- 在 `WKF_Shared/Settings.ini` 注册为第 9 张地图 `Absolute Resolve Theater`；
- 在 `AFSIM-Mystic/Settings.ini` 设为 `activeMap`。
- 修改前已备份两份配置为 `Settings.ini.bak_20261216_163121`。
- 打开 `output/case_BB.aer` 即可看到平台图标叠加在战区底图上。

**2026-12-18 更新：叠加真实 3D 地形（含 GeoKey 修正 + XML 注释修复）**：`theater_basemap.earth`
新增 `<elevation>` 层，用 `gdal` 驱动挂接 AFSIM 同源 30 弧秒 DEM（`../terrain/theater_dem_s16.tif`，
即阶段 1 成品）。Mystic 内战区底图会凸起真实地形起伏（安第斯山系），与仿真物理层 `setup.txt`
的 `terrain` 块一致。纯视觉层改动，不影响四格计分。

> **坑 1（启动崩溃的真正根因，2026-12-18 18:41 对照实验确认）**：`.earth` 文件开头写了两行
> `#` 注释。`#` 不是合法 XML（可扩展标记语言）注释——XML 只认 `<!-- -->`——osgEarth（开源三维
> 地理渲染引擎）的 XML 解析器直接判定文档为空：
> `[osgEarth]* Error in XML document: Error document empty. (row 0, col 0)`
> MapNode（地图根节点）构造失败后，AFSIM 在 `UtoCmeTerrain::UpdateProjectorMatrix` 中对空节点
> 调用 `osg::Node::getOrCreateStateSet()`，触发 0xC8 读访问违例，Mystic 启动即弹致命异常。
> **对照实验**：换回含注释版 → 复现上述报错且 `mystic-exception.log` 时间戳更新；换回无注释
> 纯 XML 版 → 报错误、无新异常日志、进程稳定运行。**修复：删掉 `#` 行，`.earth` 必须是纯 XML。**
> 当前生效的 `theater_basemap.earth` 即无注释版；含注释版留在
> `.bak_20261218_1835_cncomment` 供对照。
>
> **坑 2（DEM 投影参数，独立隐患，非本次崩溃根因）**：阶段 1 的 `convert_dem.py` 把 GeoKey
> （GeoTIFF 的地理键标签）填错了——`2054=9107`（应为 9102，即"度"）、`2057=4326`（把坐标系
> 代码当半长轴，应引用 GeoDoubleParams 的 6378137.0）、`2049 cnt=0`（应为 7），且缺
> GeoDoubleParams 标签。这会让 GDAL（地理空间数据抽象库）严格解析出畸形椭球，elevation 层
> 无法正确加载。AFSIM 的 WsfTerrain 读高程靠 ModelPixelScale/ModelTiepoint，不依赖这几个 key，
> 所以仿真从未暴露，只有走 GDAL 路径的 Mystic 受影响。已修正 `convert_dem.py`（对齐官方
> `n37_w120_3arc_v2.tif` 的 7-key 结构 + GeoDoubleParams），重跑生成修正版 tif；GDAL 现能正确
> 解析 WGS84（世界大地测量系统 1984）的 `SPHEROID["WGS 84", 6378137, 298.257223563]`，
> 且四格 EVT md5 逐字节不变（证明栅格高程与仿真结果未受影响）。
>
> 注意：若重跑 `build_basemap.py` 会重新生成**不含** elevation 层的 .earth，需手动补回 elevation 块，
> **且不要加 `#` 注释**。

---

## 二、底图内容

- **地理范围**：北纬 7.98~18.26、西经 77.5~61.6（委内瑞拉北部—加勒比南岸），与想定参考点包围盒一致。
- **数据来源**（均来自 `地图复现资源包(1)/地图复现资源包/`）：
  - 地表覆盖：MODIS（中分辨率成像光谱仪）MCD12Q1 IGBP（国际地圈生物圈计划）分类栅格 4 块（`PN1718/PN1920/RQ1718/RQ1920`），值 0~16；
  - 国界海岸线：`world_borders.shp`（WGS84 地理矢量）；
  - 配色：参考 CMO 实际渲染瓦片 `05_渲染配方/配色样本瓦片/` 采样主色。
- **呈现**：加勒比海（蓝）、委内瑞拉陆地（黄褐草原 + 绿色植被 + 安第斯山系）、北部岛屿、国界海岸线。

---

## 三、与 CMO 原版的差异（近似还原，须在报告标注）

1. **配色为近似还原**：CMO 的 IGBP→颜色映射、晕渲光源、图层透明度均硬编码在 `Command.exe`，无独立配置文件可取。本底图按样本瓦片主色做近似配色，非逐像元一致。
2. **海洋颜色微调**：CMO 原版 landcover 把水体渲染为白色；本底图改为柔和海蓝（更可读）。若需严格还原，把 `build_basemap.py` 中 IGBP 0 的颜色改回 `(255,255,255)` 重跑。
3. **高程晕渲为近似还原（已接入，2026-12-16）**：资源包的 `.bgd` 私有格式已由另一 agent 破解——真编码是偏移 558 起的 int32（有符号 32 位整数）小端高程、单位米、nodata=−9999；此前我方按 float32 读才得到 nan/乱数。由其导出的 z=2 晕渲图（`06_高程晕渲/hillshade_z2.png`，1908×1248、0.008333°）按经纬度重采样到本底图 0.008° 网格后 Multiply 叠加。光源西北 315°/高度 45°、Z=2 为行业惯例多档供选，**非 CMO 精确原值**（`Command.exe` 硬编码不可读）。同批交付 `elevation_wgs84.tif/.asc` 战区高程栅格备查。验收见 `../调研/高程晕渲包v1_验收报告.md`。AWS 公开 SRTM 下载过慢的问题已绕开，不再需要。
4. **分辨率**：约 0.008°（≈0.9km），Visual（视觉）层足够，非高精地图。

---

## 四、技术处理要点（可复现）

运行命令（本机带 numpy/PIL 的解释器）：
```
C:/Users/Catherine/.workbuddy/binaries/python/envs/default/Scripts/python.exe build_basemap.py
```

脚本完成五件事：
1. 纯标准库解析 4 块 GeoTIFF 的 IFD 标签（PixelScale/TiePoint/StripOffsets），把 IGBP 栅格采样到战区网格；
2. 修补分幅接缝：`PN`/`RQ`、`1718`/`1920` 交界处浮点取整漏列，用左邻像元填充（曾产生横竖"黑线"，已修复，覆盖率 100%）；
3. 叠高程晕渲：`hillshade_z2.png`（0.008333°）按经纬度最近邻重采样到本图 0.008° 网格，Multiply 正片叠底（海面 255 不改变海蓝色）；
4. 纯标准库解析 Shapefile polyline 记录，只画两端都在战区扩张框内、且非超长（>300px）的线段，滤掉 Natural Earth 数据里的经纬线/南极基线瑕疵；
5. PIL 合成 → 输出 PNG/JPG → 生成 `.earth`（生成后需复制到 `afsim_ar_real/basemap/` 才被 Mystic 加载）。

---

## 五、恢复与回滚

- 恢复内置底图：把 `AFSIM-Mystic/Settings.ini` 的 `activeMap` 改回 `Blue Marble`（可用同目录 `.bak_20261216_163121` 备份整份恢复）。
- 底图文件可随时删除 `afsim_ar_real/basemap/`，不影响四格仿真与计分。
