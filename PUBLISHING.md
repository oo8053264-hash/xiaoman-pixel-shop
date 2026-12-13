# GitHub Pages发布范围

已发布仓库：[oo8053264-hash/xiaoman-pixel-shop](https://github.com/oo8053264-hash/xiaoman-pixel-shop)，公开。GitHub Pages使用`main`分支的`/docs`目录。

线上网址：<https://oo8053264-hash.github.io/xiaoman-pixel-shop/>。2026-12-13已核实部署状态built，并在公网桌面与390px手机浏览器完成10项检查，奖励658/342/0、调预算、不合格零分、嵌套深链接、旧实验五步骤和最新网页链凭证均可用，无JavaScript异常。72组静态/服务端分配对照一致。账号通过Windows Git Credential Manager既有凭据及GitHub用户接口核验，无设备登录或新令牌要求。

## 线上与本机

- Pages：六模块中文路演、服务端已核验的匿名汇总快照、浏览器奖励分配演示、早期单品签名实验归档、网页三货架8650702真实交易的公开JSON。
- 本机8765：完整补货游戏、SQLite玩家历史、隐藏逐日需求、SN707平台席位实战、Validator密钥解锁与签名。
- 静态网页不会运行Python、签名、接收订单、领取奖励或读取本机玩家Cookie；本机游戏链接需要访问者在自己的电脑上启动服务。

## 不上传的文件

所有SQLite及备份、逐局订单和manifest、DPAPI私有材料、`.chain-env`、`node_modules`、运行日志、`.env`、本机写入授权窗口和浏览器会话均排除。`evidence/public`只包含经白名单投影的公开链资料和匿名业务汇总，不含真实玩家昵称、Cookie、原始签名或逐日订单。

原有`evidence/chain`和完整实玩目录不会上传；部分本机核验脚本依赖这些保留在原电脑的材料，在新克隆里不能重新执行私有实验。GitHub Pages只读取已发布快照，不把读取JSON表述成新的RPC或服务端回放。公开交易本身仍可在指定测试网区块浏览器独立查看。

## 重建与检查

```powershell
python scripts/build_pages.py --repo xiaoman-pixel-shop
python scripts/preview_pages.py --repo xiaoman-pixel-shop --port 8766
node tests/pages_browser.cjs
```

只有在原本机、已有完整证据且准备发布新版本时，才使用`--snapshot-local`重新生成经脱敏快照；常规重建直接使用`evidence/public`。`python scripts/verify_pages.py`需本机SQLite，用72组对照验证静态分配与原服务端规则一致；只读，不提交链交易。

## 数据来源及权利说明

真实公开数据来自Dingdong-Inc [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)，[CC BY4.0](https://creativecommons.org/licenses/by/4.0/)。匿名SKU411、783、439的日期、原始有货标记、源请求URL与转换说明见README；归一化销量×100、ROUND_HALF_UP换游戏件，商品昵称不是实际品类。

公开仓库保留真实源数据与转换代码以便复核，但这些源文件不复制到Pages的静态目录，未完成游戏也不通过API发出逐日未来需求。公开固定评测集可被查阅，不能当生产保密留出集。代码未另行声明许可证，数据许可不自动涵盖代码。

参考：[GitHub Pages仅支持静态网站](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)。本次按用户选择不部署公网游戏后端。
