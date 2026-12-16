"""Verify every quote, deduplication, observed wording counts and human-readable guide."""
from pathlib import Path
import sys,json,csv,re,hashlib
from experience import SOURCE,unpack,ALIASES,digest
from lessons import load,lookup,render,DATA
def readrows():
 seen=set()
 with SOURCE.open(encoding='utf-8-sig',newline='') as f:
  for n,r in enumerate(csv.DictReader(f),2):
   if ALIASES.get(r['查询平台'].strip().lower())!='千川':continue
   vid=r['视频ID'].strip() or f'无ID-{n}'
   version=r['版本'].strip() or '未知'
   for j,reason in enumerate(unpack(r,'reason'),1):
    key=(vid,version,reason)
    if key in seen:continue
    seen.add(key)
    detail=reason.partition(' (')[2].strip().rstrip(')')
    yield f'{n}#{j}',vid,version,reason,detail
sets=[
("试用、赠送或退货 × 肤况或效果词",r"试用|试试看|你留|留下|多送|再送|再给|加送|用不好|不好用",r"肤色|脸黑|变白|斑点|眼袋|松垮|皱纹|细纹|毛孔|黑黄|暗沉|下垂|紧致|嫩滑"),
("研发、品质或价格词 × 肤况或效果词",r"研发|万元|一万块|大牌|高端|基础款|普通产品",r"亮|白|斑|皮肤|嫩|紧致|皱纹|饱满|下垂|下颌"),
("推荐或替代措辞 × 具体肤况",r"就用它|就买这|就去涂|一定要用|都要用|找对了|只有|别的产品|不用精华|全扔|都扔|全丢|都停",r"脸干|脸黑|斑点|皱纹|眼纹|松垮|法令纹|下颌线|毛孔|眼袋|黑黄|暗沉|变白|脸上有斑"),
("用后叙述 × 外观变化",r"用完|用了|抹完|涂完|敷完|用上|用过",r"白了|亮了|嫩了|紧了|细了|没了|不见了|光滑|好嫩|又嫩|提上去|淡了|小了|剥了壳|淡化了|消失"),
("时间或频次 × 护肤效果",r"[0-9一二三四五六七八九十几两半]+(?:天|晚|夜|周|分钟|小时|次)|一抹|一敷",r"焕亮|变白|白了|淡斑|抗皱|淡纹|去皱|细纹|紧致|变嫩|收紧|提亮|法令纹|毛孔|皱纹|黑眼圈")
]
def analyze(rows):
    measures=[(name,re.compile(a),re.compile(b)) for name,a,b in sets]
    filtered=set(); videos=set()
    totals={name:set() for name,_,_ in measures}
    for rid,vid,ver,raw,detail in rows:
        if not detail:continue
        # Only collect word spans explicitly attributed to audio, subtitles or video.
        text=' '.join(re.findall(r'广告[<【]?(?:音频|视频字幕|视频画面|视频|字幕|画面)(?:[、/和及与](?:音频|视频字幕|视频画面|视频|字幕|画面))*[>】]?中(?:存在|出现)[：:\s]*((?:(?:“[^”\n]{1,500}”|"[^"\n]{1,500}")[、，, ]*)+)',detail))
        if not text:continue
        filtered.add(rid);videos.add(vid)
        for name,a,b in measures:
            if a.search(text) and b.search(text):totals[name].add(vid)
    return len(filtered),len(videos),{k:len(v) for k,v in totals.items()}
def audit(cards):
    rows=list(readrows())
    cnt,vids,signals=analyze(rows)
    table={rid:(vid,detail) for rid,vid,_,_,detail in rows}
    refs=set();ids=set()
    for c in cards:
        one=set()
        for r in c['原文']:
            rid=r['出处']
            v,detail=table[rid]
            assert r['摘录'] in detail,(rid,r['摘录'],detail)
            refs.add(rid);ids.add(v);one.add(v)
        assert len(one)>=2,c['编号']
    total=split=0
    with SOURCE.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            if ALIASES.get(row['查询平台'].strip().lower())=='千川':
                total+=1
                split+=len(unpack(row,'reason'))
    return dict(记录=total,拆分=split,去重=len(rows),引述反馈=cnt,视频=vids,线索=signals,引用反馈=len(refs),引用视频=len(ids))
if __name__=='__main__':
    db=load()
    assert digest()==db['sha256'],'源文件已变更，勿沿用旧行号'
    assert audit(db['经验'])==db['样本']
    assert render(db)==DATA.with_name('qianchuan-lessons.md').read_text(encoding='utf8')
    assert len(set(r['详情'] for r in db['用户反馈']))==len(db['用户反馈'])
    for c in db['经验']:
        assert len([i for i in db['经验'] if c['编号']==i['编号']])==1
        assert lookup([c['编号']])['经验'][0]['编号']==c['编号']
    assert [h['编号'] for h in lookup(['试用','万元','下颌线'])['相关用户反馈']]==['U2']
    assert not lookup(['不相关的检索文本'])['经验']
    from lessons import prompts
    assert not prompts('这是木兰眼霜，展示一下包装。')
    combined=prompts('皮肤松垮，毛孔粗大。\n万元研发平级。\n下颌线不明显，给你试用。')
    assert {'E01','E02','E03'} <= {x['经验编号'] for x in combined}
    assert all('风险等级' not in x and x['回看位置'] for x in combined)
    print(len(db['经验']),db['样本'])
