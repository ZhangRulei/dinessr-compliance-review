# 黛莱皙内容审核 Skill

内部使用。支持巨量千川、腾讯广告 ADQ 和磁力金牛。沿用原版五步流程，增加单品功效证据和同平台历史经验。仅有历史风险时由剪辑判断，不能单独据此要求改片。

## 安装与使用

从 [正式发布](https://github.com/ZhangRulei/dinessr-compliance-review/releases/latest) 下载品牌版 ZIP，将其中的 dinessr-compliance-review 文件夹放入 Codex 的 skills 目录。打开新对话，用 $dinessr-compliance-review 指定审核素材和渠道。

本机需要 Python 3.10 及以上。通过 gh 登录有仓库读取权限的 GitHub 账号后，每个新审核任务会自动检查正式版，发现新版只提醒。离线使用可设置 DINESSR_OFFLINE=1。可手动运行以下命令测试。

~~~powershell
python -B -X utf8 scripts/check_version.py --fresh
python -B -X utf8 scripts/check.py --platform 千川 --text "我喜欢这款面霜的质地"
python -B -X utf8 scripts/check.py --platform 千川 --lessons E03
~~~

## 数据和发布范围

包含内部单品快照、历史反馈摘录和规则资料，请保持仓库私有。原始表格、原始视频、模型、密钥及本机配置不随包分发。基础审核直接使用内置快照。需要逐条回查完整历史或重建索引时，请通过 DINESSR_SOURCE_DIR 指定本机原件目录，详见 references/sources.md。成片处理需要 FFmpeg 和 FFprobe，语音转写另需本地 Whisper 及已校验权重。

发布新版本时更新 VERSION，在通过测试的提交上创建同名稳定版本 GitHub Release。普通提交不会触发新版提示。上游与定制版关系详见 references/provenance.md。

## 原版说明及致谢

以下为原项目的通用说明，品牌版以本仓库 SKILL.md 为准。

## 内容合规审核 (Content Compliance Review)

对营销文案、短视频脚本、直播话术、商品详情页、信息流广告等商业内容进行「法律红线 + 平台规则」双重合规审查，输出分级风险报告与逐条合规改写建议。

## 功能特性

- **五步审核工作流**：识别场景 → 法律底线 → 违禁词扫描 → 平台规则 → 分级风险报告
- **场景分级审核（S0-S5）**：投放场景六档矩阵（自然发布 / 内容加热 / 挂车带货 / 营销投放 / 千川引擎 / 直播加热），两级确认 + 自动识别信号表 + 兜底容错——第一层内容违禁全场景通用，第二层平台生态按场景差异化，杜绝"一刀切最严"
- **投放预审模块**：Dou+ 两层审核模型（内容违禁 + 平台生态）、内容加热 vs 营销投放通道边界、实战卡审案例库、第三方平台引流 / 品牌IP露出 / 营销推荐词 / 奖励诱导识别；付费投放平台规则（千川、巨量引擎、腾讯广告、小红书聚光、快手磁力金牛、B站花火）
- **结构化词库**：98 词条 / 678 检索项 / 27 类，三层分级（绝对违禁 / 高风险 / 边界），覆盖 13+ 平台公开规则及实战案例词条（第三方平台引流、营销推荐词、品牌IP露出、奖励诱导）
- **谐音变体识别**：每个词条支持别名/变体（如"绿泡泡""V我""全网zui低价"），扫描联动命中
- **白名单防误杀**：正常价格描述、非营销语境"最"、无导流意图的平台提及、非营销语境品牌IP提及等场景自动豁免，避免误杀正常表达
- **视频/直播检测**：.srt/.vtt 字幕自动剥离时间轴与标签后扫描，多行对白自动合并
- **专项规则**：AI 双标注与资质红线、电商三一致与功效证据等级 P0-P3、千川低质素材自查、流量表现预测（增值项）
- **词库持续更新**：`wordlib.py` 提供检索 / 新增 / 校验 / 统计，新词条自动记录更新日志

## 快速开始

```bash
# 全量扫描（直接传文本 / 文件 / stdin / 字幕文件均可）
python scripts/scan_banned_words.py <待审核文本或文件>

# 只扫某层级（absolute=绝对违禁 / high_risk=高风险 / boundary=边界类）
python scripts/scan_banned_words.py --layer absolute <文本>

# 检索某词条完整信息（来源平台、处罚后果、合规替换）
python scripts/wordlib.py search --word 全网最低价

# 新增词条并自动记录更新日志
python scripts/wordlib.py add <新词条.json>
python scripts/wordlib.py validate
```

> 所有脚本均为纯 Python 标准库实现，零第三方依赖（`tools/analyze_video.py` 可选依赖 ffmpeg）。

## 目录结构

```
content-compliance-review/
├── SKILL.md                       # 审核工作流主文档
├── data/
│   └── word-library.json          # 结构化词库（98 词条 / 678 检索项，唯一维护入口）
├── references/
│   ├── legislation.md             # 法规核心条款与检查清单
│   ├── platform-rules.md          # 六大平台运营规则与处罚阶梯
│   ├── banned-words.md            # 八大类违禁词表与合规替换话术
│   ├── whitelist.md               # 白名单防误杀判定
│   ├── ai-labeling-rules.md       # AI 双标注与资质红线
│   ├── ecommerce-evidence.md      # 电商三一致与功效证据等级
│   ├── flow-prediction.md         # 流量表现预测模型
│   ├── scenario-matrix.md         # 投放场景分级矩阵（S0-S5 差异基准）
│   ├── douplus-rules.md           # Dou+ 投放专项（两层审核 / 通道边界 / 实战案例）
│   └── paid-ad-rules.md           # 其他付费投放平台规则（千川/巨量引擎/腾讯/聚光等）
├── scripts/
│   ├── scan_banned_words.py       # 违禁词自动扫描
│   └── wordlib.py                 # 词库检索与维护
└── tools/
    ├── extract_claims.py          # 提取功效主张清单
    ├── compare_product_link.py    # 商品信息 vs 宣称比对
    ├── search_local_evidence.py   # 本地证据检索
    └── analyze_video.py           # 视频证据准备（需 ffmpeg）
```

## 审核示例

输入直播话术："这是我们家的王炸产品，全网最低价，最后一天了再不买就下架，加V信xxx领券"

输出要点：
- 命中：绝对化用语（王炸、全网最低价）、虚假逼单（最后一天、再不买就下架）、站外导流（加V信xxx）
- 平台风险：抖音口播 ASR 实时拦截（当场断播风险）；视频号价格类独禁词
- 改写建议："这是我们店里口碑很好的一款产品，活动期间价格有优惠，活动结束恢复日常售价。更多优惠可以点击直播间小黄车查看。"
- 结论：高风险，修改后发布

## 许可与致谢

MIT License。

本技能融合了以下开源项目的规则与工具能力（保留 MIT 许可与来源标注）：

- **[traffic-compass](https://github.com/code-wahaha/traffic-compass)** (MIT) — 白名单防误杀机制、AI 双标注与资质红线、流量表现预测模型
- **[self-media-compliance-review](https://github.com/JuneYaooo/self-media-compliance-review)** (MIT) — 电商三一致与功效证据规则、千川低质素材自查、视频证据链、4 个工具脚本

引用外部规则时以各平台官方最新公告为准。本工具为流程性合规参考，不构成法律意见。
