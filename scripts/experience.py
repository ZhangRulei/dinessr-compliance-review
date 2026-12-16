"""Summarize local rejections without turning account feedback into policy."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,re,hashlib
from platforms import SOURCE,ALIASES,ALL,filename,excerpt
ROOT=Path(__file__).resolve().parents[1]
MAP=json.loads((ROOT/'references/history-map.json').read_text(encoding='utf8'))
TOPICS=MAP['topics']
DETAIL={
'QN01':[
('QC01',r'前后.{0,15}(?:对比|变化)|(?:同一|揭膜|摘[下面]).{0,64}对比|对比.{0,12}(?:效果|画面|场景)|从.{0,15}瑕疵.{0,25}光滑'),
('QC04',r'年龄|年轻.{0,6}岁|显年轻|逆龄|减龄|像.{0,4}姐妹|\d+岁.{0,16}\d+岁'),
('QC07',r'(?:补|填|增加|促进|长出|生成|流失|再生|补充).{0,10}胶原|胶原.{0,6}(?:再生|流失|生成|补充)'),
('QC08',r'医美|水光针|医院|美容院|医生|打针|热玛吉|拉皮|医疗|手术'),
('QC03',r'起效时间|见效|用量|使用(?:的)?(?:时[间长]|次数|频率|周期)|维持时间|具体.{0,4}(?:时间|次数)|快速起效|速度|(?:一|两|三|七|十|半|\d+)(?:个)?(?:天|周|月|分钟|秒钟?|小时|瓶|次|片|晚|盒)|一(?:抹|喷|敷|擦|涂).{0,7}(?:就|白|紧致|亮|淡)|多用.{0,6}效果'),
('QC05',r'祛斑|淡斑|黑色素|美白|变白|肤色|特化|特证|特殊功效|普通化妆品.{0,22}白'),
('QC06',r'不可逆|彻底|根除|祛皱|除皱|消除|不再长|去皱|去除.{0,6}纹'),
('QC09',r'绝对|永久|保证|人人|谁用谁|任何人|永远|都有效|一定会|百分百'),
('QC02',r'第一[人视]|亲身|用完|使用后|使用产品后|具体变化|肌肤状态|皮肤状态|可识别|自身.{0,10}效果|使用效果|用后|用了|看我|前后|越用|受益人')],
'QN02':[('QC18',r'拉踩|贬低|赌誓|发誓|诋毁'),('QC17',r'悲情|卖惨|博取同情|弱势|煽动|虚构人设|情感营销')],
'QN03':[('QC12',r'演示|洗牙|牙结石|牙病|出血|修复|牙龈|牙周|牙贴片|医美|去结石|前后对比|假牙|牙模'),
('QC10',r'(?:[零一两二三四五六七八九十\d]+|几)(?:天|次|分钟|个?度|个?色?阶)|用量|次数|具体时间|立刻|一刷|刷一次|刷一[下次]|速度|见效|快速|即白|白得|白的.{0,3}快|白.{0,3}度|色阶'),
('QC13',r'气味|口气|口臭|老公|亲你|清新|异味'),
('QC11',r'白|去渍|污渍|去黄|牙黄|牙渍|色素|黄牙')]}
def clean(v):
    return re.sub(r'<img\b[^>]*>','',v,flags=re.I).strip()
def unpack(row,which):
    key,display=('原始原因','拒审原因') if which=='reason' else ('原始建议','审核建议')
    raw=row.get(key,'').strip()
    a=json.loads(raw) if raw else []
    if not isinstance(a,list) or any(not isinstance(v,str) for v in a):raise ValueError('原因字段格式异常')
    a=[clean(z) for z in a if clean(z)]
    if not a and row.get(display,'').strip():a=[clean(row[display])]
    return a
def classify(ch,t):
    head,_,detail=t.partition(' (')
    cats=MAP['templates'].get(ch,{}).get(head,['OTHER'])
    if ch=='千川' and detail:
        k=cats[0]
        if k=='QN02' and '赌誓' in detail and '拉踩' in detail and '悲情' in detail:return cats
        if k=='QC30' and ('活动' in detail or '最后一次' in detail):return ['QC21']
        if k in DETAIL:
            # 优先按平台对触发点的描述归类，避免把引文中的产品名当成实际违规。
            tail=re.split('[”」]',detail)[-1].strip(' ，,。()')
            if k=='QN01':
                if re.search('前后.{0,14}对比|同一.{0,32}对比|对比效果',detail):return ['QC01']
                if re.search('美白.{0,15}(?:资质|范围|备案)|特化功效|超出备案|美白效果|皮肤本身变白',tail):return ['QC05']
                if re.search('年龄对比|夸大年龄|年轻.{0,6}岁',tail):return ['QC04']
                if re.search('不可逆',tail):return ['QC06']
                if re.search('绝对化|排他性',tail):return ['QC09']
            if k=='QN03' and re.search('牙结石|牙病|牙龈|洗牙|牙周',detail):return ['QC12']
            for code,pat in DETAIL[k]:
                if re.search(pat,tail):return [code]
            if k=='QN01':detail=re.sub(r'黛莱[皙晳].{0,20}?(?:精华水|面贴膜|面膜|套组|精华乳|精华蜜|精华霜|眼霜|防晒蜜)','',detail)
            for code,pat in DETAIL[k]:
                if re.search(pat,detail):return [code]
    return cats
def digest(source=SOURCE):
    return hashlib.sha256(source.read_bytes()).hexdigest()
def analysis(channels=ALL,*,video=None,term=None,title=None,vid=None,version=None,limit=5,source=SOURCE,summary=False):
    if not source.is_file():return {'说明':'原表缺失，不能据此判定无风险'}
    total=Counter();by=defaultdict(list)
    with source.open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f)
        if not {'查询平台','拒审原因','审核建议','视频名称','视频ID','版本'}.issubset(rd.fieldnames):raise ValueError('字段不完整')
        for n,r in enumerate(rd,2):
            ch=ALIASES.get(r['查询平台'].strip().lower())
            if ch not in channels:continue
            total[ch]+=1
            a=r['视频ID'].strip();b=r['版本'].strip() or '未知';nm=r['视频名称'].strip()
            if video and filename(nm)!=filename(video):continue
            if title and filename(title) not in filename(nm):continue
            if vid and a!=vid.strip():continue
            if version and b!=version.strip():continue
            why=unpack(r,'reason');tips=unpack(r,'tip')
            if term:
                why=[x for x in why if term.casefold() in x.casefold()]
                tips=[x for x in tips if term.casefold() in x.casefold()]
                if not (why or tips):continue
            by[ch].append((n,a or f'无ID-{n}',b,nm,why,tips))
    result={}
    for ch in channels:
        if not total[ch]:
            result[ch]={'说明':'无该平台历史样本，不能推断无风险'};continue
        details=defaultdict(dict);allkeys=set();items=0;onlytips=0;blank=0;ids=set();versions=set();tipsseen=set()
        for n,a,b,nm,why,tips in by[ch]:
            ids.add(a);versions.add((a,b))
            if not why:
                onlytips+=bool(tips);blank+=not tips
            for tip in tips:tipsseen.add((a,b,tip))
            for t in why:
                items+=1;allkeys.add((a,b,t))
                for k in classify(ch,t):
                    key=(a,b)
                    g=details[k].setdefault(key,[set(),set(),nm])
                    g[0].add(n);g[1].add(t)
        cards=[]
        for k,m in details.items():
            info=TOPICS.get(k,{'title':'新反馈待归类','when':'暂无对应分类','action':'查原文','see':[]})
            ranked=sorted(m.items(),key=lambda it:((k.startswith('QN'))==any(' (' in s for s in it[1][1]),min(it[1][0])))
            examples=[]
            for (a,b),(ns,rs,nm) in ranked[:(1 if summary else min(5,max(1,limit)))]:
                # Always quote the first cited row, not the template of an unrelated group.
                examples.append({'版本':b,'CSV行':sorted(ns)[:5],'合并记录':len(ns),'原文种数':len(rs)})
                if not summary and (video or title or vid):examples[-1].update({'视频名':nm,'视频ID':a})
            rowset=set().union(*(z[0] for z in m.values()))
            cards.append({'编号':k,'问题':info['title'],'怎么改':info['action'],'视频数':len({a for a,b in m}),'视频版本数':len(m),'记录数':len(rowset),'例':examples})
        cards.sort(key=lambda x:(x['编号'].startswith(('QN','AN','OTHER')),-x['视频数'],-x['视频版本数'],x['编号']))
        data={'总记录':total[ch],'匹配记录':len(by[ch]),'视频ID数':len(ids),'视频版本数':len(versions),'拆分原因':items,'去重原因':len(allkeys),'无原因仅建议':onlytips,'无原因无建议':blank,'去重建议项':len(tipsseen),'主题数':len(cards),'同版本同主题去重':sum(len(v) for v in details.values()),'历史经验':cards if summary else cards[:max(1,limit)]}
        idx={e['CSV行'][0]:[] for c in data['历史经验'] for e in c['例']}
        for c in data['历史经验']:
            for e in c['例']:idx[e['CSV行'][0]].append((e,c['编号']))
        for n,a,b,nm,why,tips in by[ch]:
            for e,k in idx.get(n,[]):
                tt=next(t for t in why if k in classify(ch,t))
                e['原反馈摘录']=excerpt(tt.partition(' (')[2].removesuffix(')') or tt,term or '')
            if not summary and tips and '另列建议示例' not in data:data['另列建议示例']=[n,excerpt(tips[0],term or '')]
        result[ch]=data
    return {'源表':source.name,'按平台':result,'提示':'同平台、视频ID、版本和净原因去重，再按问题合并。主题可重叠，通用话术和相似案例不能当作当前片的违规事实。'}
def build():
    obj=analysis(summary=True)
    obj['sha256']=digest()
    if any(c['编号']=='OTHER' for d in obj['按平台'].values() for c in d.get('历史经验',[])):
        raise ValueError('有未归类的反馈，先复核 history-map.json 后再更新经验库')
    p=ROOT/'references/experience.json'
    temp=p.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
    temp.replace(p)
    for c,d in obj['按平台'].items():
        print(c,{k:v for k,v in d.items() if k!='历史经验'})
        print(' '.join(x['编号']+':'+str(x['视频数']) for x in d.get('历史经验',[])))
def lessons(channels,term='',limit=8):
    obj=json.loads((ROOT/'references/experience.json').read_text('utf8'))
    out={'来源':obj['源表'],'状态':'源表未变' if SOURCE.is_file() and digest()==obj['sha256'] else '源表改变或不可用，仅作历史快照','平台':{}}
    for c in channels:
        info=obj['按平台'][c];matches=[]
        if '历史经验' not in info:out['平台'][c]=info;continue
        for r in info['历史经验']:
            code=r['编号'];t=TOPICS.get(code,{})
            content=' '.join([code,r['问题'],t.get('when',''),r['怎么改'],r['例'][0]['原反馈摘录']]).casefold()
            if code in ('AD01','AD02','AD03','AD04'):content+=' 风险提示语 警示语'
            if code=='QC01':content+=' 揭膜 前后对比 变脸'
            if code=='QC15':content+=' 人设 授权 研发人'
            if code=='AD06':content+=' UI ui'
            if term and term.casefold() not in content:continue
            matches.append({**r,'重点检查':t.get('when',''),'对照案例':t.get('see',[])})
        out['平台'][c]={'符合主题数':len(matches),'经验':matches[:max(1,limit)]}
    return out
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--refresh']:build()
    else:raise SystemExit('仅 --refresh 可重建经验摘要')

