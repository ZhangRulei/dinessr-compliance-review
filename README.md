# 黛莱皙内容审核 Skill

面向巨量千川、腾讯广告 ADQ 和快手磁力金牛的视频、文案与直播话术预审。沿用原版五步流程。**v1.1.0 会在读入素材时自动匹配单品、核对注册备案功效，并在出报告前检查是否漏掉内容。** 历史驳回只用于复核，单靠历史记录不要求改片。

[下载最新正式版](https://github.com/ZhangRulei/dinessr-compliance-review/releases/latest) · [实际审核指令](SKILL.md) · [商品核对方法](references/claim-audit.md) · [历史经验与原文](references/qianchuan-lessons.md)

## 审核顺序及材料

~~~mermaid
flowchart TD
    A["1. 确定投放平台与场景"] --> B["2. 看完整原片，合读口播、字幕、花字和演示"]
    B --> C{"是否明示或暗示成品功效？"}
    C -->|有| D["按编号、名称和简称定位单品，逐项核对公示"]
    P[("01 单品清单 · 107 条记录")] --> D
    D --> E["保留有依据、范围疑点和待核项"]
    C -->|无| F["记录排除原因"]
    E --> G["3. 扫词库，核白名单，回看未命中段"]
    F --> G
    G -->|发现新主张| D
    G --> H["4. 对照指定平台规则，先独立初判"]
    Q["02 千川规则原文或 ADQ、金牛对应依据"] --> H
    H --> I["复核整段推介，回查同平台相似表达"]
    J["03 历史卡审、台词摘录和去重经验"] --> I
    I --> K{"输入每行和每条功效线索都已复核？"}
    K -->|遗漏| B
    K -->|已覆盖| L["5. 输出单品功效对照、必改、疑似、历史提醒和待核项"]
~~~

**商品信息什么时候用**　每次运行 check.py 都加载内置快照。输入台词、字幕或画面记录时自动找出功效线索并逐项比对。未识别的俗称、画面演示、跨句暗示由审核助手结合原片补入复核单，再由程序查证。脚本不直接理解视频，也不自动判定违规。

**案例**　“胶原乳有抗皱功效”会查到苏G妆网备字2025004782，公示包括保湿、抗皱、紧致。“七天保证抚平皱纹”仍需按千川 Q05 审核见效承诺。若只说“胶原水”，两款候选都支持保湿，只有一款公示舒缓。此时仅舒缓的归属待核。名称差异本身不报错。

## 安装包里有哪些资料

| 数据 | 随包提供 | 何时使用 |
| --- | --- | --- |
| [单品清单](references/index.json) | products 含 107 条编号记录，含品名、注册备案号、类别、公示范围、来源和原表行号 | 逐项核对明确及暗示功效。91 条普通公示、2 条特殊化妆品摘要、9 条标签样稿、3 条仅核注册类别、2 条同名牙膏待核。证据不完整时明确说明 |
| [千川规则原文](references/index.json) | rules 含 Q01–Q58 原文选编和出处 | 根据本片问题查适用条款和例外 |
| [平台依据](references/platforms.md) | 千川 Q、腾讯 T1–T7、磁力金牛 K1–K4 的查阅指引 | 按渠道与版位分别审核，不跨平台套用 |
| [早期历史卡审](references/index.json) | cases 含 18 个案例，feedback 含 233 组去重反馈 | 千川初判后复核 |
| [台词及相似表达](references/expressions.json) | 千川 57 条可追溯引文，归为 27 组。ADQ 另有 6 组归纳提示 | 比对语义、前后镜头和关键条件，不依赖视频文件名 |
| [历史经验](references/experience.json) 与 [千川案例](references/qianchuan-lessons.md) | 千川和 ADQ 去重统计，千川 17 组经验、39 条反馈引文及用户补充 | 查漏与排除误判。磁力金牛暂无品牌历史记录 |
| [词库](data/word-library.json) 与 [白名单](references/whitelist.md) | 关键词、别名、正常语境 | 扫描后回到整片核实，未命中也要逐段看 |

**公开范围**　仓库和安装包包含上述本地快照、规则资料及历史摘录。原始 Excel、Word、驳回 CSV、待审视频、语音模型、复核单、密钥和本机配置均不随包发布。普通审核无需原始文件。扩展检索完整驳回记录、核验历史引文或重建索引才需要相应原件。数据来源和更新方法见 [sources.md](references/sources.md)。

## 安装和使用

1. 下载正式发布页中的品牌 ZIP，解压后将 dinessr-compliance-review 文件夹放入 Codex 的 skills 目录。使用 Python 3.10 或更高版本。
2. 新建对话，附上素材并输入 `$dinessr-compliance-review 只审千川，给我单品备案功效对照、原句、时间点和判断。`
3. 成片处理需要本机 FFmpeg、FFprobe。语音转写可用本地 Whisper 和已校验权重，或提供字幕。画面文字由助手查看原片后记录。未取得的素材要标注缺口。

日常由审核助手完成初查和逐行复核。以下命令可在 Skill 根目录验证本地功能。

~~~powershell
python -B -X utf8 scripts/check.py --offline --platform 千川 --text "胶原乳主打保湿和抗皱"
python -B -X utf8 scripts/check.py --offline --claims-only --text "胶原水可以保湿和舒缓"
python -B -X utf8 scripts/check.py --offline --platform 千川 --section Q05
python -B -X utf8 scripts/check.py --offline --platform 千川 --lessons E03
python -B -X utf8 scripts/verify_claim_audit.py
~~~

初查不会自动放行。最终用同一份素材和 --review 校验，遗漏行、遗漏线索和不匹配的复核单均返回非零退出码。指纹覆盖实际输入的时间线、线索与相关单品依据。未提交的画面无法自动检查。详见 [逐段复核示例](references/claim-audit.md)。

## 目录结构

~~~text
dinessr-compliance-review/
├── SKILL.md                         五步审核指令及报告要求
├── VERSION                          品牌版版本号
├── agents/openai.yaml               Skill 名称与默认提示
├── data/word-library.json           通用词库
├── references/
│   ├── index.json                   单品 products、千川 rules、历史 cases 和 feedback
│   ├── claim-audit.md               自动核对及逐段复核单
│   ├── brand.md                     功效、语境、价格与历史判定边界
│   ├── sources.md                   数据来源、原件及更新方法
│   ├── video.md                     音视频取证与时间码
│   ├── platforms.md                 千川、ADQ、金牛分平台依据
│   ├── expressions.json             历史台词与相似表达
│   ├── experience.json              同平台去重统计
│   ├── history-map.json             历史主题与模板
│   ├── lessons.json                 千川经验与引文
│   ├── qianchuan-lessons.md         历史经验可读版
│   ├── context-cases.md             语境复核用例
│   ├── legislation.md               通用法规核对清单
│   ├── scenario-matrix.md           投放场景
│   ├── platform-rules.md            发布规范
│   ├── paid-ad-rules.md             付费投放规范
│   ├── douplus-rules.md             DOU+ 专项
│   ├── ai-labeling-rules.md         AI 标识
│   ├── ecommerce-evidence.md        电商活动和证据
│   ├── banned-words.md              词库查阅版
│   ├── whitelist.md                 正常语境与例外
│   ├── flow-prediction.md           可选的流量分析参考
│   └── provenance.md                上游来源与品牌改造
├── scripts/
│   ├── check.py                     统一查询入口
│   ├── claim_audit.py               自动匹配、逐项查证和漏项检查
│   ├── check_version.py             检查正式版本
│   ├── media.py                     本地抽帧与语音处理
│   ├── review_context.py            多轨时间线与原始反馈检索
│   ├── build.py                     从 01、02、03 原件重建索引
│   ├── platforms.py                 平台和来源选择
│   ├── expressions.py               历史台词匹配
│   ├── experience.py                历史去重与归纳
│   ├── lessons.py                   千川经验检索
│   ├── scan_banned_words.py         词库扫描
│   ├── wordlib.py                   词库维护
│   └── verify_*.py                  功效、语境、历史、价格与版本测试
└── tools/                           声明提取、交易比对、视频分析与本地证据检索
~~~

## 更新与来源

每批审核通过 GitHub CLI 检查一次正式版标签。有新版只提示，不自动安装，也不自动同步飞书、药监网、平台规则或审核后台。可设置 DINESSR_OFFLINE=1 离线运行。使用本地原件时将 DINESSR_SOURCE_DIR 指向原件目录。发布新版需要同时更新 VERSION 和 GitHub 正式发布标签，普通提交不会触发新版提示。

基于 [fujjx973-eng/content-compliance-review](https://github.com/fujjx973-eng/content-compliance-review/tree/b67f84c81be8ee3a8a56c85f87ce9c3058308ad6) 的五步审核流程、场景矩阵、词库和工具改造，保留原作者的 MIT 许可声明、[修改记录及来源](references/provenance.md)。上游涵盖场景识别、法律底线、违禁词筛查、平台规则和分级报告。品牌版额外核对单品功效及同平台历史经验。仅用于预审参考，不保证平台通过。

## 许可与致谢

MIT License。

本技能融合了以下开源项目的规则与工具能力（保留 MIT 许可与来源标注）：

- **[traffic-compass](https://github.com/code-wahaha/traffic-compass)** (MIT) — 白名单防误杀机制、AI 双标注与资质红线、流量表现预测模型
- **[self-media-compliance-review](https://github.com/JuneYaooo/self-media-compliance-review)** (MIT) — 电商三一致与功效证据规则、千川低质素材自查、视频证据链、4 个工具脚本

引用外部规则时以各平台官方最新公告为准。本工具为流程性合规参考，不构成法律意见。
