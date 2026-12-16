"""Retrieve brand history by what the new ad actually says. No severity decisions."""
from pathlib import Path
import re,json,unicodedata
CARDS=json.loads((Path(__file__).resolve().parents[1]/'references/expressions.json').read_text('utf8'))
# These limits apply to the historical evidence alone, not to independent rule findings.
HISTORY_USE = {
    '栏目': '历史风险提醒（由剪辑自行判断）',
    '条件': '本片没有独立的明确或疑似风险，但同平台驳回与语境相符。仅有共同关键词则省略',
    '计入必改': False, '阻止提审': False, '需要确认': False,
    '处理': '可保留原片，不影响提审。同一问题已定为必改或疑似时，仅附历史出处，不重复列项',
}

def norm(t):
    return re.sub(r'[^\u4e00-\u9fffa-z0-9%]','',unicodedata.normalize('NFKC',t).casefold())
def entries_of(text):
    """Retain original subtitle timing and line numbers; never stitch across an arbitrary scene gap."""
    entries=[];stamp='';start=None
    raw=text.splitlines()
    is_caption='-->' in text
    for n,s in enumerate(raw,1):
        s=s.strip()
        if not s or s=='WEBVTT':continue
        if '-->' in s:
            stamp=s.split('-->')[0].strip();parts=stamp.replace(',','.').split(':')
            try:start=sum(float(v)*60**j for j,v in enumerate(reversed(parts)))
            except ValueError:start=None
            continue
        if s.isdigit() and is_caption and (n==1 or not raw[n-2].strip()):continue
        s=re.sub(r'</?(?:i|b|u|c|v|font)(?:[. ][^>]*)?>', '',s) if '<' in s else s
        if not norm(s):continue
        entries.append((stamp or f'第{n}行',s,start))
    return entries

def neighbors(entries,start,end):
    # Surrounding lines belong to the review view only, never to the match.
    def side(index,step):
        result=[]
        anchor=entries[index][2]
        for j in range(index+step,index+4*step,step):
            if not 0<=j<len(entries):break
            at,txt,t=entries[j]
            prev=entries[j-step][2]
            if t is not None and prev is not None and not 0<=(t-prev)*step<=6:break
            if t is not None and anchor is not None and abs(t-anchor)>10:break
            result.append({'位置':at,'文本':txt})
        return result if step==1 else result[::-1]
    return {'前文':side(start,-1),'后文':side(end,1)}

def segments(text):
    entries=entries_of(text)
    for i,(at,txt,tm) in enumerate(entries):
        yield at,txt,None,i
        if i+1<len(entries):
            at2,nxt,tm2=entries[i+1]
            if tm is None or tm2 is None or 0<=tm2-tm<=6:
                yield at+'至'+at2,txt+' '+nxt,len(norm(txt)),i
# Locate use/result language independently of any historical phrase or risk rating.
_USE_RESULT = re.compile(
    r'(?P<use>(?:用|敷|涂|抹|擦|喷)(?:完|了|过)|使用后)'
    r'(?P<link>.{0,10}?)(?P<result>(?:脸上?|皮肤|肌肤|肤色|肤质|面部)'
    r'(?:看起来|摸起来|感觉|变得|就|都|又|更|很|好|水|特别|明显|变|会){0,5}'
    r'(?:嫩又亮|嫩|亮|白|滑|润|紧致|紧实|细腻|水润|透亮|有光泽|有弹性))')
def use_results(text):
    cues=[]
    entries=entries_of(text)
    for at,txt,boundary,i in segments(text):
        s=norm(txt)
        for m in _USE_RESULT.finditer(s):
            if boundary is not None and not m.start()<boundary<m.end():continue
            if re.search(r'不能说|不代表|并非|不能保证|不要说|不是说|并没有|没有用|别说|不要相信',s[max(0,m.start()-8):m.start()+1]):continue
            if re.search(r'没|不|别|无关',m['link']):continue
            cues.append({**neighbors(entries,i,i+int(boundary is not None)),'位置':at,'当前原句':txt,'动作':m['use'],'结果描述':m['result'],
                         '核对':'跨句先核实指代和因果' if boundary is not None else '核对指代及对应功效，不自动认定承诺'})
    return cues

def _check(line,card,boundary):
    found=[]
    for e in card.get('examples',[]):
        for m in re.finditer(re.escape(norm(e['quote'])),line):found.append((m,'历史引文',e))
    for m in re.finditer(card['pattern'],line):found.append((m,'相似说法',None))
    for m,hit,e in found:
        if boundary is not None and not m.start()<boundary<m.end():continue
        prefix=line[max(m.start()-13,0):m.start()]
        context='先核否定或引用，不作正向承诺' if re.search(r'(不能说|别说|不要说|没有证据|不能保证|不能承诺|不代表|不要相信|不要承诺|别信|禁止|不是说|不能宣传|不要写|不要讲|别承诺|不能|并非).{0,5}$',prefix) else '结合前后句与画面复核'
        if card['code']=='L02' and m[0]=='反馈很快' and any(w in line for w in ['客服','售后','物流','快递','发货']):continue
        if card['code']=='L03':
            context+='。核清包装量、实际消耗与见效条件。需指出使用条件与起效的联系，不能从相邻句借用数字'
            if re.fullmatch(r'多(?:用|涂|抹|擦|敷|喷|刷)(?:一?点儿?|一些|些)?效果(?:会|能|就|要|才|会更|就会)*(?:更好|越好|更明显)?',m[0]):
                context+='。仅泛称效果，回看整段有无具体指向，无其他证据不要求改'
            if m[0]=='每晚涂一次就够了':context+='。只说日常频率不报'
        if card['code']=='L11':context+='。须有本片将年龄反差归因于产品的证据，亲属对白和使用习惯不报'
        if card['code']=='L14':context+='。区分单独使用、否定其他产品和明确宣称等效。仅说不用搭配不推断替代功效'
        if card['code']=='L23':context+='。无证明时列待核，不推断身份虚假'
        if boundary is not None:context+='。跨句仅供定位，核对指代、说话者和镜头关系'
        if card['code']=='L24':context='查清指质保、容量还是使用效果，勿直接判错'
        yield hit,e,context
def inspect(text,channels,*,only_claims=False):
    out={}
    entries=entries_of(text)
    units=list(segments(text))
    for channel in channels:
        if channel not in CARDS:
            out[channel]={'说明':'暂无该平台历史台词，按该平台规则独立审核'};continue
        results=[]
        for card in CARDS[channel]:
            if only_claims and card['code'] in ('L20','L21','L22','L23','L27','AD05','AD06','AD11'):continue
            positions={};src=None
            occupied=set()
            for at,txt,boundary,line_no in units:
                if line_no in occupied:continue
                for typ,e,context in _check(norm(txt),card,boundary):
                    if e is not None and src is None:src=e
                    occupied.add(line_no)
                    if boundary is not None:occupied.add(line_no+1)
                    if at not in positions:positions[at]={**neighbors(entries,line_no,line_no+int(boundary is not None)),'位置':at,'当前原句':txt,'类型':typ if channel=='千川' else '按反馈类型复核','复查':context}
                    break
            if not positions:continue
            record={'编号':card['code'],'表达':card['title'],'出现位置':list(positions.values()),'判断边界':card['why'],'用途':'仅供回查，先用本片证据确认适用条件','仅有历史依据时':HISTORY_USE.copy()}
            if channel=='千川':
                if src is not None:
                    record['平台曾引用的片段']={'原文摘录':src['quote'],'媒介':src['media'],'位置':src['ref']}
                else:
                    record['同类索引（未匹配原话）']=[item['ref'] for item in card['examples']]
            else:record['ADQ历史原因（非台词）']={'平台提示':card['reason'],'CSV行':card['ref']}
            results.append(record)
        out[channel]=results
    return out

