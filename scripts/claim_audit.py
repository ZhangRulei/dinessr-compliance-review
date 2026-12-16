"""Cue retrieval and per-product evidence comparison. No historical data or risk decisions."""
from collections import defaultdict
from hashlib import sha256
import json
import re
import unicodedata


def key(text):
    raw = unicodedata.normalize('NFKC', text).casefold()
    return re.sub(r'[\s·()【】#-]|dinessr|黛莱[皙晳]', '', raw)


# Search terms only. A cue does not establish an efficacy claim or semantic equivalence.
TERMS = {
    '保湿': '补水|锁水|水润|水嫩|不干燥|水嘟嘟|干纹|润泽',
    '抗皱': '抗纹|抚纹|淡纹|去皱|祛皱|淡化皱纹|皱纹|细纹|法令纹|眼纹|鱼尾纹|抚平|纹路',
    '紧致': '紧实|提拉|紧肤|下颌线|下颚线|松弛|松垮|下垂|脸垂|轮廓线|收紧|提上去|有弹性|紧绷|脸这么紧',
    '祛斑美白': '美白|淡斑|祛斑|去斑|色斑|斑点|白了|变白|白回来|白得快|就白|更白|白一个度|黑色素',
    '修护': '修复|屏障|受损|修红', '舒缓': '舒敏|舒缓泛红|退红|褪红|泛红|敏感肌',
    '控油': '油光|出油|吸油', '祛痘': '去痘|消痘|清痘|痘印|长痘',
    '防晒': '防紫外线|防晒黑|spf[0-9]+[+]?|pa[+]{1,4}', '美容修饰': '遮瑕|遮盖|修饰肤色|匀肤色',
    '清洁': '净肤|清洁毛孔', '滋养': '滋润', '芳香': '留香', '去屑': '祛屑',
    '防脱发': '生发|掉发', '脱毛': '除毛',
    '其他效果': ('提亮|焕亮|透亮|亮肤|亮白|嫩白|嫩肤|光泽|暗沉|暗淡|黄气|去黄|去黑|'
                '又嫩|又亮|更嫩|更亮|亮了|嫩了|特别嫩|变嫩|脸嫩|水光肌|嘭弹|饱满|q弹|'
                '毛孔|黑眼圈|眼袋|泪沟|苹果肌|胶原再生|补充胶原|抗老|抗衰|逆龄|年轻|'
                '牙渍|牙黄|牙结石|防蛀|抗敏|口气|牙龈|消炎|抗菌|治疗|见效|有效果|'
                '持妆|不脱妆|卡粉|脱妆|养肤|不伤肤|不伤皮肤|不刺激|不浮粉|防水|防汗|防脱(?!发)|瘦脸|前后对比|使用前|使用后|'
                '剥了壳|提上来|像换了张脸|变小|变淡|不见了|消失|变滑|细腻|光滑')
}
EXPLICIT = {'祛斑美白', '美白', '祛斑', '淡斑'}
# Short forms point to catalog queries; broad forms intentionally yield multiple options.
SHORT = {
    '木兰粉气垫': ('木兰', '气垫'), '木兰气垫': ('木兰', '气垫'),
    '木兰套': (), '金花套': (), '银盖美白套': (), '美白套': (), '木兰套组': (), '金花套组': (),
    '美白精华蜜': ('美白', '精华蜜'), '密罗木': ('密罗木',),
    '木兰面霜': ('木兰', '面霜'), '木兰面膜': ('木兰', '面膜'),
    '木兰次抛': ('木兰', '次抛'), '金花面霜': ('金花', '面霜'),
    '蜂皇浆眼霜': ('蜂皇浆', '眼霜'), '胶原面霜': ('胶原', '面霜'),
    '美白水': ('美白', '精华水'), '胶原水': ('胶原', '精华水'),
    '美白面膜': ('美白', '面[贴]?膜'),
}
GENERIC = ('面膜|眼霜|面霜|气垫|防晒霜|防晒蜜|粉底液|口红|牙膏|洗发露|护手霜|'
           '精华乳|精华水|精华霜|精华蜜|精华液|次抛|套装|套组|整套|这套|套盒|'
           '另一款|另一瓶|换一款|换一瓶|赠品|小样')
REG = r'(?:国妆特(?:进)?字|国妆网备进字[\u4e00-\u9fff]|[\u4e00-\u9fff](?:g妆|国牙膏)网备字)[a-z]?\d+'
BREAK = re.compile(r'[。；，,;!?！？、]|但是|然后|另外|还有|而且|以及')
NEG = re.compile(r'不能说|不要说|禁止|并非|不代表|不能保证|不是说|不支持|不含|没有|不能|不具备|不会|并不|不是')


class Catalog:
    def __init__(self, products, aliases, compare):
        self.compare = compare
        self.products = {key(p['number']): p for p in products}
        self.names = defaultdict(list)
        for n, p in self.products.items():
            self.names[key(p['name'])].append(n)
            self.names[n].append(n)
        for name, number in aliases.items():
            if key(number) in self.products:
                self.names[key(name)] = [key(number)]
        # Missing short names must never silently turn into a different SKU.
        for name, tokens in SHORT.items():
            self.names[name] = [n for n, p in self.products.items()
                                if tokens and all(re.search(t, key(p['name'])) for t in tokens)]
        names = sorted(self.names, key=len, reverse=True)
        self.names_re = re.compile(REG + '|' + '|'.join(map(re.escape, names)) + '|' + GENERIC)
        terms = {c for p in products for c in p['claims'].split('、') if c} | set(TERMS)
        self.cues = [(t, re.compile('(?:' + TERMS[t] + '|' + t + ')' if t in TERMS else re.escape(t)))
                     for t in sorted(terms)]

    def candidates(self, mention):
        name = key(mention)
        if name in self.names:
            ids = self.names[name]
        elif not name or re.fullmatch(REG, name) or len(name) < 2 or name in TERMS:
            ids = []
        else:
            ids = [n for n, p in self.products.items() if name in key(p['name'])]
        return [self.products[n] for n in dict.fromkeys(ids)]

    def compare_all(self, product, claim, records):
        hits = self.candidates(product)
        answers = {}
        for p in hits:
            num = p['number']
            records[num] = {k: p[k] for k in ('name', 'category', 'source', 'claims', 'row')}
            answers[num] = self.compare(p, claim)
        texts = set(answers.values())
        if not hits:
            state = '待核单品或套组明细'
        elif len(texts) > 1:
            state = '候选依据有差异，待核该项'
        elif all(s.startswith('公示有对应功效') for s in texts):
            state = '候选公示均有对应项' if len(hits) > 1 else '公示有对应项'
        elif any(s.startswith(('普通品不支持', '限物理遮盖')) for s in texts):
            state = '公示范围限制，复核实际指向'
        elif any('仅确认' in s or '已确认注册类别' in s for s in texts):
            state = '仅有类别或指数依据，具体效果待核'
        elif any('没有逐字列出' in s for s in texts):
            state = '公示未逐字列出，复核语义和范围'
        else:
            state = '待补证'
        return {'查询': product, '核对项': claim, '对照': state, '逐个编号': answers}

    def extract(self, rows, hint=''):
        """Keep every cue, including negations, as a question for the whole-scene review."""
        texts = [key(r['内容']) for r in rows]
        mentions = [list(self.names_re.finditer(t)) for t in texts]
        by_time = defaultdict(set)
        all_names = {m.group() for matches in mentions for m in matches}
        for row, matches in zip(rows, mentions):
            if not row['位置'].startswith('第'):
                by_time[row['位置']].update(m.group() for m in matches)
        last = {}
        items, records = [], {}
        prior = {}
        for i, (row, raw, matches) in enumerate(zip(rows, texts, mentions), 1):
            role = row['来源']
            # Product names may contain terms like 美白 / 抗皱. Hide only the name span.
            chars = list(raw)
            for m in matches:
                chars[m.start():m.end()] = ' ' * len(m.group())
            masked = ''.join(chars)
            prev_i, prev = prior.get(role, (0, ''))
            prior[role] = (i, masked)
            combined = prev[-12:] + masked
            boundary = len(combined) - len(masked)
            found = []
            for term, pattern in self.cues:
                for m in pattern.finditer(combined):
                    if m.end() <= boundary:
                        continue
                    found.append((m.start() - boundary, m.end() - boundary, term, m.group()))
            # Prefer the longest overlapping variant within a category, keep distinct claims.
            seen = set()
            for start, end, term, word in sorted(found):
                if (term, end) in seen:
                    continue
                seen.add((term, end))
                before = raw[:max(start, 0)]
                stop = next((b.start() for b in BREAK.finditer(raw, end)), len(raw))
                begin = max((b.end() for b in BREAK.finditer(before)), default=0)
                local = [m for m in matches if begin <= m.start() < stop]
                preceding = [m for m in local if m.end() <= start]
                if preceding:
                    # Without punctuation, keep coordinated subjects but stop at a prior predicate.
                    first = len(preceding)-1
                    while first and re.fullmatch(r'和|跟|与|及|加|还有|也有|[+]', raw[preceding[first-1].end():preceding[first].start()]):
                        first -= 1
                    local = preceding[first:]
                local = [m.group() for m in local]
                same = list(dict.fromkeys(m.group() for m in matches))
                simultaneous = sorted(by_time[row['位置']])
                prior_names = last.get(role, [])
                if local:
                    names, how = local, '同一分句'
                elif len(same) > 1:
                    previous = [m.group() for m in matches if m.end() <= max(0, start)]
                    names, how = previous[-1:] or same, '同段多品，核对指代'
                elif same:
                    names, how = same, '同一行'
                elif simultaneous:
                    names, how = simultaneous, '同时间码，核对画面指代'
                elif prior_names:
                    names, how = prior_names, '上文候选，须确认未换品'
                elif len(all_names) == 1 and not hint:
                    names, how = sorted(all_names), '全片仅一条商品线索，须核对指代'
                else:
                    names, how = [], '缺少商品线索'
                if hint and not names:
                    names, how = [hint], '指定单品'
                elif hint and key(hint) not in names and not any(self.candidates(n) for n in names):
                    names, how = names + [hint], '指定单品与片内线索需复核'
                elif hint and len(names)==1 and re.fullmatch(GENERIC,names[0]):
                    known = {p['number'] for p in self.candidates(names[0])}
                    if any(p['number'] in known for p in self.candidates(hint)):
                        names, how = [hint], '指定单品与品类相符'
                names = list(dict.fromkeys(names))
                check = term if term != '其他效果' else word
                item = {'序': len(items)+1, '行': i, '位置': row['位置'], '来源': role, '原词': word,
                        '定位': how, '比对': [self.compare_all(n, check, records) for n in names or ['']]}
                if start < 0:
                    item['跨行起点'] = prev_i
                if NEG.search(before):
                    item['语境'] = '先排查否定、转述或举例'
                if word != term and word not in EXPLICIT:
                    item['语义'] = '按相近方向查证，不等同于公示功效'
                if len(names) > 1:
                    item['归属'] = '逐件确认，禁止合并或借用功效'
                items.append(item)
            if matches:
                last[role] = list(dict.fromkeys(m.group() for m in matches))
        return items, records


def fingerprint(rows, items, records):
    data = json.dumps([rows, items, records], ensure_ascii=False, sort_keys=True).encode('utf8')
    return sha256(data).hexdigest()


def automatic(rows, catalog, hint=''):
    items, records = catalog.extract(rows, hint)
    return {'输入指纹': fingerprint(rows, items, records), '行数': len(rows), '线索数': len(items),
            '逐项': items, '单品依据': records,
            '状态': '初查。所有行须复核，包括无命中、画面及跨句暗示。未完成复核不可报告功效已审完。'}


def finalize(rows, auto, review, catalog):
    """Require a decision on every input row AND each extracted cue. Re-query semantic additions."""
    if not isinstance(review, dict) or review.get('输入指纹') != auto['输入指纹']:
        raise ValueError('复核单不属于当前时间线，请重新生成')
    actions = review.get('复核')
    if not isinstance(actions, list):
        raise ValueError('缺少复核数组')
    cues = {item['序']: item for item in auto['逐项']}
    missing = set(range(1, len(rows)+1))
    covered, excluded = set(), set()
    results, records, skipped = [], {}, []
    for action in actions:
        if not isinstance(action, dict):
            raise ValueError('每项复核须为对象')
        lines = action.get('行')
        ids = action.get('线索', [])
        if not isinstance(lines, list) or not lines or any(type(n) is not int or not 1 <= n <= len(rows) for n in lines):
            raise ValueError('复核行号无效')
        if not isinstance(ids, list) or any(type(n) is not int or n not in cues or cues[n]['行'] not in lines for n in ids):
            raise ValueError('线索编号与时间线行号不符')
        missing.difference_update(lines)
        reasons = action.get('排除')
        if reasons is not None:
            if not isinstance(reasons, str) or not reasons.strip() or set(action)-{'行','线索','排除'}:
                raise ValueError('排除项须单列原因，不混入单品或功效')
            if any(n in covered for n in ids):
                raise ValueError('线索已有处理，不得重复排除')
            skipped.append(action)
            excluded.update(ids)
        else:
            if set(action)-{'行','线索','单品','功效','依据'}:
                raise ValueError('未知复核字段')
            if not isinstance(action.get('依据'), str) or not action['依据'].strip():
                raise ValueError('须给出实际语境依据')
            if excluded.intersection(ids):
                raise ValueError('已排除的线索不能再次归属')
            if not ids and not {'单品','功效'} <= action.keys():
                raise ValueError('补充宣称需填单品和功效，无法定位填“待核”')
            if len(ids)>1 and ('功效' in action or '单品' in action):
                raise ValueError('修正归属或功效时逐条处理，避免覆盖其他线索')
            for cue_id in ids or [None]:
                links = cues[cue_id]['比对'] if cue_id else [{}]
                if '单品' in action:
                    links = links[:1]
                for link in links:
                    product = action.get('单品',link.get('查询') or '待核')
                    claim = action.get('功效',link.get('核对项'))
                    if not all(isinstance(v, str) and v.strip() for v in (product,claim)):
                        raise ValueError('单品和功效不能为空')
                    if any(c in claim for c in '、，,；;/'):
                        raise ValueError('每项仅核一个功效，请拆分')
                    result = catalog.compare_all(product.strip(), claim.strip(), records)
                    if cue_id and cues[cue_id].get('语义') and '功效' not in action:
                        result['语义'] = '核实原话能否用该功效解释，不能以近义词直接放行'
                    result.update({'行': lines, '线索': cue_id, '依据': action['依据'],
                                  '位置': [rows[n-1]['来源'] + ' ' + rows[n-1]['位置'] for n in lines]})
                    results.append(result)
        covered.update(ids)
    if missing or set(cues)-covered:
        raise ValueError(f'遗漏复核行 {sorted(missing)}，未处理功效线索 {sorted(set(cues)-covered)}')
    unresolved = [i for i, r in enumerate(results, 1) if '语义' in r or r['对照'] not in ('公示有对应项','候选公示均有对应项')]
    return {'输入指纹': auto['输入指纹'], '已覆盖行数': len(rows), '已处理线索数': len(covered),
            '逐项': results, '单品依据': records, '排除记录': skipped, '需继续核实的项次': unresolved,
            '状态': '存在待核或范围疑点，逐项说明' if unresolved else '已完成逐段核对，另按平台复核表达'}
