"""Read-only source and contrast tests for historical examples."""
from pathlib import Path
from platforms import SOURCE
from experience import unpack
from expressions import inspect,CARDS
import json,csv,re
p=Path(__file__).resolve().parents[1]/'references'
old={k:x['text'] for x in json.loads((p/'index.json').read_text(encoding='utf8'))['feedback'] for k in x['rows']}
examples=[(c,e) for c in CARDS['千川'] for e in c['examples']]
rows={int(e['ref'].split('#')[0]) for _,e in examples if not e['ref'].startswith('N')}|{e['ref'] for e in CARDS['ADQ']}
with SOURCE.open(encoding='utf-8-sig',newline='') as f:
 selected={i:r for i,r in enumerate(csv.DictReader(f),2) if i in rows}
for c,e in examples:
    k,i=e['ref'].split('#')
    if k.startswith('N'):reason=old[k+'（'+i+'）']
    else:
        r=selected[int(k)];assert r['查询平台']=='巨量千川'
        reason=unpack(r,'reason')[int(i)-1]
    detail=reason.partition(' (')[2]
    groups=re.findall(r'广告[<【]?(?:音频|视频字幕|视频画面|视频|字幕|画面)(?:[、/和及与](?:音频|视频字幕|视频画面|视频|字幕|画面))*[>】]?中(?:存在|出现)[：:\s]*((?:(?:“[^”\n]{1,500}”|"[^"\n]{1,500}")[、，, ]*)+)',detail)
    assert any(e['quote'] in g for g in groups),e['ref']
    assert c['code'] in {h['编号'] for h in inspect(e['quote'],['千川'])['千川']}
for ch,cards in CARDS.items():
    for c in cards:
        if ch=='ADQ':
            row=selected[c['ref']];assert row['查询平台']=='腾讯ADQ' and c['reason'] in unpack(row,'reason')
        assert c['code'] in {r['编号'] for r in inspect(c['variant'],[ch])[ch]},c['code']
for t in ['我最喜欢这瓶按压泵，单手就能取。','我出差七天，行李里就带这瓶胶原水。','晚上按说明抹一次，别忘了盖好。','鼻翼容易斑驳，我会用粉扑轻轻按开。','这瓶主打紧致，想感受质地看手背。','会员券的使用范围写在活动页。','活动详情和领券门槛都在页面里。','客服反馈很快','7天无理由退货','我妈和我姐今天一起来了']:
    assert not any(inspect(t,['ADQ','千川']).values()),t
for t,code in [('你看我脸这么紧全靠它','L25'),('不用天天抹，一回就能让细纹消下去','L03'),('我没说它能提拉，你看我敷完下巴是不是收上去了？','L05'),('点下面箭头领券','AD05'),('屏幕弹出好友消息，点那个红点就能拿专属券','AD06')]:
    ch='ADQ' if code.startswith('AD') else '千川'
    assert code in [x['编号'] for x in inspect(t,[ch])[ch]],t
assert '否定' in inspect('不要说7天焕亮',['千川'])['千川'][0]['出现位置'][0]['复查']
assert len(inspect('有斑的淡斑，没斑的美白\n有斑可以淡斑，没斑可以美白',['千川'])['千川'])==1
# Contrast natural dialogue against an attributed appearance claim.
from expressions import use_results
family='人家都以为逛街的是我姐呢\n你打扮成这样，谁看得出来你是我妈？\n你记不记得之前我生你之后，那皮肤状态还能看吗？\n怎么不行，我就很爱敷。'
for text in (family, family.replace('\n',''), '妈妈和我出门大家都说像姐妹。','我和我妈逛街，大家以为她是我姐。'):
    assert not inspect(text,['千川'])['千川'] and not use_results(text),text
for text in ['用了这款面膜，别人都以为我是孩子的姐姐','她们以为我妈是我姐，全靠这款精华','用完脸又嫩又亮，别人看了还以为你是孩子的姐姐']:
    hits=inspect(text,['千川'])['千川']
    assert any(r['编号']=='L11' for r in hits),text
    assert all('平台曾引用的片段' not in r and '改法' not in r for r in hits)
assert use_results('用完脸又嫩又亮')[0]['结果描述']=='脸又嫩又亮'
assert not use_results('不能说用完脸又嫩又亮')
assert not use_results('我喜欢敷面膜\n我姐今天来吃饭')
assert not use_results('00:00:00,000 --> 00:00:01,000\n用完面膜\n\n00:00:20,000 --> 00:00:24,000\n脸又嫩又亮')
assert use_results('用完之后脸上润润的')
assert any(r['编号']=='L14' for r in inspect('不用用水不用精华不用用乳液不用用面霜',['千川'])['千川'])
assert inspect('整个人真的至少年轻五到十岁',['千川'])['千川'][0]['平台曾引用的片段']['位置']=='2097#1'
# A matched line remains separate from both surrounding lines.
demo='你家里的乳液是不是跟水一样\n这个是不用用水不用精华不用用乳液不用用面霜\n你知道这里面加了什么'
hit=next(h for h in inspect(demo,['千川'])['千川'] if h['编号']=='L14')
pos=hit['出现位置'][0]
assert [pos['前文'][0]['文本'],pos['当前原句'],pos['后文'][0]['文本']]==demo.splitlines()
assert '改法' not in hit and '平台曾引用的片段' not in hit
assert not inspect('胶原乳可以单独用，不需要和水搭配',['千川'])['千川']
assert any(h['编号']=='L14' for h in inspect('这一瓶效果抵得上整套水乳',['千川'])['千川'])
gap='00:00:01,000 --> 00:00:02,000\n前一个镜头\n\n00:00:30,000 --> 00:00:31,000\n用完脸又嫩又亮'
assert not use_results(gap)[0]['前文']
# Inventory and a subsequent vague statement may not be fused into a dosage.
inventory='我这一盒整整五包呢，你都快用完了'
vague='人家说多用点效果会更好'
assert not inspect(inventory,['千川'])['千川']
sample=inventory+'\n我再给你多囤几盒\n'+vague+'\n省得咱俩拍视频的时候人家说咱俩不在一个图层'
hint=next(h for h in inspect(sample,['千川'])['千川'] if h['编号']=='L03')
assert '平台曾引用的片段' not in hint and '改法' not in hint
pos=hint['出现位置'][0]
assert pos['当前原句']==vague and pos['前文'][0]['文本']==inventory
for line in ['敷三片就能淡斑','用一次就见效','敷三片\n就能淡斑']:
    assert any(h['编号']=='L03' for h in inspect(line,['千川'])['千川']),line
# A historical retrieval cannot escalate even an exact match or block submission.
for channel,cases in CARDS.items():
    for card in cases:
        for hint in inspect(card['variant'],[channel])[channel]:
            use=hint['仅有历史依据时']
            assert not any(use[k] for k in ('计入必改','阻止提审','需要确认'))
            assert '改法' not in hint
for phrase,source in [('不吹牛逼吹的','984#1'),('用完奶盖水的话会发现自己的小脸老嫩了','5132#1'),('再不买就不送这么多了','3307#1')]:
    hit=inspect(phrase,['千川'])['千川'][0]
    assert hit['平台曾引用的片段']['位置']==source
    assert hit['仅有历史依据时']['阻止提审'] is False
    assert not inspect(phrase,['ADQ'])['ADQ']
assert not inspect('不吹牛逼吹的',['千川'],only_claims=True)['千川']
print(len(examples),'source excerpts;',sum(map(len,CARDS.values())),'expression families verified')

