"""Local evidence retrieval with optional release check. Output is a precheck, never automatic clearance."""
import sys, re, json, argparse, hashlib, unicodedata
from pathlib import Path
from collections import Counter
import platforms as pf
ROOT=Path(__file__).resolve().parents[1]
DB=json.loads((ROOT/'references/index.json').read_text('utf8'))
def norm(s):
    return re.sub(r'[\s·（）()【】#-]','',unicodedata.normalize('NFKC',s).lower()).removeprefix('dinessr').removeprefix('黛莱皙').removeprefix('黛莱晳')
ALIASES={'蜂皇浆水':'苏G妆网备字2024011863','蜂皇浆胶原水':'苏G妆网备字2024011863','胶原抗皱蜂皇浆精华水':'苏G妆网备字2024011863','贵妇胶原乳':'苏G妆网备字2025004782','胶原乳':'苏G妆网备字2025004782'}
def find(q):
    from claim_audit import SHORT, Catalog, key
    qn=norm(q)
    if not qn:return []
    exact=[p for p in DB['products'] if norm(p['number'])==qn]
    if exact:return exact
    if qn in ALIASES:return [p for p in DB['products'] if p['number']==ALIASES[qn]]
    if key(q) in SHORT:
        return Catalog(DB['products'],ALIASES,claimcheck).candidates(q)
    return sorted([p for p in DB['products'] if qn in norm(p['name'])],key=lambda p:len(p['name']))
def claimcheck(p,c):
    c=c.strip()
    if '仅具物理遮盖' in p['category'] and c in ('美白','祛斑','淡斑','皮肤变白','祛斑美白','根源美白','抑制黑色素'):
        return '限物理遮盖，不能支持皮肤本身变白或淡斑'
    if p['category']=='普通化妆品' and c in ('美白','祛斑','祛斑美白','防晒','淡斑','皮肤变白','防脱发','染发','烫发'):
        return '普通品不支持该特殊功效，客观即时妆效须另看语境'
    if p['source']=='牙膏同名待核':return '牙膏同名，实物尚待核实，不用同名记录放行'
    if p['claims']:
        terms=p['claims'].split('、')
        if c in terms or c in ('美白','祛斑') and '祛斑美白' in terms:
            return '公示有对应功效。仅核功效范围，表达、时效和量化承诺另审'
        return '公示没有逐字列出。先核语义，确属额外成品功效再删改'
    if p['number'].startswith('国妆特'):
        category=p['category']
        if c=='防晒' and '防晒类' in category or c in ('美白','祛斑','祛斑美白') and '祛斑美白类' in category:
            return '已确认注册类别，完整功效摘要待查，不推断具体效果或承诺'
        if c in ('SPF50+','PA+++','PA++++','浴后SPF32') and c in re.split(r'[,，()（） ]+',category):
            return '仅确认注册页所列指数，注意浴后条件'
    return '待补证。标签、商品名和原料不足以确认完整功效'
def assess(q,claims):
    hits=find(q)
    if not hits:return {'匹配':'未找到可核单品，不能据此判成违规或直接通过'}
    alias=norm(q) in ALIASES
    if len(hits)==1 and (alias or norm(q) in [norm(hits[0][k]) for k in ('name','number')]):
        prod=hits[0].copy()
        if not prod['claims'] and prod['note']=='已查到功效':prod['note']='原表有填写，只有标签线索，未取得完整摘要'
        return {'匹配':'简称候选，以素材上下文核实，不审核叫法' if alias else '单品记录',
            '单品':prod,'证据比对':{c:claimcheck(prod,c) for c in claims}}
    return {'提示':'候选不能直接定案。仅影响不同功效的歧义需补证，不报品名问题',
      '候选':[{'商品':p['name'],'编号':p['number'],'证据':p['source'],'公示':p['claims'],
      '逐项':{c:claimcheck(p,c) for c in claims}} for p in hits]}
def find_history(q):
    return [x for x in DB['feedback'] if (q in x['text'] or any(q==n or q==n.split('（')[0] for n in x['rows']))]
def freshness():
    result=[]
    for name,expected in DB['sources'].items():
        path=pf.SRC/Path(name).name
        if not path.is_file():result.append(path.name+' 源文件不在本机，使用内置快照')
        elif hashlib.sha256(path.read_bytes()).hexdigest()!=expected:result.append(path.name+' 已变化，先核对差异再给结论')
    return result
def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--product');ap.add_argument('--claims',nargs='+')
    ap.add_argument('--section',nargs='+');ap.add_argument('--history');ap.add_argument('--rule')
    ap.add_argument('--list',action='store_true');ap.add_argument('--limit',type=int,default=5)
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--text');group.add_argument('--file',type=Path)
    ap.add_argument('--platform',nargs='+',help='仅供筛选历史和证据，不替代 Step 1')
    ap.add_argument('--scene',choices=list(pf.SCENES))
    ap.add_argument('--placement',default='')
    ap.add_argument('--experience',nargs='?',const='',help='同平台去重经验，可选关键词或主题编号')
    ap.add_argument('--rejection',help='原始拒审原因或审核建议中的关键词')
    ap.add_argument('--video',help='仅按完整文件名匹配，可带扩展名，无需读取视频文件')
    ap.add_argument('--title',help='按视频标题片段筛选，属于相似线索')
    ap.add_argument('--video-id');ap.add_argument('--version')
    ap.add_argument('--claims-only',action='store_true')
    ap.add_argument('--spoken-price',help='已核原声的单条报价，保留整、多、不到等限定词')
    ap.add_argument('--screen-price',help='同一活动的画面金额')
    ap.add_argument('--actual-price',help='同条件实际到手金额')
    ap.add_argument('--price-cutoff',action='store_true',help='口播收尾不完整')
    ap.add_argument('--context-only',action='store_true',help='按原顺序查看整片，暂不加载历史检索结果和扫描提示')
    ap.add_argument('--visual-file',type=Path,help='功效初查和复核的另轨画面记录，优先使用带时间码的 SRT/VTT')
    ap.add_argument('--review',type=Path,help='出结论前校验整片逐行复核 JSON，并对每条实际宣称重新查单品')
    ap.add_argument('--related',nargs='+',help='复核语境后，批量检索同平台历史原因中的不同说法')
    ap.add_argument('--lessons',nargs='*',help='千川历史经验、边界与原文，按编号或主题查询，省略关键词则列全部')
    ap.add_argument('--offline',action='store_true',help='本次跳过联网版本检查')
    a=ap.parse_args()
    if not a.offline:
        from check_version import notice
        notice()
    try: channels=pf.route(a.platform)
    except KeyError as e:ap.error('本地历史仅覆盖三平台的指定范围 '+str(e))
    if a.claims and not a.product:ap.error('功效比对需要单品')
    has_input = a.text is not None or a.file is not None
    if a.claims_only and not (a.product or has_input):ap.error('仅功效查询需传单品或素材')
    source_lookup=any([a.rejection,a.video,a.title,a.video_id])
    channel_data=source_lookup or a.experience is not None or bool(a.related) or a.lessons is not None
    if a.lessons is not None and (channels!=['千川'] or a.scene not in (None,'S4','S5')):
        ap.error('历史经验卡仅供千川付费预审，须单独指定 --platform 千川')
    if (a.visual_file or a.review or a.context_only) and not has_input:
        ap.error('需传入 --text 或 --file')
    if (a.context_only or a.review) and any((channel_data,a.section,a.history,a.rule,a.claims,a.list,a.spoken_price,a.screen_price,a.actual_price,a.price_cutoff)):
        ap.error('整片初读和复核须独立运行，不混入历史或其他查询')
    if has_input:
        from review_context import timeline,read_track
        from claim_audit import Catalog,automatic,finalize
        try:
            text=read_track(a.file) if a.file else a.text
            visual=read_track(a.visual_file) if a.visual_file else ''
            if not text.strip() or (a.visual_file and not visual.strip()):raise ValueError('素材轨道为空')
            track=timeline(text,visual)
            if a.visual_file and len({r['来源'] for r in track}) != 2:raise ValueError('有轨道未读到有效内容')
            catalog=Catalog(DB['products'],ALIASES,claimcheck)
            auto=automatic(track,catalog,a.product or '')
            if a.review:
                review=json.loads(a.review.read_text(encoding='utf-8-sig'))
                result=finalize(track,auto,review,catalog)
                print(json.dumps({'快照检查':freshness(),'功效复核':result},ensure_ascii=False,indent=1))
                return
            if a.context_only:
                print(json.dumps({'整片时间线':track,'功效初查':auto,'快照检查':freshness(),
                    '说明':'逐段理解完整原片。行号从 1 起。时间接近不代表因果。先看原片，后查历史。'},ensure_ascii=False))
                return
        except (OSError,ValueError) as e:ap.error(str(e))
    if a.related and (not a.platform or source_lookup or a.experience is not None):
        ap.error('--related 需指定目标平台并与其他历史检索分开运行')
    qc_only=any([a.section,a.rule,a.history])
    if a.version and not (a.video or a.title or a.video_id):ap.error('版本需与视频名称或 ID 配合')
    if (a.platform or channel_data) and a.scene in ('S3','S4') and any(('S3' if c=='磁力金牛' else 'S4')!=a.scene for c in channels):
        ap.error('场景与指定平台不符。千川/ADQ 用 S4，磁力金牛用 S3，跨平台省略 --scene')
    if not any((a.product,qc_only,a.list,a.text,a.file,a.platform,channel_data)):ap.error('请指定查询项')
    if a.claims_only and (channel_data or qc_only):ap.error('仅功效时不混入拒审判断')
    if qc_only and (a.platform and channels!=['千川'] or a.scene and a.scene not in ('S4','S5')):
        ap.error('Q/H 与 N 行仅对千川付费场景，需单独检索')
    if channel_data and a.scene in ('S0','S1','S2'):ap.error('不要把付费拒审导出用作自然、加热或单纯挂车的判断')
    o={'快照检查':freshness()}
    if any((a.spoken_price,a.screen_price,a.actual_price,a.price_cutoff)):
        if channels!=['千川'] or a.claims_only or a.scene not in (None,'S4','S5'):
            ap.error('价格分级仅用于千川投放，不能与仅功效核对混用')
        sys.path.insert(0,str(ROOT/'tools'))
        from compare_product_link import qianchuan_price
        o['千川价格预审']=qianchuan_price(a.spoken_price,a.screen_price,a.actual_price,cutoff=a.price_cutoff)
    if a.product:o.update(assess(a.product,a.claims or []))
    if not a.claims_only and (a.platform or channel_data):
        o['渠道提示']={c:((a.scene or ('S3' if c=='磁力金牛' else 'S4'))+' '+(a.placement if c=='ADQ' else '')) .strip() for c in channels}
        if not a.platform:o['提示范围']='未指定平台，按平台列出已有历史。不能据此确定实际投放场景。'
    if a.lessons is not None:
        from lessons import lookup
        o['千川历史经验与原文']=lookup(a.lessons)
    if a.related:
        from review_context import related
        try:o['扩展检索（反馈可能含审核员概括，须复核原文）']=related(channels,a.related,a.limit)
        except ValueError as e:ap.error(str(e))
        if '千川' in channels and a.lessons is None:
            from lessons import lookup
            o['千川历史经验与原文']=lookup(a.related)
    if a.experience is not None:
        from experience import lessons
        o['去重经验']=lessons(channels,a.experience,a.limit)
    if source_lookup:
        o['历史检索']=pf.lookup(channels,video=a.video,term=a.rejection,title=a.title,vid=a.video_id,version=a.version,limit=a.limit)
    if has_input:
        o['功效初查']=auto
        o['语境复核提示']='即使下列检索为空，也须按整片语境独立复核并回看画面。疑似风险与历史提醒分开。'
        from scan_banned_words import scan,load_json_library,strip_captions
        from expressions import use_results
        links=use_results(text)
        if links:o['本片使用与结果用语（待核语境）']=links
        if not a.claims_only and a.scene not in ('S0','S1','S2'):
            from expressions import inspect
            o['按表达查历史（只作复核线索）']=inspect(text,channels,only_claims=a.claims_only)
            if '千川' in channels and not a.claims_only:
                from lessons import prompts
                cues=prompts(text)
                if cues:o['千川历史复核问题（仅提示回看，不能作为本片结论）']=cues
        if a.file and a.file.suffix.lower() in ('.srt','.vtt'):text=strip_captions(text,a.file.suffix.lower())
        terms,_=load_json_library(ROOT/'data/word-library.json')
        if not a.claims_only:o['原版扫描线索（先对照白名单，不直接定性）']=scan(text,terms)
    if a.list:
        o['来源分布']=Counter(p['source'] for p in DB['products'])
        if not a.claims_only and (not a.platform or channels==['千川']):o['仅千川目录']=[x['key']+' '+x['title'] for x in DB['rules']+DB['cases']]
    if a.section:
        lookup={x['key']:x for x in DB['rules']+DB['cases']}
        o['条目']=[lookup[k.upper()] for k in a.section]
    if a.rule:
        o['相关规则']=[(x['key'],x['title'],x['id']) for x in DB['rules'] if a.rule in x['title']+''.join(x['body'])]
    if a.history:
        found=find_history(a.history);o['反馈组数']=len(found);o['历史原文']=found[:max(1,a.limit)]
    # Raw feedback may quote an earlier instruction to edit. It is never a current action.
    if (channel_data or a.history or any(k.upper().startswith('H') for k in a.section or [])):
        from expressions import HISTORY_USE
        o['历史证据处理']=HISTORY_USE.copy()
    print(json.dumps(o,ensure_ascii=False,indent=1))
if __name__=='__main__':main()
