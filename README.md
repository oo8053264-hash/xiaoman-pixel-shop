# 小满像素铺 · 14 天补货挑战

**[线上路演](https://oo8053264-hash.github.io/xiaoman-pixel-shop/)** · **[网页实战公开链凭证](https://oo8053264-hash.github.io/xiaoman-pixel-shop/chain/)** · [奖励机制演示](https://oo8053264-hash.github.io/xiaoman-pixel-shop/pitch/#rewards)

仓库包含本机可玩的中文原型，以及用于 GitHub Pages 的 `/docs` 静态路演与公开链上凭证。Pages 不运行游戏后端；完整试玩以 Python 标准库实现，无需安装依赖，默认仅监听 `127.0.0.1`。本地普通训练不读取钱包、不连接RPC；三货架可另选SN707测试网实战，使用原电脑的专用测试席位。没有真实奖励、商家或支付接入。发布范围和重建方式见 [PUBLISHING.md](PUBLISHING.md)。

首页是原创 160×96 Canvas 像素经营游戏，以整数倍 nearest-neighbor 放大。开局可选三个商品挑战，在库决定货架包装与货箱，已保存订单决定配送车货物与到货计划；点击两个对象可查准确状态。真实到货驱动车与货箱移动，成交驱动顾客离开及货架减少，缺货显示空货架与顾客反馈，约 2.2 秒且不阻塞下一步。包装图标为分组示意，件数以清晰数字为准。支持系统及页内减少动态效果设置。玩家先提交订单，再看每日真实结算小票，继续下一天；营业手账、历史销量、排名、保存进度和数据规则在次级视图。

玩家扮演 Miner：领取补货任务、逐日提交订货决策；后台 Validator 按既定规则复算并排名，无需人类 Validator 账号。普通训练只展示本地排名；SN707实战可在完赛后点击“复算并上链”，由服务器检查资格并签名权重。公开仓库不包含本机测试私有材料，新的克隆不能凭公开代码使用原测试钱包。完赛报告包含库存复算等式和95%判定举例。

## 可玩的 Mining 三角色引导

原网址点击「三角色闯关」：Owner 选已有 SKU 并发布不可修改的任务快照 → Miner 以 `local-miner-*` 本地身份加入，真实保存14天下单 → Validator 点击复算 SQLite 原订单，逐日核对库存、到货、需求、售出、缺货和成本 → 仅合格身份按逆成本归一化为本地相对权重 → 等待3秒本地模拟周期 → 查看100学习积分池的示意分配。无合格方案时权重及积分全部为0；有合格零成本方案时仅零成本者平分。普通挑战和旧排名继续可用。

任务记录保存在新增 `guide_tasks` / `guide_progress` 表，锁定原场景哈希与 `replenishment-v1` 规则；训练完赛信息、权重、积分与任务/该局报告关联，可刷新和恢复。权重规则是本原型的示例，不是 Yuma；积分不代表真实币值、协议奖励或最终奖励比例。真实采用 Yuma 的网络里，具备资格的 Validator 提交权重，多 Validator 判断按网络共识聚合后影响激励。

入口代码 `mining_guide.py`、`public/guide.js`；`python tests/mining_guide_validation.py` 使用升级前数据库副本进行47项 HTTP/边界验证，`python scripts/verify_guide_evidence.py` 只读验证正式8765实玩凭证与存档。指南验收、关键操作截图及复现命令见 [evidence/mining-guide/REPORT.md](evidence/mining-guide/REPORT.md)。

## 三货架进阶经营赛

### 直接在网页上链（SN707公共测试网）

打开 **http://127.0.0.1:8765/shelf?network=sn707**，或开局选择「SN707 测试网上链」。实时查询固定测试链genesis、SN707所有权、已注册UID/hotkey；本局固定使用平台测试席位UID1，同场景稳供策略实际回放对照绑定UID2，均不是用户自己的钱包。普通本地局仍使用本地身份，历史与榜单保留。

完成14天后点击「复算并上链」：浏览器只提交runId；服务器核对同源、浏览器所有权和完赛状态，读取原始存档独立复算。逐款95%合格后，按逆成本归一化给这两个实际候选分配权重，由专用Validator hotkey签标准SetWeights；不上传订单、商品明细、签名凭据或额外remark。低于门槛不提交全零，不显示发币。

同一局持久化一次提交任务，刷新/重试复用，已有签名意图或交易哈希只走canonical区块按精确哈希恢复，不盲目重发。写入按Validator串行，跨进程独占锁，重新检查网络、Owner、UID、permit、nonce、限速、提交模式和未决日志；commit-reveal开启时本实现明确拒绝明文提交，不修改子网参数。需要前一轮实验释放写入窗口后才允许签名；等待期间继续保存游戏和排队状态。

结果显示已复算、排队、广播、最终确认、同块读回和区块浏览器链接。测试Alpha单独只读查询席位总额与最近排放记录，明确总额含历史，不作为本局奖励或真实价值。DPAPI密钥仍在项目外，仅复用既有专用测试身份，不接触用户钱包。代码：`shelf_chain.py`、`chain/shelf-live.mjs`、`scripts/verify_chain_run.py`、`public/shelf-chain.js`；验收与本局交易见 [evidence/web-sn707/REPORT.md](evidence/web-sn707/REPORT.md)。

访问 **http://127.0.0.1:8765/shelf**，或在原首页点击「三货架」，引导末尾也可进入。晨间直接点击像素货架，查看批次与剩余保质期、在库和在途；为三款商品分别填数量并选择普通2天或次日加急，预览资金、共享仓位和配送运力后一次提交整单。开门用真实结算事件播放送货、搬箱、顾客、成交、缺货和损耗，随时跳过或减少动态；打烊看账单与翌日到货，再进入下一天。14天后Validator独立复算，逐款≥95%才按完整成本排名，并可查看本地权重与学习积分步骤。

复用原三个匿名SKU窗口按D1–14对齐，是模拟联赛组合，非真实同时段观测；保质期、回款、运力与费用均是游戏参数。先进先卖，草莓3 / 牛奶5 / 番茄3天（到货当日算第1天，到期当天营业后剩余损耗），共享600仓位，普通240件/日、加急160件/日。周转预算1800先扣630初始采购；销售4/件回款只供周转，不抵扣排名成本；其他持有、缺货、损耗及期末费计成本。经典数据和新联赛表独立，旧会话Cookie与进阶`shelf_run` Cookie分别保存。

`python tests/shelf_validation.py` 在升级前数据库副本验证128项；`python scripts/verify_shelf_evidence.py` 对正式8765的完整实玩、动画、权重与存档做52项只读复核。`python scripts/replay_shelf_report.py <完整JSON凭证>` 可离线复算。正式玩家采用稳供建议逐日确认，三款均100%履约、总成本6404.72，验收时第2名；稳供方案损耗较高，仍可探索低成本策略。完整规则、基线、关键截图与限制见 [evidence/three-shelf/REPORT.md](evidence/three-shelf/REPORT.md)。

## 启动

在此文件夹运行 `python server.py --port 8765`，访问 <http://127.0.0.1:8765>。

Windows 隐藏窗口启动：`powershell -ExecutionPolicy Bypass -File scripts/start.ps1`。服务日志在 `server.log`、`server-error.log`；数据与进度保存在 `data/game.sqlite3`，刷新继续当前商品，换商品开新局保留旧局，从「保存进度」可恢复。本机 HttpOnly Cookie 保存席位与浏览器入口，清除 Cookie 会失去这些入口，但成绩仍在榜单。

## 网站内的区块链内容

### 六模块路演与奖励计算

访问 **http://127.0.0.1:8765/pitch**，原首页、三货架首屏及链上证据页均有「路演模式」入口。按六模块演示：业务问题与交付商品、激励与奖励、贡献I/O、Validator评估与防作弊、商业市场、可点击的系统架构。支持全屏、左右键/数字键翻页、每页讲稿及 `/pitch?print=1` 全文打印稿。

**http://127.0.0.1:8765/pitch#rewards** 可调整0–10000学习积分预算、选择同场景真实候选，现场计算门槛→逆成本分数→权重→整数积分；“赢家通吃”仅作未采用的方案对比。默认1000分，SN707实际Miner UID1/2得到658/342，94.29%履约的真实基线为0；三货架本场景玩家及稳供基线各500，未达逐款门槛的日均策略为0。全部不合格不强行分配；零成本与整数余数有明示处理。

`pitch_mechanism.py` 读取现存存档独立重放；不接收客户端成绩，不写数据库或链，不改旧榜单。`GET /api/pitch/facts` 仅返回公开汇总、初始状态和已知7天历史，`POST /api/pitch/calculate` 只接受同窗口候选ID及演示设置。业务收费、生产保密评测、多Validator竞赛、超时/算力预算和争议流程均标为待验证方案；学习积分不是TAO、alpha、Yuma或真实奖励比例，未提供奖励到账证据。

验收：`python tests/pitch_validation.py`，`node tests/pitch_browser.cjs`；后者使用独立临时Edge配置和真实鼠标/触屏输入，不创建游戏记录。报告、桌面/手机截图及实际生成的PDF见 [evidence/pitch-roadshow/REPORT.md](evidence/pitch-roadshow/REPORT.md)。

**http://127.0.0.1:8765/network** 是已集成的 Bittensor 补货子网页。首页及三货架首屏展示 Bittensor/本地训练身份，导航「链上707」和五步链路可直接进入；结算同时标明该局是否提交链上。可点击 Owner、Miner、Validator、权重、网络激励，查看已归档 SN707 公共测试网的真实身份、注册交易、保存订单的业务评分、最终确认交易、u16提交与同块读回，并下载网页使用的公开摘要。

该页面只读取 `evidence/chain/funded-rollout-receipt.json` 与 `weights-readback.json` 两份公开归档，使用原 `server.replay` 重新核对两名Miner的评分；不读取私钥、不连接RPC、不执行交易。仅投影公共身份和汇总数据，不向未完成玩家发送归档里的逐日需求、订单、签名材料或资金账目。SN707历史实验与当前浏览器的本地经典/三货架局分别展示，新局不会自动上链；未提供网络奖励到账凭证，学习积分不是链上奖励。

校验 `python tests/network_website_validation.py`（26项），浏览器入口与五步交互 `node tests/network_website_browser.cjs`。说明、截图与公开摘要见 [evidence/network-website/REPORT.md](evidence/network-website/REPORT.md)。

## 数据归属与处理

来源：[Dingdong-Inc/FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)，Dingdong-Inc（2025），[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，train 划分。

`data/source-pages.json` 保存 Hugging Face Rows API 原始页面内容、请求 URL 和源响应 SHA-256。下载前 1,800 行，按原始行序选出第一个符合条件的 21 天连续窗口：同一门店和商品、每日 `stock_hour6_22_cnt=0`，且 `hours_stock_status[6:22]` 全为 0。该标准仅代表 06:00–22:00 营业时段无缺货标记，不要求夜间有货。没有补齐缺日，没有生成销量。

选中门店 0、匿名商品 411：2024-03-30 至 2024-04-05 为 7 天已知历史，2024-04-06 至 2024-04-19 为 14 天挑战。`data/scenario.json` 保留原始行号、字段、小时标记和游戏单位。原始 `sale_amount` 已由发布方全局归一化，本原型使用 `ROUND_HALF_UP(sale_amount × 100)` 转为整数游戏件数，**不能视作实际原始件数**。有货日实测销量仅作需求代理，不声称恢复全部潜在需求。

新增商品使用同一官方 Rows API 的公开原始数据，缓存至 `data/source-pages-extra.json`，合计筛选前 6,300 行。`python scripts/build_scenarios.py` 可从缓存重建新场景；保持原 `scenario.json` 原样，按原始行序选择不同 SKU 的 21 天连续有货窗口。另要求均值范围与最大日量适合本地玩法，此筛选不改变销量转换。

| 场景 | 门店 / 匿名 SKU | 7 天历史 | 14 天挑战 | 游戏昵称（品类未知） |
| --- | --- | --- | --- | --- |
| fresh-01（保留原版） | 0 / 411 | 2024-03-30—04-05 | 2024-04-06—04-19 | 小满草莓 |
| fresh-02 | 0 / 783 | 2024-03-28—04-03 | 2024-04-04—04-17 | 晨光牛奶 |
| fresh-03 | 0 / 439 | 2024-05-28—06-03 | 2024-06-04—06-17 | 元气番茄 |

**所有商品名和像素形象仅为游戏昵称，不能认定原数据的实际品类。** 三个场景均使用 `ROUND_HALF_UP(sale_amount × 100)`，各文件保留原始行号、原值、营业小时缺货标记、日期、来源和许可。新局锁定场景 ID 和轨迹哈希；不同商品的基线、玩家排名和报告分别计算。

原场景复现：`python scripts/fetch_data.py` 使用已下载页面；加 `--refresh` 从公开源重新获取。完整需求与源文件不经静态 HTTP 暴露。接口仅返回已揭晓需求；完成某商品后解锁该商品报告，切换商品不会丢失旧报告权限。公开源本身可被查阅，所以本地原型不承诺公开竞赛级保密或防作弊。

## 模拟规则与 Validator

所有库存与成本是模拟参数：初始在库为历史 7 日日均向上取整 ×3（至少 20，三个场景分别 57 / 180 / 78）、在途 0、提前期 2 天、日订货上限 500、仓容 2,000。每日先提交非负整数订单，旧订单开盘到货，然后揭晓需求并销售；第 d 天的订单在 d+2 天到货。缺货直接损失，无延期交付；简化模型不计保质期及退货。开盘在库和已承诺在途预占仓容合计不能超过 2,000，避免产生无法入库的旧订单。

成本：初始与新增采购 ¥2/件、每笔正量订单 ¥3、日末持有 ¥0.12/件、缺货 ¥8/件。最后一天结算后，剩余在库 **及所有在途** 均收 ¥1/件期末处置费，期末未到订单仍计采购与下单费。无期末回售抵扣。

服务端以 SQLite 保存的顺序下单记录和同一固定轨迹重新计算，客户端不能提交需求、分数或成本。先检查完整 14 天、有序、整数和上限、仓容、提前期、库存守恒，再检查件数履约率 `销量/需求 ≥95%`（整数交叉乘法，避免浮点边界）。只有合格成绩按总成本升序排名，平手按完赛时间、ID 排序；不合格成绩单列但无名次。

两种实际运行的基线与玩家使用完全相同条件：固定日均策略取开局 7 天均值向上取整；四日库存策略每次取当时已知最近 7 天均值向上取整 ×4，再减在库和在途。两者最后两天不再下单。基线不读取未来需求作决策。

完成后可从榜单查看成本构成、逐日重放、原始行号、转换数值、轨迹 SHA-256，并下载完整 JSON 凭证。`python scripts/replay_report.py <凭证.json>` 可独立复核导出的报告。

## 验证与证据

`python tests/api_validation.py` 在临时目录启动独立服务和独立数据库，结束后清理，不污染交付榜单。检查非法量、重复提交、需求隐藏、持久化、提前期、库存与成本守恒、仓容、95% 边界、合格和不合格排名；结果保存于 `evidence/api-validation.json`。

`python tests/scenario_validation.py` 在升级前数据库副本验证迁移、旧报告兼容、不同 SKU 原始行与转换、场景锁定、跨场景提交拒绝、排名隔离、保存恢复及离线复算，共 204 项。真实像素版浏览器试玩、新商品凭证、动画帧与桌面/手机截图见 [evidence/pixel-upgrade/REPORT.md](evidence/pixel-upgrade/REPORT.md)。旧验证记录保留在 `evidence/VERIFICATION.md`，测试链制品原样保留。

首次升级旧 SQLite 自动使用 SQLite backup API 创建安全备份，再增加场景列、浏览器保存入口和报告解锁表；按原哈希映射场景，未知历史哈希拒绝静默迁移。迁移前人工快照在 `data/backups/pixel-upgrade-20261213-135925/`，本机迁移备份在 `data/backups/game-before-scenarios-20261213-141537-346912.sqlite3`，原 6 局、84 笔订单保留。兼容不带 `scenarioId` 的旧 `/api/start`、`/api/order`、`replay()` 与报告 URL。
