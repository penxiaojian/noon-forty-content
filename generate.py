# -*- coding: utf-8 -*-
"""每天生成一份「午间四十分」内容。

用法：
  python generate.py                 生成今天这一份（已存在则跳过）
  python generate.py --force         覆盖今天
  python generate.py --date 2026-12-02
  python generate.py --pick A7       指定考点
  python generate.py --dry           只选考点和段落，不调模型

设计要点：
  1. 原文只从 corpus/ 里抄，程序逐字核对，对不上就重来。模型不许自己造原文。
  2. 今天已经有一份就直接退出，不覆盖（幂等）。
  3. 一个考点找不到足够原文，就换下一个候选，不硬写。
"""
import json, os, re, sys, time, urllib.request, argparse
import plan

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)

KEY = os.environ.get('DEEPSEEK_API_KEY', '')
API = os.environ.get('DEEPSEEK_API', 'https://api.deepseek.com/chat/completions')
MODEL = os.environ.get('DEEPSEEK_MODEL', 'deepseek-chat')
BASE_DT = '2026-11-25'

# 检索用的关键词，比 plan.POOL 里的识别词更宽
QUERY = {
    'A1': ['发展环境', '指导方针', '主要目标', '坚持党的全面领导', '坚持人民至上', '坚持高质量发展'],
    'A2': ['现代化产业体系', '实体经济', '制造业', '传统产业', '新兴产业', '未来产业', '基础设施'],
    'A3': ['科技自立自强', '关键核心技术', '原始创新', '国家创新体系', '教育科技人才'],
    'A4': ['扩大内需', '提振消费', '有效投资', '全国统一大市场', '国内大循环'],
    'A5': ['社会主义市场经济体制', '经营主体', '要素市场化', '宏观经济治理', '基本经济制度'],
    'A6': ['制度型开放', '一带一路', '贸易', '外商投资', '自主开放'],
    'A7': ['农业农村现代化', '粮食', '乡村振兴', '城乡融合', '农业强国'],
    'A8': ['区域协调', '新型城镇化', '国土空间', '城市群', '海洋'],
    'A9': ['文化强国', '社会主义核心价值观', '文化事业', '文化产业', '中华文明'],
    'A10': ['民生', '共同富裕', '就业', '收入分配', '社会保障', '基本公共服务'],
    'A11': ['绿色转型', '碳达峰', '新型能源体系', '生态环境', '污染防治'],
    'A12': ['国家安全', '总体国家安全观', '公共安全', '社会治理', '平安中国'],
    'A13': ['人才', '教育科技人才', '创新人才', '人才强国'],
    'A14': ['人口高质量发展', '生育', '老龄化', '办好人民满意的教育', '健康中国'],
    'A15': ['社会治理', '基层', '枫桥经验', '社区'],
    'A16': ['数字中国', '数据要素', '人工智能', '算力'],
    'A17': ['国防和军队', '建军一百年', '强军'],
    'A18': ['一国两制', '香港', '澳门', '台湾', '祖国统一'],
    'B1': ['中国式现代化', '人口规模巨大', '全体人民共同富裕', '物质文明和精神文明'],
    'B2': ['十个明确', '十四个坚持', '新时代中国特色社会主义思想'],
    'B3': ['必须坚持人民至上', '必须坚持自信自立', '必须坚持守正创新',
           '必须坚持问题导向', '必须坚持系统观念', '必须坚持胸怀天下'],
    'B4': ['进一步全面深化改革', '总目标', '七个聚焦', '制度建设'],
    'B5': ['全过程人民民主', '人民代表大会', '协商民主', '基层民主'],
    'B6': ['全面依法治国', '法治体系', '法治国家', '宪法'],
    'B7': ['新质生产力', '全要素生产率', '科技创新', '因地制宜'],
    'B8': ['全面从严治党', '自我革命', '党的建设', '反腐败'],
    'B9': ['两个确立', '两个维护', '政治建设'],
    'B10': ['系统观念', '战略思维', '底线思维'],
    'B11': ['政绩观', '担当作为', '实干'],
    'D1': ['历史决议', '百年奋斗', '历史经验'],
    'D2': ['遵义会议', '十一届三中全会', '党的七大', '抗日战争'],
    'D3': ['人类命运共同体', '全球发展倡议', '全球安全倡议', '全球文明倡议', '一带一路'],
    'D4': ['中央经济工作会议', '城市工作会议', '农村工作会议'],
    'D5': ['抗日战争', '长征', '抗战精神'],
    'D6': ['伟大建党精神', '精神谱系'],
}

BAN = ['说白了', '说到底', '其实', '值得注意的是', '本质上', '意味着', '好比', '就像', '堪称',
       '划重点', '送分题', '送命题', '必考', '造血', '输血', '——', '你', '**', '##']

# 十五五规划纲要是按「篇—章」排的，用篇标题定位比关键词搜准得多
ANCHOR = {
    'A1': '奋力开创中国式现代化建设新局面',
    'A2': '建设现代化产业体系',
    'A3': '加快高水平科技自立自强',
    'A4': '建设强大国内市场',
    'A5': '高水平社会主义市场经济体制',
    'A6': '扩大高水平对外开放',
    'A7': '加快农业农村现代化',
    'A8': '优化区域经济布局',
    'A9': '繁荣发展社会主义文化',
    'A10': '加大保障和改善民生力度',
    'A11': '加快经济社会发展全面绿色转型',
    'A12': '推进国家安全体系和能力现代化',
    'A13': '一体推进教育科技人才发展',
    'A14': '促进人口高质量发展',
    'A15': '完善社会治理体系',
    'A16': '深入推进数字中国建设',
    'A17': '国防和军队现代化',
    'A18': '推进祖国统一',
}

SEC = re.compile(r'^\s*(第[一二三四五六七八九十]+篇|第[一二三四五六七八九十百]+章|'
                 r'[一二三四五六七八九十]+、|（[一二三四五六七八九十]+）)')


def section(corpus, anchor, n=8):
    """按篇标题定位，取该篇正文；太长的均匀抽样，保证覆盖头尾。"""
    for name, ps in corpus:
        for i, p in enumerate(ps):
            if anchor not in p or len(p) > 50 or not SEC.match(p):
                continue
            is_pian = '篇' in p[:6]
            out = [p]
            for q in ps[i + 1:]:
                if len(q) < 50 and SEC.match(q):
                    if is_pian and '篇' not in q[:6]:
                        continue          # 篇内遇到章标题不截断
                    break
                out.append(q)
            out = [x for x in out if len(x) >= 20]
            if len(out) < 4:
                continue
            if len(out) > n:
                step = (len(out) - 1) / (n - 1.0)
                out = [out[int(round(k * step))] for k in range(n)]
            return [{'no': 'S%d' % (i2 + 1), 'src': name, 't': t} for i2, t in enumerate(out)]
    return []


# ---------- 语料 ----------
def load_corpus():
    """返回 [(文件名, [段落...]), ...]"""
    out = []
    d = 'corpus'
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.txt'):
            continue
        ps = [p.strip() for p in open(os.path.join(d, fn), encoding='utf-8').read().split('\n') if p.strip()]
        out.append((fn.replace('.txt', ''), [p for p in ps if len(p) >= 12]))
    return out


def pick(corpus, kws, n=8):
    """按关键词打分挑段落，保持原文顺序。
    先看命中多少个不同的关键词（覆盖广度），再看出现频次；短标题降权。"""
    scored = []
    for fi, (name, ps) in enumerate(corpus):
        for pi, p in enumerate(ps):
            distinct = sum(1 for k in kws if k in p)
            if not distinct:
                continue
            freq = sum(p.count(k) for k in kws)
            s = distinct * 5 + min(freq, 8)
            if len(p) < 60:
                s *= 0.4
            if len(p) > 300:
                s += 1
            scored.append((s, fi, pi, p, name))
    if len(scored) < 4:
        return []
    scored.sort(key=lambda x: -x[0])
    top = scored[:n]
    top.sort(key=lambda x: (x[1], x[2]))
    return [{'no': 'S%d' % (i + 1), 'src': t[4], 't': t[3]} for i, t in enumerate(top)]


# ---------- 校验 ----------
def norm(s):
    return re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', s or '')


def check(day, corpus_all):
    """返回错误列表，空列表表示通过。"""
    err = []
    for k in ('dt', 'theme', 'sz', 'll', 'sc', 'sk'):
        if k not in day:
            err.append('缺字段 %s' % k)
    if err:
        return err
    if len(day['theme']) > 40:
        err.append('theme 超过 40 字，要写成标题不是一句话叙述')
    for w in ('讲解', '梳理', '考点', '内容', '本文', '今天', '这一份'):
        if w in day['theme']:
            err.append('theme 出现叙述词「%s」，要写成标题' % w)
    if len(day['sz']) != 3:
        err.append('sz 必须 3 条')
    if len(day['ll'].get('qs', [])) != 5:
        err.append('ll.qs 必须 5 题')
    if len(day['sk'].get('items', [])) != 4 or len(day['sk'].get('ref', [])) != 4:
        err.append('sk.items / ref 必须各 4 条')

    # 原文逐字核对
    for i, x in enumerate(day.get('sz', [])):
        if len(x.get('f', '')) < 40:
            err.append('sz[%d].f 太短，要从原文抄 60 字以上' % i)
        if norm(x.get('f', '')) not in corpus_all:
            err.append('sz[%d].f 不是原文原句（逐字核对不通过）' % i)
    for i, g in enumerate(day.get('sc', {}).get('gold', [])):
        if norm(g) not in corpus_all:
            err.append('sc.gold[%d] 不是原文原句' % i)

    # 引用字段要逐字抄原文，原文里本来就有破折号这类符号，不参与禁用词检查
    tmp = json.loads(json.dumps(day, ensure_ascii=False))
    for x in tmp.get('sz', []):
        x['f'] = ''
    tmp.get('sc', {}).pop('gold', None)
    tmp.get('ll', {}).pop('key', None)
    s = json.dumps(tmp, ensure_ascii=False)
    for b in BAN:
        if b in s:
            err.append('出现禁用词「%s」' % b)

    ans = []
    for i, q in enumerate(day['ll'].get('qs', [])):
        o = q.get('o', [])
        if len(o) != 4 or len(set(o)) != 4:
            err.append('第 %d 题选项不足 4 个或重复' % (i + 1))
        if not (0 <= q.get('a', -1) <= 3):
            err.append('第 %d 题答案下标越界' % (i + 1))
        if len(q.get('e', '')) < 20:
            err.append('第 %d 题解析太短' % (i + 1))
        ans.append(q.get('a'))
    if len(set(ans)) < 3:
        err.append('5 题答案只落在 %d 个选项上，至少 3 个' % len(set(ans)))

    ok = sum(1 for r in day['sk'].get('ref', []) if '一致' in r and '错' not in r)
    m = re.search(r'其中([一二三四两])句', day['sk'].get('q', ''))
    if not m:
        err.append('sk.q 没写「其中两句」这类数字')
    elif {'一': 1, '两': 2, '二': 2, '三': 3, '四': 4}[m.group(1)] != 4 - ok:
        err.append('sk 题干说的错句数与实际不符（实际 %d 句）' % (4 - ok))
    return err


# ---------- 模型 ----------
SYS = """你是行测政治理论的命题人，给考生写每天的背诵内容。
铁律：凡是要考生背的原文，必须从给定段落里逐字抄，一个字都不许改，不许把两句拼成一句，不许省略中间的词。程序会逐字核对，对不上整份作废。
文风像机关文件：陈述句，动宾开头，不用破折号，不用「不是……而是……」，不出现「你」，不写口号式的对偶句。"""


def build_prompt(name, kws, paras, dt, prev_names):
    body = '\n'.join('%s｜%s｜%s' % (p['no'], p['src'], p['t']) for p in paras)
    schema = """{
 "theme": "主题词加冒号加落点，例如「加快农业农村现代化：提升农业综合生产能力」，12 到 30 字。写成标题，不写讲解、梳理、考点、内容、本文这类叙述词",
 "sz": [
  {"t": "提法名，20 字内", "s": "出处 · 文件与日期", "f": "从原文逐字抄的连续段落，50 到 160 字，不加自己的话", "k": "哪个词会被换掉、换成什么，60 到 90 字", "m": "要点，20 到 34 字，不写格言"}
 ],
 "ll": {
  "tag": "板块，如 十五五规划",
  "name": "考点名",
  "lead": "导语 60 到 90 字，说清这块怎么考",
  "body": ["段1", "段2"],
  "key": ["从原文逐字抄的句子"],
  "qs": [{"q": "题干", "o": ["A项", "B项", "C项", "D项"], "a": 0, "e": "正确项依据 + 错项错在哪"}]
 },
 "sc": {
  "t": "辨析标题",
  "body": ["段1", "段2"],
  "use": ["常这样设错1", "2", "3"],
  "how": "怎么区分，60 到 90 字",
  "gold": ["从原文逐字抄的句子", "从原文逐字抄的句子"],
  "data": "数字与口径，一两句"
 },
 "sk": {
  "q": "下面四句涉及XX，其中两句与原表述不符。指出并改回。",
  "tip": "一句话提示",
  "items": ["① …", "② …", "③ …", "④ …"],
  "ref": ["① 错在…，原文是…", "② 与原文一致。", "③ …", "④ 与原文一致。"],
  "kw": ["正确表述里的关键词"]
 }
}"""
    return """今天的考点：%s（%s）
日期：%s

下面是可引用的原文段落（编号｜出处｜原文）：
%s

请按下面的 JSON 结构输出一份内容，只输出 JSON，不要任何解释：
%s

具体要求：
1. sz 三条，f 必须是上面某一段里连续的一段，逐字抄，长度 50 到 160 字。三条来自不同部分。
2. ll.key 每条也要逐字抄原文。
3. sc.gold 两条必须逐字抄原文，不许自己造句。
4. 5 道单选题，正确项分散在 A、B、C、D 至少三个不同字母上。至少 1 道「下列表述错误的是」，1 道「不包括」，1 道考原文填空，1 道考对应关系。
5. sk 四句里埋两到三处改动，改动必须与 ref 的判断一致；ref 里说「与原文一致」的句子就不许改。
6. 全篇不出现：%s
7. 这些考点最近做过，今天不能再当主题：%s
""" % (name, '、'.join(kws[:4]), dt, body, schema, '、'.join(BAN[:-3]), '、'.join(prev_names[-6:]) or '无')


def call_model(prompt, retry_note=''):
    msgs = [{'role': 'system', 'content': SYS},
            {'role': 'user', 'content': prompt + (('\n\n上一版的问题，这次必须改掉：\n' + retry_note) if retry_note else '')}]
    data = json.dumps({'model': MODEL, 'messages': msgs, 'temperature': 0.7,
                       'max_tokens': 6000, 'response_format': {'type': 'json_object'}},
                      ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(API, data=data, headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + KEY})
    raw = urllib.request.urlopen(req, timeout=180).read().decode('utf-8')
    txt = json.loads(raw)['choices'][0]['message']['content']
    txt = re.sub(r'^```(json)?|```$', '', txt.strip(), flags=re.M).strip()
    return json.loads(txt)


# ---------- 主流程 ----------
def dnum(dt):
    y, m, d = [int(x) for x in dt.split('-')]
    by, bm, bd = [int(x) for x in BASE_DT.split('-')]
    from datetime import date as D
    return (D(y, m, d) - D(by, bm, bd)).days + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=time.strftime('%Y-%m-%d'))
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--pick', default='')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    dt = a.date

    c = json.load(open('content.json', encoding='utf-8'))
    exist = [d for d in c['days'] if d['dt'] == dt]
    if exist and not a.force:
        print('%s 已经有内容了，跳过。要重写加 --force' % dt)
        return 0
    if not a.force:
        future = [d for d in c['days'] if d['dt'] > dt]
        if future:
            print('库里有比 %s 更晚的日期，先别写，检查一下' % dt)
            return 1

    corpus = load_corpus()
    corpus_all = norm('\n'.join(p for _, ps in corpus for p in ps))
    p = plan.load()
    start = (plan.date.fromisoformat(dt) - plan.timedelta(days=plan.WINDOW)).isoformat()
    recent_ids = {u['id'] for u in p['used'] if u['dt'] > start}
    last = {}
    for u in p['used']:
        last[u['id']] = max(last.get(u['id'], ''), u['dt'])
    cand = [x for x in plan.POOL if x[0] not in recent_ids]
    cand.sort(key=lambda x: (0 if x[0] not in last else 1, last.get(x[0], '')))
    if a.pick:
        cand = [x for x in plan.POOL if x[0] == a.pick] or cand

    prev = [d['ll']['name'] for d in c['days']]
    chosen, paras = None, []
    for pid, band, tag, name, kws in cand:
        ps = section(corpus, ANCHOR[pid]) if pid in ANCHOR else []
        how = '篇' if ps else ''
        if not ps:
            ps = pick(corpus, QUERY.get(pid) or kws)
            how = '词' if ps else ''
        print('  试 %-4s %s → 命中 %d 段%s' % (pid, name, len(ps), ('（按%s）' % how) if how else ''))
        if len(ps) >= 4:
            chosen, paras = (pid, band, tag, name, kws), ps
            break
    if not chosen:
        print('没有考点能找到足够原文，今天先不生成。需要补语料。')
        return 1

    pid, band, tag, name, kws = chosen
    print('选定 %s %s（%d 段原文）' % (pid, name, len(paras)))
    if a.dry:
        for x in paras:
            print(' ', x['no'], x['src'], x['t'][:50])
        return 0

    prompt = build_prompt(name, kws, paras, dt, prev)
    last_err = []
    for attempt in range(3):
        try:
            day = call_model(prompt, '\n'.join(last_err))
        except Exception as e:
            print('  第 %d 次调用失败：%s' % (attempt + 1, e))
            last_err = ['上次输出不是合法 JSON：%s' % e]
            time.sleep(5)
            continue
        day['dt'] = dt
        day['d'] = dnum(dt)
        err = check(day, corpus_all)
        if not err:
            break
        last_err = err[:8]
        print('  第 %d 次校验没过：%s' % (attempt + 1, '；'.join(last_err)))
        time.sleep(3)
    else:
        print('三次都没过，今天不写。最后的问题：%s' % '；'.join(last_err))
        return 1

    c['days'] = [d for d in c['days'] if d['dt'] != dt] + [day]
    c['days'].sort(key=lambda x: x['dt'])
    c['days'] = [d for d in c['days'] if d['dt'] <= dt][-60:]
    c['updated'] = dt
    json.dump(c, open('content.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    plan.record(c['days'])
    print('已写入 %s（第 %d 天），考点 %s %s' % (dt, day['d'], pid, name))
    return 0


if __name__ == '__main__':
    sys.exit(main())
