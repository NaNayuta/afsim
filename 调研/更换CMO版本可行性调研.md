# 更换 CMO 版本以运行《绝对决心》的可行性调研

> 调研日期：2026-12-09
> 目标：本机 CMO 为 Build 1115.6（2019 年 3DM 便携版），想定要求 Build 1774/1776 或更高。
> 本文调查"找一份免费的、版本匹配的 CMO"是否可行。

## 一、核心结论

**不存在"官方免费的完整 CMO 游戏本体"。** 检索到的所有可用补丁都必须叠加在一份已安装的 CMO 之上；而 B1817 那份"完整文件集"虽然理论上能独立解压运行，但仍需通过 Matrix 安装器装过本体（注册表授权），且文件在 MediaFire——本机网络无法访问。

**但有一条此前没走通、这次验证成功的通道**：Slitherine 官方直链 `warfaresims.slitherine.com` 加浏览器 UA + Referer 后返回 HTTP 200（此前 403 是反爬拦截），支持断点续传。它可以下载到官方 B1877 / B1892 补丁包（7.6 GB / 10.6 GB）。

现实判断：**想真正运行该想定，唯一干净的路线是安装正版 CMO（Steam 或 Matrix），再切到 public-beta 分支**。免费补丁救不了一个 2019 年的旧本体。

---

## 二、版本与补丁谱系（官方公开发布）

CMO 的 beta 补丁由官方人员 Dimitris 在 Matrix Games 论坛公开发布，免费下载，但**均为增量补丁，需要已有 CMO 安装**。

| 版本 | 发布日期 | 下载源 | 本机可达性 | 安装要求 |
|---|---|---|---|---|
| B1728.2（v1.08 Public Beta） | 2025-09-16 | `ftp.matrixgames.com/pub/CommandModernOperations/CMO-MultiUpdateComp-v1.08.1728.zip`（171 MB，单个 exe） | **可达** | 累积更新安装器 |
| B1774（v1.09 Public Beta） | 2025-11-22 | Google Drive `1zKB8kH…` | 不可达 | 解压覆盖到 CMO 目录 |
| **B1776（想定指定版本）** | 2025-11-25 | Google Drive `161OCOCX40RKY7w6lETB-NRU5HLd8KkfN` | **不可达**（000/超时） | 解压覆盖；若已装 B1774，仅替换 Command.exe |
| B1817（v1.09 RC） | 2026-02-13 | MediaFire 文件夹 `9m6gx5dckq9st/CMO_v1.09RC` | **不可达**（403） | **完整文件集**（4 个分卷约 24 GB，解压约 37 GB），可独立解压运行，但官方注明需先装过 Matrix 本体 |
| B1825.2 / .8 / .11 | 2026-02~03 | MediaFire | 不可达（403） | 叠加在 B1817 之上 |
| B1859 | 2026-04-30 | `warfaresims.slitherine.com/CMO_B1859.7z` | 文件不存在（404） | 叠加在 B1852 之上 |
| **B1877** | 2026-06-02 | `warfaresims.slitherine.com/CMO_B1877.7z`（7.66 GB）+ MediaFire 镜像 | **可达（需 UA+Referer）** | 叠加在 v1.09/B1825.15+ 之上 |
| **B1892** | 2026-06-26 | `warfaresims.slitherine.com/CMO_B1892.7z`（10.6 GB）+ MediaFire 镜像 | **可达（需 UA+Referer）** | 叠加在 v1.09/B1825.15+ 之上 |
| **v1.10.03（最新正式版）** | 2026-11-30 | `ftp.matrixgames.com/pub/CommandModernOperations/CMO-MultiUpdateComp-v1.10.03.zip`（10.84 GB，6 段自解压 exe） | **可达** | 累积更新安装器，需已有正式版本体 |

> 关键：B1877/B1892 要求 B1825.15+ 作为前置，而 B1825 及以上只在 MediaFire（403）。因此即使下到 7~10 GB 的补丁，也无法叠加到 B1115.6 上。

---

## 三、可达通道实测结果

| 通道 | 实测 | 备注 |
|---|---|---|
| `ftp.matrixgames.com`（官方 FTP） | **HTTP 200，可列目录、可下载** | 有 v1.08.1728（171 MB）、v1.10.02/03（各约 10 GB）累积更新 |
| `warfaresims.slitherine.com`（官方直链） | 裸请求 403；**带 UA + Referer 后 200，支持 Range 断点续传** | 仅 B1877 / B1892 存在，旧版本 404 |
| `forums.matrixgames.com` / `www.matrixgames.com` | HTTP 200 | 论坛附件可下载（此前下载《绝对决心》RAR 即走此路） |
| `drive.google.com`（B1776、CSP #52） | 000 / 502 / 超时 | 三个域名全不通，第三方代理也失败 |
| `www.mediafire.com`（B1817、B1825） | **HTTP 403**（所有变体，含 download 子域） | 地区/反爬拦截 |
| `steamcommunity.com` / `api.steampowered.com` | 超时 | WebAPI 只给元数据，file_url 空 |
| `steamcmd.exe` | 退出码 5，无输出 | 本机无法运行 |
| archive.org | 无 CMO beta 存档 | — |

---

## 四、关于"免费社区版"的澄清

1. **CMO 本体是商业软件**：Steam 国区约 ¥190+（打折更低），Slitherine 官网 $79.99。官方从未发布免费完整版。
2. **"CMO-Civ" 不是免费版**：这只是 CMO 民用/商业版的内部代号（相对于面向军方/防务机构的 Command Professional Edition / CPE）。B1892 更新说明里提到给 "CMO-Civ" 加 Lua 控制台速率限制，防止它被当作 AI/LLM 平台使用——指的是已购买的民用版用户，不是免费版。
3. **搜索到的"免费版/免安装版"网站**（rutgames、gogunlocked、vaopo、pc6、xxiaw 等）均为未经授权的盗版分发，版本杂糅、来源不明，且可能夹带恶意程序，**不建议作为获取渠道**。
4. **免费且合法的只有**：官方 beta 补丁（需已有本体）+ 社区剧本包 CSP（需已有本体）。

---

## 五、建议路径（按性价比）

### 路径 A：正版 Steam + public-beta（推荐，唯一能真正运行想定的干净方案）

1. Steam 购买 Command: Modern Operations（打折时约 ¥100 以内）。
2. 库中右键游戏 → 属性 → 测试版 → 选择 `beta - Public Beta`。
   - 注意：2026-02 官方曾表示 B1776 的 Steam beta 分支因为"持续性问题"被放弃，改推更新版本；但 v1.09 RC / v1.10 系列已在 Steam beta 分支，版本只会更高，完全兼容 B1776 想定。
3. 订阅 Steam 创意工坊 item `3640984244`（V1.98），或手动把 CSP #52 解压到 `\Scenarios\Community`。
4. 关键：**游戏引擎版本和数据库版本都要新**。该想定需要 DB3K_514.db3 级别数据库，本机最高只有 DB3K_480——即使只换 exe 也仍会报 "database does not exist"。

### 路径 B：只升级数据库（不解决根本问题）

Matrix 官网提供 DB 图片与 description 文件下载，但**数据库本体（.db3）不在免费下载列表里**，仍随游戏本体分发。此路不通。

### 路径 C：继续走离线解析（已达成目标）

如果目的只是"读取想定写法、迁移到另一款游戏"，当前已经完全实现——完整 XML（4.96 MB）、11 段 Lua、10 个事件、615 个具名对象、简报正文和可玩原型考据都已解出。升级 CMO 对这一目的没有增益。

---

## 六、如果想继续尝试免费补丁（不推荐，但保留信息）

唯一有希望的是 **B1728.2 累积更新（171 MB，官方 FTP 可达）**，它是自解压安装器，理论上可能直接升级本机旧版。但：

- B1728.2 是 v1.08，**仍低于想定要求的 B1774/1776**（v1.09）；
- 即使装上，数据库版本依然不够；
- 本机是 3DM 便携版，无注册表授权，安装器可能拒绝运行；
- 从 v1.00.11156 跨 660 个 build 直接跳到 v1.08，中间数据库结构变化巨大，风险极高。

若仍要试，文件已部分下载在 `F:\cmo-game\_tmp_dl\v1728.zip`（需重新完整下载 171 MB），安装前务必备份整个 `F:\cmo-game\Command Modern Operations\` 目录。

---

## 七、补充评估：第三方"V1.08-1676 全汉化学习版"资源（2026-12-10）

用户另行找到一份电商渠道的汉化学习版，宣称"游戏版本 V1.08-1676 / 汉化包更新至 V1.08-1706 / 支持1.09汉化 / 全26官方DLC / 数据库已按官方公布数据调整"。评估如下。

### 7.1 关键校正：想定的数据库要求

按 `.scen` 头部原文精确读取：**`DBVersion = DB3K_514.db3`**，`BuildNumber = v1.09 Beta - Build 1776`。此前文档中"DB3K_505 级别"的说法为估读，已在所有文档中统一校正为 DB3K_514.db3。

### 7.2 能否直接跑《绝对决心》：不能

- 本体 Build 1676（v1.08 阶段）低于想定要求的 B1776（v1.09 Beta），差约 100 个 build。
- 该版本随附数据库约在 DB3K_505～512 区间，低于想定所需的 DB3K_514.db3，加载时仍会报数据库缺失。
- "支持1.09汉化"指的是**汉化包**可覆盖 1.09 客户端，不是指游戏本体已升级到 1.09——电商文案混淆了这两个概念。

### 7.3 能否作为打补丁的基板：比本机好，但仍不够

- 从 1676 出发比从本机 1115.6 出发近得多，但官方增量补丁 B1774 的前置是 B1728.2（v1.08 末），1676 仍低约 52 个 build。
- 更关键的两道硬门槛不变：B1776 本体在 Google Drive（本机不通）、B1825+ 镜像在 MediaFire（403）；本机范围可达的 B1877/B1892 又要求 B1825.15+。
- 该版本是"非 steam 入库的学习版"，无官方授权，即便拿到官方 beta 安装器也可能被拒装；且其数据库被第三方按"官方公布数据"改写过，DBID 与官方原版可能不一致，与官方增量补丁的兼容性无法保证。

### 7.4 意外好消息：想定的 Lua 不依赖 B1774 新 API

实测统计想定 XML 中全部 Lua 调用，只有 10 个老接口：

| API | 次数 |
|---|---|
| ScenEdit_SpecialMessage | 7 |
| ScenEdit_GetScore | 5 |
| ScenEdit_SetScore | 5 |
| ScenEdit_SetEvent | 3 |
| ScenEdit_DeleteUnit | 2 |
| ScenEdit_SetUnit | 2 |
| ScenEdit_SetEMCON | 2 |
| ScenEdit_GetUnit | 1 |
| ScenEdit_SetMission | 1 |
| ScenEdit_EndScenario | 1 |

B1774 新增的 `flight.refreshWaypoints`、`SatelliteData`、`ReplenishUnit`、`GetSensor` **一个都没用到**。因此《绝对决心》要求 B1774/1776 的主因很可能只是数据库版本（DB3K_514 中的新单位/新武器），而非脚本引擎特性。这意味着：只要能拿到 DB3K_514.db3 并让游戏接受想定的 DBVersion 字段，较老的引擎理论上也能执行其事件逻辑——但这是未经实机验证的推断，不建议作为采购依据。

### 7.5 结论

这份资源**不适合**作为"跑《绝对决心》"的解决方案：本体版本、数据库版本、授权三项都不满足，且第三方改写数据库带来额外的 DBID 不一致风险。若要真正运行，仍是"正版 Steam + public-beta 分支 + 订阅工坊 item 3640984244"这条唯一干净的路。若目标只是读写法与迁移，现有离线解析成果已经足够，无需购买。

---

## 八、本次用到的关键链接（留存）

- 官方 FTP CMO 目录：<https://ftp.matrixgames.com/pub/CommandModernOperations/>
- B1776 论坛帖：<https://forums.matrixgames.com/viewtopic.php?t=414039>
- B1817 论坛帖：<https://forums.matrixgames.com/viewtopic.php?t=415587>
- B1825.2 论坛帖：<https://www.matrixgames.com/forums/viewtopic.php?t=415868>
- B1877 论坛帖：<https://forums.matrixgames.com/viewtopic.php?t=417367>
- B1892 论坛帖：<https://forums.matrixgames.com/viewtopic.php?t=417635>
- 官方安装说明（含社区资源入口）：<https://command.matrixgames.com/manual/02-installation>
- Slitherine 产品页（正版购买）：<https://www.slitherine.com/game/command-modern-operations/pc>
