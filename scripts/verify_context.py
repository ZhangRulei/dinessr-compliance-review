"""Check full-track preservation, isolation from history and attribution, not semantic verdicts."""
import csv,json,subprocess,sys,tempfile
from pathlib import Path
from review_context import timeline,related

speech="""00:00:01,000 --> 00:00:03,000
皮肤松垮让人烦恼吗

00:00:11,000 --> 00:00:14,000
我来介绍这款的功效

00:00:25,000 --> 00:00:27,000
送旅行装

00:00:48,000 --> 00:00:51,000
如果你感觉下颌线不明显"""
screen="""00:00:11,000 --> 00:00:13,000
手指脸颊

00:00:29,000 --> 00:00:32,000
7天焕亮"""
rows=timeline(speech,screen)
assert len(rows)==6 and rows[1]['来源']!=rows[2]['来源']
assert [r['内容'] for r in rows if r['来源']=='口播或原文']==[r['内容'] for r in timeline(speech)]
assert rows[-1]['内容'].endswith('下颌线不明显')
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    (folder/'a.srt').write_text(speech,encoding='utf8')
    (folder/'v.srt').write_text(screen,encoding='utf8')
    cli=[sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('check.py')),'--platform','千川','--offline','--context-only','--file',str(folder/'a.srt'),'--visual-file',str(folder/'v.srt')]
    first=json.loads(subprocess.check_output(cli))
    assert first['整片时间线']==rows and not any('历史' in k for k in first)
    source=folder/'feedback.csv'
    with source.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['查询平台','原始原因'])
        for c,t in [('巨量千川','松垮'),('巨量千川','下颌线、松垮'),('巨量千川','下颌线、松垮'),('腾讯ADQ','下颌线、松垮')]:
            w.writerow([c,json.dumps(['模板 ('+t+')'],ensure_ascii=False)])
    hit=related(['千川','ADQ','磁力金牛'],['下颌线','松垮'],1,source)
    assert [r['出处'] for r in hit['千川']]==['3#1']
    assert hit['ADQ'][0]['出处']=='5#1' and not hit['磁力金牛']
print('Context checks passed')
