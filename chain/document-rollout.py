"""Build public-only Markdown delivery from the independently verified receipt."""
import json,pathlib
root=pathlib.Path(__file__).resolve().parents[1];e=root/'evidence/chain'
r=json.loads((e/'funded-rollout-receipt.json').read_text())
assert r['status']=='public-testnet-finalized-and-independently-readback-confirmed'
a=r['accounting'];w=r['weights'];n=r['network'];app=r['sourceOfScores']
def tao(v):return f'{int(v)/1e9:.9f}'
lines=['# Bittensor 公共测试网实测完成报告','',f"2026-12-13 已实际完成专用子网 **{n['netuid']}** 创建、两名 Miner 注册、Validator permit、原场景真实签名评分、plaintext SetWeights、finalization 和同一 finalized 区块权重读回。",'',f"网络：`{n['endpoint']}`；genesis：`{n['genesis']}`；runtime spec {n['runtime']['specVersion']}。",'',f"[打开公共测试网区块浏览器]({r['inspectionLinks']['polkadotExplorer']}) · [查看测试链状态]({r['inspectionLinks']['chainState']})。在 Chain state 选择 `subtensorModule.weights(707,0)` 查看权重；`uids` 和 `validatorPermit` 查看 UID 与资格。",'','## 公共身份','',f"Coldkey：`{r['coldkey']}`。私有材料仍在项目外的 Windows 当前用户 DPAPI 保护存储，交付文件仅含公钥和公开交易。",'','| 角色 | UID | 公共 hotkey |','| --- | ---: | --- |']
for role,i in r['registered'].items():lines.append(f"| {role} | {i['uid']} | `{i['hotkey']}` |")
lines+=['',f"Validator permit 在 SetWeights finalized 区块读回为 **{r['validatorPermit']}**。Owner hotkey 随创建自动注册为 UID 0，无重复 burn 注册。",'','## 业务评分与链上权重','',f"真实签名 round：`{app['roundId']}`；原始 scenario hash：`{app['scenarioHash']}`。两名 Miner 各提交 14 笔订单；原始隐藏需求、补货规则及逆成本评分保持一致。签名逐一复验、独立成本核算和六类 401 拒绝等 **{app['audit']['passed']} 项应用审计通过**。",'','| Miner UID | 成本 | 履约率 | 原始评分归一化 | 提交 u16 | 读回 u16 | 读回归一化 |','| ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
stored=dict(w['readback']['rawU16']);norm={i['uid']:i['weight'] for i in w['readback']['normalized']}
for m in app['miners']:lines.append(f"| {m['uid']} | {m['cost']:.2f} | {m['fillRate']:.0%} | {m['normalizedWeight']:.15f} | {m['relativeU16Weight']} | {stored[m['uid']]} | {norm[m['uid']]:.15f} |")
lines+=['',f"SetWeights：`{w['transactionHash']}`；finalized 区块 **{w['finalizedBlock']}**；区块哈希 `{w['finalizedHash']}`。独立连接再次从该 canonical finalized 区块读取的 UID/u16 与提交相同。u16 相对最大值缩放，归一化时除以总和；量化会造成小幅误差。",'',"本专用子网默认开启 commit-reveal，已使用 runtime 明确允许 subnet owner 的 `adminUtils.sudoSetCommitRevealWeightsEnabled(707,false)` 切换为 plaintext 并在其 finalized 块读回 false。实际提交为 `subtensorModule.setWeights`，没有提交待 reveal 的 commitment。",'','## 交易凭证','', '| 操作 | finalized 区块 | 交易哈希 |','| --- | ---: | --- |']
for t in r['transactions']:lines.append(f"| {t['label']} | {t['finalizedBlock']} | `{t['txHash']}` |")
lines+=['','## 测试资金实际用量','',f"初始 coldkey 为 1000 测试 TAO；SetWeights finalized 块 coldkey 余额 **{tao(a['finalColdFreeRao'])}**，Validator 自由余额 **{tao(a['finalValidatorFreeRao'])}**。",'',f"- 本集成实际支出合计 **{tao(a['integrationSpentExcludingStakeAndInternalFundingRao'])} 测试 TAO**：创建 escrow {tao(a['creationEscrowRao'])}，注册 burn/recycle {tao(a['registrationRecycledOrBurnedRao'])}，交易手续费 {tao(a['integrationTransactionFeesRao'])}。",f"- 另行投入 stake **{tao(a['stakeAddedTaoRao'])} 测试 TAO**；这是买入 alpha 的 TAO 输入，实际获得 {tao(a["stakeAlphaAddedRao"])} alpha；输入内含协议费用 {a["stakeProtocolFeeIncludedInInputRao"]} rao，未重复加计，实际 StakeAdded 事件见完整回执。",f"- coldkey 转给专用 Validator 的内部自由余额 **{tao(a['internalValidatorFundingRao'])} 测试 TAO**，不是外部花费。",f"- 事项 16 独立授权转账 **{tao(a['separateOwnerTransferRao'])} 测试 TAO**，其手续费 **{tao(a['separateOwnerTransferFeeRao'])} 测试 TAO**；不计入事项 14 集成成本。",'',"注册动态报价随链变动，第二名 Miner 的 live burn 超出原 1 测试 TAO 本地上限，执行前将该链专用上限限定为 1.5 测试 TAO；没有增加身份数或使用真实 TAO。每名 Miner 的实际费用另见 `registration-payments.json`。",'','## 恢复与限制','',"RPC 曾在 finalized 回调后返回更旧的 finalized head，并在 activation 后遗漏 inclusion/finality subscription；已按精确交易哈希扫描 canonical finalized 区块恢复同一笔交易，没有重复创建、激活或转账。适配器保留 pinned genesis 和自有 subnet owner 双重校验，拒绝在 unresolved journal 下继续签名；后续写入同时支持订阅与 finalized 扫描，stake 恢复检查已归档回执。",'',"首次 SetWeights 被 transaction pool 以 custom error 6（RateLimitExceeded）拒绝，原因是注册初始 lastUpdate 后需满足 100 块间隔；已确认 nonce=0、无 pending、无 stored weights 后等到窗口开放再提交，拒绝记录保存在自包含回执 rejectedAttempts。本次无未解决的 runtime、permit、immunity 或 commitment 阻塞。此为专用两 Miner 公共测试网演示，不代表主网运行；本任务没有修改或重启 8765 服务，也没有写入其游戏数据库。",'',"完整自包含公开回执：[`funded-rollout-receipt.json`](funded-rollout-receipt.json)，包含网络、身份、评分来源与审计、每笔交易事件、finalized 块、提交与读回权重、资金账目和空的剩余约束列表。签名原始数据库保留在受保护的项目外路径；旧的缺币阶段报告见 [`REPORT-before-funding.md`](REPORT-before-funding.md)。",'',"官方依据：[SetWeights runtime 源码](https://github.com/RaoFoundation/subtensor/blob/main/pallets/subtensor/src/subnets/weights.rs)、[Commit Reveal](https://guides.learnbittensor.org/concepts/commit-reveal)、[Transfer](https://www.bittensor.com/docs/tx/transfer)。"]
(e/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
(root/'chain/README.md').write_text('''# 小满补给站：Bittensor 公共测试链实验

2026-12-13 已实际完成公共测试网子网 707 创建、Validator UID 0、Miner UID 1/2 注册、permit、真实 signed HTTP 评分、plaintext SetWeights finalization 及同块独立权重读回。完整结果、资金支出和交易哈希见 [实测报告](../evidence/chain/REPORT.md) 与 [自包含回执](../evidence/chain/funded-rollout-receipt.json)。此前缺币阶段的说明已归档到 evidence/chain/README-before-funding.md。

只允许固定 `wss://test.finney.opentensor.ai:443` 与 genesis `0x8f9cf856bf558a14440e75569c9e58594757048d7b3a84b5d25f6bd978263105`。所有 subnet 写入先检查本任务 creation receipt、链上 coldkey owner 与 owner hotkey。四个专用 Sr25519 身份的私有材料仍在项目外 Windows 当前用户 DPAPI 存储，不读取用户钱包。

签名 Validator 在 127.0.0.1:8877，SQLite 在项目外 `%LOCALAPPDATA%/OrcaReplenishmentTestnet/task-b57298-application.sqlite3`；原 8765 游戏服务和数据库不参与实验写入。原场景 hash 与评分保持一致。原生 Python Bittensor SDK 缺 Windows wheel，实际链适配器采用固定的 Polkadot JS API，HTTP 采用官方 v11 btauth/1 格式并由 Python 原生 Sr25519 验签。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-chain-lab.ps1
node chain/chain.mjs probe
node chain/miners.mjs
.chain-env/Scripts/python.exe tests/chain_validation.py
node chain/transactions.mjs registry
```

生命周期顺序为 `create`、`register`、`activate`、`prepare-validator`、`node chain/funded-ops.mjs plaintext`、`weights`。本次已经执行完成；不要为重看结果重复写入。新的 miners round 会更新 application-round.json，不会自动写链。创建成本上限 1.05 测试 TAO，单个 neuron burn 上限 1.5 测试 TAO，Validator 内部资金 0.02 测试 TAO，stake 输入 0.1 测试 TAO；每次写入仍重新报价和检查余额。

链默认开启 commit-reveal，本次使用合法的 subnet owner admin call 关闭后提交 plaintext SetWeights；没有提交未 reveal 的 commitment。runtime 允许 owner hotkey 按官方规则设权重；本次实际 finalized permit 也为 true。权重相对最大值编码到 u16，读回同时保存原始 u16 与总和归一化值。

`latest-transaction.json` 如为 unresolved，拒绝继续写入；先按精确哈希查看 finalized 区块和事件。适配器同时等待订阅和扫描 finalized 区块，应对公共 RPC 订阅丢失；post-write 读取不退回比已确认 receipt 更旧的 head。`node chain/funded-ops.mjs inspect` 保存只读恢复信息，`reconcile` 只恢复已在 canonical finalized 块中确认成功的原交易，不重发。`archive.mjs` 独立复核固定 finalized 块、UID、permit、权重和资金账目，`document-rollout.py` 由回执生成报告。

事项 16 的 100 测试 TAO 独立授权转账已完成，凭证在 transfer100.json；`transfer100` 命令见已有意图或回执即拒绝再次执行。
''',encoding='utf-8')
print('Public chain REPORT.md and chain/README.md generated from finalized receipt.')
