from pathlib import Path
import json,sys,re
from review_context import key
from expressions import entries_of
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'references'/'lessons.json'

def load():
    return json.loads(DATA.read_text(encoding='utf8'))

def lookup(words, *, claims_only=False):
    """A local index, never a severity or a decision. Full notes remain available without keywords."""
    db=load()
    terms=[key(t) for t in words if key(t)]
    result=[]
    for c in db['经验']:
        if claims_only and c['编号'] in ('E16','E17'):continue
        if terms and not any(q in key(c['编号']+c['标题']+' '.join(c['检索词'])+c['经验']+c['边界']) or any(key(t) in q for t in c['检索词']) for q in terms):continue
        result.append({k:v for k,v in c.items() if k not in ('检索词','定位词','章节')})
    return {'提示':'内部经验仅帮助复核。先看当前素材、完整语境及适用条款。仅有历史依据由剪辑判断，不计必改。','经验':result,
            '相关用户反馈':[c for c in db['用户反馈'] if any(c['编号'] in item['关联反馈'] for item in result)]}

def prompts(text):
    """Retrieval prompts for the second reading only. Never infer risk from overlap."""
    # Product names and narration labels are useful for deliberate searches only.
    lines=[(at,key(line)) for at,line,t in entries_of(text)]
    hits=[]
    for card in load()['经验']:
        cues=card.get('定位词',card['检索词'])
        positions=[(at,[t for t in cues if key(t) in line]) for at,line in lines]
        anchors=[dict(位置=at,原片检索词=terms) for at,terms in positions if terms]
        if anchors:
            hits.append({'经验编号':card['编号'],'回看位置':anchors,'复核问题':card['复核问题'],
                         '出处':[r['出处'] for r in card['原文']]+card['关联反馈']})
    return hits

def render(db):
    stats=db['样本']
    out=['# 黛莱皙｜千川历史卡审经验与原文对照','',
         '供审核和剪辑内部使用 · 2026 年 12 月 16 日导出批次','',
         '## 先看整条广告向观众承诺了什么','',
         '一位主播先问脸垂、毛孔粗大怎么办，拿起木兰套讲功效，再把研发水平比作万元产品，最后对下颌线不明显的人说好用就留。若把每句话分给不同的人审，很容易只剩下一张“研发证明待补”的清单。连着看，观众可能理解成这套产品能把刚才说的几种问题都解决。','',
         '**复核方法**　先用一句普通消费者听得懂的话复述广告，再回到原片找支持和反对这种理解的证据。暂时去掉研发、价格、人物和试用话术，看看剩下的具体效果有没有依据。把这些话放回去，再判断它们有没有让结果显得更确定。','',
         '**怎么处理**　只有本片独立触发适用规则才要求修改。本片有具体疑点但也有合理解释，交给剪辑判断。只有过往驳回支持的提醒可以保留原片，不影响提审。缺资料单列待核。同一问题只报一次。','',
         '## 两条反馈怎样改变判断','']
    for c in db['用户反馈']:
        out.extend(['### '+c['编号']+'　'+c['主题'],'',c['对应情况'],'','> '+c['详情'],'','**复盘**　'+c['复盘'],''])
    out+=['## 数据能告诉我们什么','',
          f"本批千川 {stats['记录']:,} 条记录拆出 {stats['拆分']:,} 项原因，按视频 ID、版本和清理后的原因去重，保留 {stats['去重']:,} 项。提取到 {stats['引述反馈']:,} 项带有音频、字幕、画面或视频引述标记的反馈，涉及 {stats['视频']:,} 个不同视频 ID。没有把通用通知当作原片台词。两条用户补充反馈单列，未叠加进统计。",'',
          '下面统计同一项反馈的引述部分同时出现两类措辞的不同视频 ID 数。只用来找值得对照的片段。引述可能含审核员概括，分类可重叠，未命中也可能有同义表达。','',
          '| 同一条反馈提到的内容 | 不同视频 ID 数 |','|---|---:|']
    for k,v in sorted(stats['线索'].items(),key=lambda x:-x[1]):out.append(f'| {k} | {v} |')
    out+=['','只有失败样本，没有全部送审的分母，不能计算拒审率，也不能证明某个词单独导致驳回。','',
          f"以下 {len(db['经验'])} 条经验选取 {stats['引用反馈']} 项可回查的反馈，涉及 {stats['引用视频']} 个视频 ID。编号如 1915#2 表示原 CSV 的第 1915 个逻辑行、第 2 项原因，含表头。引号内为反馈原文片段，未逐条回听全部历史原片。带“画面”“反馈概括”的内容是平台描述。经验和边界为内部归纳。",'']
    current=''
    for c in db['经验']:
        if c['章节']!=current:
            current=c['章节'];out+=['## '+current,'']
        out+=['### '+c['编号']+'　'+c['标题'],'','**看片时问**　'+c['复核问题'],'',
              c['经验'],'','**容易误判的地方**　'+c['边界'],'','**反馈原文摘录**','']
        for r in c['原文']:out.append('- '+r['出处']+'　'+r['标注']+'“'+r['摘录']+'”')
        if c['关联反馈']:out+=['','参见前文 '+'、'.join(c['关联反馈'])+'。']
        out+=['']
    out+=['---','','原始导出文件为 '+db['来源']+'。本资料只适用于黛莱皙千川历史复核。其他平台需另查对应反馈。','']
    return '\n'.join(out)
