"""Build a read-only source snapshot for this private skill. Explicit refresh only."""
import sys, json, re, hashlib, os
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
from openpyxl import load_workbook
from docx import Document
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[1]
from platforms import SRC
FILES=['01 黛莱皙单品清单.xlsx','02 千川审核规则原文选编.docx','03 历史卡审规则与踩坑点.docx']
def require(ok,why):
    if not ok: raise ValueError(why)
def products(path):
    book=load_workbook(path,read_only=True,data_only=False)
    sheet=book['单品清单']
    lines=iter(sheet.values)
    headers=next(lines)
    expected=['药监单品名称','备案号或注册号','药监公示功效','核验进度','产品类别','单品来源','原表单品行','同编号的套组或可选行','药监官网']
    require(all(k in headers for k in expected),'商品列有变化，请核对表头')
    seen=set();result=[]
    for row,values in enumerate(lines,2):
        if not any(values):continue
        x=dict(zip(headers,values))
        name,no,claim,progress,typ,origin,old,sets,link=[str(x[k] or '').strip() for k in expected]
        require(name and no and '\n' not in no and no not in seen and not no.startswith('='),f'第{row}行编号重复或缺少产品身份')
        seen.add(no)
        links=link.splitlines()
        def ispage(u,host,part):
            a=urlsplit(u)
            return a.scheme=='https' and a.hostname==host and a.path.startswith(part)
        ordinary=any(ispage(u,'hzpba.nmpa.gov.cn','/gccx/gxxcGC') or ispage(u,'hzpba.nmpa.gov.cn','/jkcx/gxxcJK') for u in links)
        special=any(ispage(u,'hzpsys.nidc.org.cn','/hzpGS/ShowGsInfo') and 'LX=1' in u for u in links)
        tooth=any(ispage(u,'datasearch.nmpa.gov.cn','/datasearch/child-list') for u in links)
        label=any(ispage(u,'datasearch.nmpa.gov.cn','/datasearch/preview-pdf') for u in links)
        kind='待核'
        if claim and typ=='牙膏' and tooth:kind='牙膏同名待核' if '待核' in progress else '牙膏公示'
        elif claim and progress=='已查到功效' and ordinary and typ=='普通化妆品' and not no.startswith('国妆特'):kind='普通公示'
        elif claim and progress=='已查到功效' and special and no.startswith('国妆特'):kind='特殊摘要'
        elif label or '标签样稿写有' in progress:kind='标签样稿'
        elif no.startswith('国妆特'):kind='仅注册类别'
        proof=kind in ('普通公示','特殊摘要','牙膏公示')
        result.append(dict(row=row,name=name,number=no,category=typ,source=kind,
            claims=claim if proof else '',pending_text='' if proof else claim,
            note=progress,origin=origin,related_rows=sets,urls=links))
    book.close()
    return result
def rules(path):
    doc=Document(path);out=[];chapter=''
    for pos,p in enumerate(doc.paragraphs,1):
        text=p.text
        if p.style.name=='Heading 1':chapter=text
        elif p.style.name=='Heading 2':
            out.append(dict(key='Q%02d'%(len(out)+1),chapter=chapter,title=text,paragraph=pos,body=[]))
        elif out and text.strip():
            sec=out[-1]
            if 'id' not in sec:
                sec['id']=re.match(r'^\d+',text)[0];sec['document']=text
                sec['url']=next(r.target_ref for r in doc.part.rels.values() if r.is_external and '/content/'+sec['id']+'?' in r.target_ref)
            else:sec['body'].append(text)
    require(all(x['body'] and x['id'] in x['url'] for x in out),'规则正文或来源不完整')
    return out
def history(path):
    doc=Document(path);cases=[];feedback=[];appendix=False;loc=[]
    for p in doc.paragraphs:
        t=p.text.strip()
        if p.style.name=='Heading 1':
            appendix=t.startswith('附录');continue
        if not appendix:
            if p.style.name=='Heading 2':cases.append(dict(key='H'+t[:2],title=t,body=[]))
            elif cases and t:cases[-1]['body'].append(t)
        elif p.style.name=='Heading 2':group=t.split()[0]
        elif re.match(r'^N\d+（\d+）',t):loc=re.findall(r'N\d+（\d+）',t)
        elif loc and t:
            feedback.append(dict(group=group,rows=loc,text=t));loc=[]
    keys=[q for x in feedback for q in x['rows']]
    require(len(keys)==len(set(keys)) and not loc,'历史位置异常')
    return cases,feedback
if __name__=='__main__':
    if sys.argv[1:]!=['--refresh']:raise SystemExit('显式传入 --refresh 才会重建本地索引')
    paths=[SRC/f for f in FILES]
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    a=products(paths[0]);q=rules(paths[1]);h,f=history(paths[2])
    sizes=[len(a),len(q),len(h),sum(len(x['rows']) for x in f)]
    require(all(i>=j for i,j in zip(sizes,[107,58,18,429])),f'源文件不完整或版本结构变化 {sizes}')
    db=dict(sources=hashes,products=a,rules=q,cases=h,feedback=f)
    target=ROOT/'references'/'index.json';tmp=target.with_suffix('.tmp')
    tmp.write_text(json.dumps(db,ensure_ascii=False,indent=1),encoding='utf8')
    os.replace(tmp,target)
    print(sizes,Counter(x['source'] for x in a))


