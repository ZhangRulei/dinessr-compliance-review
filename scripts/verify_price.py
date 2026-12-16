"""Regression checks for brand Qianchuan price triage."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_product_link import qianchuan_price, compare_product_link

cases = [
    ('99块钱', '99.99', '提醒核对'),
    ('99块多', '99.99', '表达相符'),
    ('不到100块', '99.99', '表达相符'),
    ('99元整', '99.99', '高风险'),
    ('99块钱', '129', '高风险'),
    ('99.00元', '99.99', '高风险'),
    ('99.9元', '99.99', '高风险'),
    ('100元', '99.99', '高风险'),
    ('不到100元', '100', '高风险'),
    ('99块多', '99', '高风险'),
    ('99元整', '99', '表达相符'),
    ('99块钱上车', '99.99', '提醒核对'),
    ('99元', '99.01', '提醒核对'),
    ('99元', '99.99或129', '待核验'),
    ('179……', '179.99', '待核验'),
]
for spoken, target, expected in cases:
    r = qianchuan_price(spoken, target, target)
    assert r['result'] == expected, r
    linked = compare_product_link({'current_price': target}, {'price_mentioned': spoken, 'screen_price':target}, True)
    assert linked['comparisons'][0]['result'] == expected, linked
assert qianchuan_price('179', '179.99', cutoff=True)['result'] == '待核验'
assert qianchuan_price('99', '99.99', '109')['result'] == '高风险'
assert qianchuan_price('99', '99.99', '109', cutoff=True)['result'] == '高风险'
assert compare_product_link({'current_price':'99.99'}, {'price_mentioned':'99块钱'})['comparisons'][0]['result'] == '不一致'
print('Price checks passed')
