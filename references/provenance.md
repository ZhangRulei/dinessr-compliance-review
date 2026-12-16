# 黛莱皙品牌版来源

基于 [fujjx973-eng/content-compliance-review](https://github.com/fujjx973-eng/content-compliance-review/tree/b67f84c81be8ee3a8a56c85f87ce9c3058308ad6) 的本地修改版。原仓库快照 ZIP 的 SHA-256 为 c31f90d7b85f48f75a5ecaa115cb62cd08ee01c22530638ee8850b6945d08d56。README 和 SKILL.md 保留原作者的 MIT 声明和上游致谢。公开版包含已授权的品牌快照和历史引文，不打包本地原件。第三方资料不等于当前官方条款。

原版 19 个文件均保留。本地有改动的原文件为 references/ai-labeling-rules.md、references/ecommerce-evidence.md、references/paid-ad-rules.md、references/scenario-matrix.md、SKILL.md、tools/compare_product_link.py。原版词库、扫描脚本、词库工具及主张提取器按固定快照保留。商品比对器不再审核名称、外观或 SKU，交易条件独立保留，只有显式选择千川才启用其特有检查。品牌层只补充单品证据和同平台驳回经验，不做独立处罚或流量预测。

更新时先审查新版本和代码差异，再把上述局部改动移植至对应步骤。品牌资料见 brand.md、sources.md、platforms.md 及 index.json。脚本 check.py 和 platforms.py 查本地资料，build.py 显式更新数据。media.py 保留已有离线音视频取证方式。README 是原版项目说明，实际行为以品牌版 SKILL.md 为准。

历史层以 expressions.json 的反馈引文与相似表达为主，experience.json 仅用于补查主题，原始导出只读。没有修改原版扫描脚本。

## 黛莱皙版发布与检查

正式发布源为 [ZhangRulei/dinessr-compliance-review](https://github.com/ZhangRulei/dinessr-compliance-review/releases/latest)，仓库与发布包公开可读。每个新任务用 check_version.py --fresh 主动读取一次最新正式版，版本与 VERSION 采用 v主版本.次版本.修订号。预发布、草稿、普通分支提交不触发升级提醒。品牌版的发布和第三方仓库独立。

check.py 也会检查，10 分钟内复用同批成功结果，失败时缓存 60 秒。只用 gh 已有凭据发起只读查询，不接收代码或执行发布说明。无权限、未安装 gh 或网络异常时允许本地审核。可用 --offline 跳过 check.py 联网，或为任务设置 DINESSR_OFFLINE=1。维护时先验证版本和代码差异，再备份并按用户授权更新。本机 .local 和 private 目录不参与发布。
