"""Offline behavior checks for the brand audit. No proprietary originals needed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from check import ALIASES, DB, claimcheck
from claim_audit import Catalog, automatic, finalize
from review_context import timeline

catalog = Catalog(DB['products'], ALIASES, claimcheck)


def audit(text):
    return automatic(timeline(text), catalog)


def cue(text):
    return audit(text)['逐项'][0]['比对'][0]


def run(*args, failure=False):
    cmd = [sys.executable, '-B', '-X', 'utf8', str(Path(__file__).with_name('check.py')), '--offline', *args]
    p = subprocess.run(cmd, capture_output=True, encoding='utf8')
    if failure:
        assert p.returncode == 2, (args, p.stderr)
        return p.stderr
    assert p.returncode == 0, (args, p.stderr)
    return json.loads(p.stdout)


for p in DB['products']:
    for term in (p['name'],p['number']):
        assert not audit(term)['逐项'], term
        rec = audit(term + '能保湿')
        assert p['number'] in rec['单品依据'] and len(rec['逐项']) == 1, term
        assert rec['单品依据'][p['number']]['source'] == p['source']

assert not audit('胶原乳可以单独用，不用水和精华')['逐项']
assert not audit('人家以为她是我姐，谁看得出你是我妈')['逐项']
assert not audit('这款美白面膜一盒五片，今天买二送一')['逐项']
assert '否定' in audit('胶原乳不能说美白')['逐项'][0]['语境']
assert len(audit('胶原乳用完脸又嫩又亮')['逐项']) == 2
assert '语义' in audit('胶原乳让下颌线更明显')['逐项'][0]
assert '限制' in cue('国妆特进字20240206能淡斑')['对照']
assert '限制' in cue('胶原乳可以美白')['对照']
assert '待核' in cue('木兰套可以紧致')['对照']
assert not cue('新款未知产品能抗皱')['逐个编号']
assert not cue('苏G妆网备字0000000000可以抗皱')['逐个编号']
assert '类别' in cue('国妆特字G20190514可以美白')['对照']
assert '待补证' in cue('国妆特字G20190514可以抗皱')['对照']
assert '待补证' in cue('国妆特字20247963可以抗皱')['对照']
assert '待补证' in cue('黛莱皙去渍美白牙膏可以美白')['对照']
assert '均有' in cue('胶原水保湿')['对照']
assert '差异' in cue('胶原水舒缓')['对照']
assert '差异' in cue('美白面膜抗皱')['对照']
assert len(cue('木兰粉气垫紧致')['逐个编号']) == 2
assert audit('胶原乳\n抗\n皱')['逐项'][0]['跨行起点'] == 2
assert audit('胶原乳\n可以保湿\n另一瓶能美白')['逐项'][1]['比对'][0]['查询'] == '另一瓶'
assert cue('能保湿\n这款是胶原乳')['查询'] == '胶原乳'
both = audit('胶原乳和蜂皇浆水都能舒缓')['逐项'][0]['比对']
assert len(both)==2 and '未逐字' in both[0]['对照'] and '对应项' in both[1]['对照']
multi = audit('胶原乳保湿、抗皱、紧致，蜂皇浆水舒缓')['逐项']
assert [c['比对'][0]['查询'] for c in multi] == ['胶原乳']*3+['蜂皇浆水']
for channel in ('千川', 'ADQ', '磁力金牛'):
    result = run('--platform',channel,'--text','胶原乳主打保湿和抗皱')
    assert result['功效初查']['线索数'] == 2
    assert '苏G妆网备字2025004782' in result['功效初查']['单品依据']
assert '历史' not in ''.join(run('--claims-only','--text','胶原乳有抗皱功效'))
assert run('--product','胶原乳','--claims','抗皱')['单品']['row'] == 67
assert run('--section','Q05')['条目'][0]['key']=='Q05'
assert [x['比对'][0]['查询'] for x in audit('胶原乳保湿蜂皇浆水舒缓')['逐项']]==['胶原乳','蜂皇浆水']

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    s, v, f = d/'voice.srt', d/'screen.vtt', d/'review.json'
    s.write_text('1\n00:00:01,000 --> 00:00:03,000\n胶原乳\n\n2\n00:00:03,000 --> 00:00:05,000\n只要99块多', encoding='utf8')
    v.write_text('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\n保湿抗皱\n\n00:00:06.000 --> 00:00:08.000\n轮廓箭头向上', encoding='utf8')
    args = ['--context-only','--file',str(s),'--visual-file',str(v)]
    out = run(*args)
    assert '历史' not in ''.join(out)
    a = out['功效初查']
    assert a['行数']==4 and a['线索数']==2 and '苏G妆网备字2025004782' in a['单品依据']
    assert a['逐项'][0]['来源']=='画面记录'
    actions = [{'行':[1,2], '线索':[1,2], '依据':'展示单品时字幕列出两项功效'},
               {'行':[3], '排除':'仅报价'},
               {'行':[4], '单品':'胶原乳', '功效':'改变脸型', '依据':'手势演示轮廓变化，复核产品指向'}]
    def submit(items, failure=False):
        f.write_text(json.dumps({'输入指纹':a['输入指纹'],'复核':items}),encoding='utf8')
        return run(*args,'--review',str(f), failure=failure)
    verified = submit(actions)['功效复核']
    assert verified['已覆盖行数']==4 and verified['已处理线索数']==2
    assert len(verified['逐项'])==3 and verified['需继续核实的项次']==[3]
    assert '遗漏' in submit(actions[:-1], True)
    assert '线索' in submit([dict(actions[0],线索=[1])]+actions[1:], True)
    assert '线索' in submit([dict(actions[0],功效='保湿')]+actions[1:], True)
    assert '线索' in submit([{'行':[1,2,3,4], '排除':'无宣称'}], True)
    assert '待核' in submit(actions[:2]+[dict(actions[2],单品='待核')])['功效复核']['状态']
    s.write_text(s.read_text(encoding='utf8').replace('胶原乳','蜂皇浆水'), encoding='utf8')
    assert '时间线' in submit(actions, True)
    v.write_text('',encoding='utf8')
    run(*args,failure=True)
print('All product audit checks passed:',len(DB['products']),'names and IDs, 3 channels, multiple tracks, exclusions, verification and missing evidence')
