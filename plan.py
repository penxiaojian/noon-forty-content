# -*- coding: utf-8 -*-
"""长期考点池：记录哪天做过什么，推荐今天该做什么。

用法：
  python plan.py            # 看池子状态与今天的候选
  python plan.py --mark     # 按 content.json 回填记录（一般不用手动跑）

设计：考点池固定 33 项，走完一轮开始第二轮，同名考点换原文、换角度。
记录写在 data/plan.json，不受内容库 60 天裁剪影响，能长期追溯。
"""
import json, os, sys
from datetime import date, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
PLAN = 'data/plan.json'
WINDOW = 40          # 查重窗口：40 天内不重复；池子 46 项，循环间隔约 41 天

# id, 档位, tag, 考点, 识别关键词
POOL = [
    ('A1',  'A', '十五五规划', '骨架：环境判断、六条原则、七个目标', ['骨架', '框架结构', '六条原则', '七个目标']),
    ('A2',  'A', '十五五规划', '现代化产业体系', ['产业体系']),
    ('A3',  'A', '十五五规划', '科技自立自强', ['科技自立', '科技现代化']),
    ('A4',  'A', '十五五规划', '强大国内市场', ['国内市场', '内需']),
    ('A5',  'A', '十五五规划', '高水平社会主义市场经济体制', ['市场经济体制', '经济体制']),
    ('A6',  'A', '十五五规划', '高水平对外开放', ['对外开放']),
    ('A7',  'A', '十五五规划', '农业农村现代化', ['农业农村', '三农', '乡村振兴']),
    ('A8',  'A', '十五五规划', '区域布局与新型城镇化', ['区域', '城镇化']),
    ('A9',  'A', '十五五规划', '文化强国', ['文化强国']),
    ('A10', 'A', '十五五规划', '民生与共同富裕', ['民生', '共同富裕']),
    ('A11', 'A', '十五五规划', '绿色转型与新型能源体系', ['绿色', '双碳', '能源']),
    ('A12', 'A', '十五五规划', '国家安全', ['国家安全']),
    ('A13', 'A', '十五五规划', '科技创新与人才一体推进', ['科技人才', '人才一体']),
    ('A14', 'A', '十五五规划', '人口高质量发展', ['人口']),
    ('A15', 'A', '十五五规划', '社会治理与基层治理', ['社会治理']),
    ('A16', 'A', '十五五规划', '数字中国与数据要素', ['数字中国', '数据要素']),
    ('A17', 'A', '十五五规划', '国防和军队现代化', ['国防']),
    ('A18', 'A', '十五五规划', '一国两制与祖国统一', ['一国两制', '祖国统一']),
    ('B1',  'B', '创新理论', '中国式现代化', ['中国式现代化']),
    ('B2',  'B', '创新理论', '十个明确、十四个坚持', ['十个明确', '十四个坚持']),
    ('B3',  'B', '创新理论', '六个必须坚持', ['六个必须坚持']),
    ('B4',  'B', '重要会议', '二十届三中全会与进一步全面深化改革', ['三中全会', '全面深化改革']),
    ('B5',  'B', '创新理论', '全过程人民民主', ['全过程人民民主']),
    ('B6',  'B', '创新理论', '全面依法治国', ['依法治国']),
    ('B7',  'B', '创新理论', '新质生产力', ['新质生产力']),
    ('B8',  'B', '创新理论', '党的建设与自我革命', ['党的建设', '自我革命']),
    ('B9',  'B', '创新理论', '两个确立与党的政治建设', ['两个确立', '政治建设']),
    ('B10', 'B', '创新理论', '战略思维与系统观念', ['系统观念', '战略思维']),
    ('B11', 'B', '创新理论', '正确政绩观与担当作为', ['政绩观', '担当']),
    ('C1',  'C', '马原·唯物论', '物质与意识、规律', ['唯物论', '物质']),
    ('C2',  'C', '马原·辩证法', '共性与个性、两点与重点、量变质变', ['辩证法']),
    ('C3',  'C', '马原·认识论', '实践与认识、两次飞跃、真理', ['认识论']),
    ('C4',  'C', '马原·唯物史观', '社会存在、两对矛盾、群众', ['唯物史观']),
    ('C5',  'C', '马原·政治经济学', '商品二因素、劳动二重性、剩余价值', ['政治经济学']),
    ('C6',  'C', '马原·科学社会主义', '社会主义从空想到科学、共产主义', ['科学社会主义']),
    ('C7',  'C', '马原·政治经济学', '货币、资本积累与经济危机', ['货币', '资本积累']),
    ('D1',  'D', '党史', '三个历史决议', ['历史决议']),
    ('D2',  'D', '党史', '重要会议：一大、遵义、十一届三中全会', ['党史']),
    ('D3',  'D', '大国外交', '命运共同体与四大全球倡议', ['外交', '命运共同体']),
    ('D4',  'D', '重要会议', '中央经济、城市、农村工作会议', ['工作会议']),
    ('D5',  'D', '党史', '抗战胜利与长征', ['抗战', '长征']),
    ('D6',  'D', '党史', '建党精神与精神谱系', ['建党精神', '精神谱系']),
    ('E1',  'E', '专项', '四类挖坑之一：关键词替换', ['关键词替换']),
    ('E2',  'E', '专项', '四类挖坑之二：顺序颠倒与主次抓偏', ['顺序颠倒']),
    ('E3',  'E', '专项', '数字与时间：年份、届次、指标', ['数字与时间']),
    ('E4',  'E', '专项', '易混提法对照', ['易混提法']),
    ('E5',  'E', '专项', '四类错项综合演练', ['四类错项']),
]


def load():
    if os.path.exists(PLAN):
        try:
            return json.load(open(PLAN, encoding='utf-8'))
        except Exception:
            pass
    return {'used': []}


def save(p):
    os.makedirs('data', exist_ok=True)
    json.dump(p, open(PLAN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def match(day):
    """给一天内容猜它属于池子里的哪一项，猜不到返回 None。
    只看标题和 tag，不看正文，避免「内需」「改革」这类词在正文里乱命中。
    命中多个时，取命中关键词最长的（越具体越优先）。"""
    text = (day.get('theme', '') + ' ' +
            day.get('ll', {}).get('tag', '') + ' ' +
            day.get('ll', {}).get('name', ''))
    best, bestn = None, 0
    for pid, band, tag, name, kws in POOL:
        hits = [len(k) for k in kws if k in text]
        if hits and max(hits) > bestn:
            best, bestn = pid, max(hits)
    return best


def record(days):
    """按内容库回填记录，同一天只记一次。"""
    p = load()
    seen = {u['dt']: u for u in p['used']}
    for d in days:
        if d['dt'] in seen:
            continue
        pid = match(d)
        if not pid:
            continue
        seen[d['dt']] = {'dt': d['dt'], 'id': pid,
                         'tag': d['ll'].get('tag', ''), 'name': d['ll'].get('name', '')}
    p['used'] = sorted(seen.values(), key=lambda x: x['dt'])
    save(p)
    return p


def report():
    p = record(json.load(open('content.json', encoding='utf-8'))['days'])
    today = date.today()
    start = (today - timedelta(days=WINDOW)).isoformat()
    recent = [u for u in p['used'] if u['dt'] > start]
    recent_ids = {u['id'] for u in recent}
    last = {}
    for u in p['used']:
        last[u['id']] = max(last.get(u['id'], ''), u['dt'])

    lines = []
    lines.append('今天 %s，已生成内容 %d 天' % (today.isoformat(), len(p['used'])))
    lines.append('')
    lines.append('各档 %d 天内可用：' % WINDOW)
    for band in 'ABCDE':
        items = [x for x in POOL if x[1] == band]
        left = [x for x in items if x[0] not in recent_ids]
        lines.append('  %s 档 %d/%d：%s' % (
            band, len(left), len(items),
            '、'.join('%s %s' % (x[0], x[3]) for x in left) if left else '本窗口内已用完'))
    lines.append('')
    if recent:
        lines.append('最近 %d 天做过（不得重复）：' % WINDOW)
        lines.append('  ' + '；'.join('%s %s' % (u['dt'][5:], u['name']) for u in recent[-10:]))
        lines.append('')

    cand = [x for x in POOL if x[0] not in recent_ids]
    cand.sort(key=lambda x: (0 if x[0] not in last else 1, last.get(x[0], '')))
    if cand:
        lines.append('今天从下面挑一个（未做过的优先，其次最久没做的）：')
        for x in cand[:5]:
            tag = '新考点' if x[0] not in last else '上次 %s' % last[x[0]][5:]
            lines.append('  %s  [%s] %s  （%s）' % (x[0], x[2], x[3], tag))
        lines.append('')
        lines.append('第二轮往后：同考点换原文段落、换设问角度，上一轮用过的小标题和题目不得再用。')
    else:
        lines.append('全部考点都在 %d 天内做过，把 WINDOW 调小或扩充池子。' % WINDOW)
    return '\n'.join(lines)


if __name__ == '__main__':
    print(report())
