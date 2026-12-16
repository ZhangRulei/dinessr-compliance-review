"""Local channel evidence only. Applicability stays with the original scenario matrix."""
from pathlib import Path
from collections import Counter
import csv,re,unicodedata
import json,os
ROOT=Path(__file__).resolve().parents[1]
try:
    configured=json.loads((ROOT/'.local'/'source.json').read_text('utf8')).get('directory')
except (OSError, ValueError, AttributeError):
    configured=None
SRC=Path(os.environ.get('DINESSR_SOURCE_DIR') or configured or ROOT/'private')
SOURCE=SRC/'千川_ADQ_审核失败_20261216_195358_038.csv' 
ALL=('千川','ADQ','磁力金牛')
ALIASES={'千川':'千川','巨量千川':'千川','adq':'ADQ','腾讯':'ADQ','腾讯广告':'ADQ','腾讯adq':'ADQ','磁力金牛':'磁力金牛','金牛':'磁力金牛','快手磁力金牛':'磁力金牛'}
SCENES={'S0':'自然发布','S1':'内容加热','S2':'挂车带货','S3':'营销推广','S4':'商业广告','S5':'直播推广'}
def route(args):
    if not args or args in (['all'],['三平台']):return list(ALL)
    return list(dict.fromkeys(ALIASES[x.lower()] for x in args))
def filename(name):
    return re.sub(r'\.(?:mp4|mov|m4v|avi|webm|mkv)$','',unicodedata.normalize('NFKC',re.split(r'[/\\]',name)[-1]).strip().casefold())
def excerpt(s,needle):
    if len(s)<=420:return s
    i=s.casefold().find(needle.casefold()) if needle else -1
    if i<0 or i>=len(s)-265:return s[:95]+' … '+s[-310:]
    return s[max(i-65,0):i+110]+' … '+s[-240:]
def lookup(channels,**kwargs):
    from experience import analysis
    return analysis(channels,**kwargs)
