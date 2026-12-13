# 小满补给站：Bittensor 公共测试链实验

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
