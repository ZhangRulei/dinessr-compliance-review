"""Read-only evidence preparation. No inferred claims, topic boundaries or risk scores."""
from pathlib import Path
import csv, unicodedata, re
from platforms import ALIASES, SOURCE
from expressions import entries_of

def read_track(path):
    p=Path(path)
    if not p.is_file() or p.suffix.lower() not in {'.srt','.vtt','.txt','.md'}:
        raise ValueError('只支持本地字幕或文本文件')
    return p.read_text(encoding='utf-8-sig')

def timeline(text, visual=''):
    # Preserve separate voices/tracks, including lines with no keyword hit.
    rows=[]
    for role,raw in [('口播或原文',text),('画面记录',visual)]:
        for at,line,t in entries_of(raw):
            rows.append((t,role,at,line))
    if not rows:
        raise ValueError('缺少可读台词或画面记录')
    if all(t is not None for t,_,_,_ in rows):
        rows.sort(key=lambda r:r[0])
    return [dict(位置=at,来源=role,内容=line) for _,role,at,line in rows]

def key(text):
    return re.sub(r'[\s,，。！？、“”]+','',unicodedata.normalize('NFKC',text).casefold())

def related(channels,terms,limit=3,source=SOURCE):
    """Recall distinct reason excerpts for reviewer-selected paraphrases, one scan per batch."""
    from experience import unpack
    if not source.is_file():return {'说明':'本地反馈不可用。继续独立复核原片。'}
    words={key(t):t for t in terms if key(t)}
    if not words:raise ValueError('需要至少一个有意义的检索词')
    pool={ch:{} for ch in channels}
    with source.open(encoding='utf-8-sig',newline='') as f:
        for row_id,row in enumerate(csv.DictReader(f),2):
            channel=ALIASES.get(row['查询平台'].strip().lower())
            if channel not in pool:continue
            for n,raw in enumerate(unpack(row,'reason'),1):
                # Remove broad notices preceding the actual evidence.
                reason=raw.partition(' (')[2].rstrip(')') or raw
                reason=re.sub(r'https?://\S+','[链接略]',reason)
                normalized=key(reason)
                hits=[val for term,val in words.items() if term in normalized]
                if not hits or normalized in pool[channel]:continue
                pool[channel][normalized]={'出处':f'{row_id}#{n}','检索词':hits,'历史反馈':reason}
    result={}
    for channel,records in pool.items():
        count={w:0 for w in words.values()}
        selected=[]
        # More overlapping wording improves retrieval only. Include rare terms as well.
        for rec in sorted(records.values(),key=lambda r:-len(r['检索词'])):
            if not any(count[w]<max(1,limit) for w in rec['检索词']):continue
            selected.append(rec)
            for w in rec['检索词']:count[w]+=1
        result[channel]=selected
    return result
