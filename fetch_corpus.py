# -*- coding: utf-8 -*-
"""抓政府网原文，提取正文存 corpus/。用法：python fetch_corpus.py [名称]"""
import re, os, sys, urllib.request

SRC = [
    ('01-十五五建议', 'https://www.gov.cn/zhengce/202510/content_7046050.htm'),
    ('02-二十大报告', 'https://www.gov.cn/xinwen/2022-10/25/content_5721685.htm'),
    ('03-三中全会决定', 'https://www.gov.cn/yaowen/liebiao/202407/content_6963409.htm'),
]

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')


def fetch(url, tries=2):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            raw = urllib.request.urlopen(req, timeout=45).read()
            for enc in ('utf-8', 'gbk'):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    continue
            return raw.decode('utf-8', 'ignore')
        except Exception as e:
            last = e
    raise last


def paragraphs(html):
    """从正文容器里按 <p> 取段，容器找不到就退回全文。"""
    start = html.find('id="UCAP-CONTENT"')
    if start < 0:
        start = html.find('class="pages_content"')
    seg = html[start:] if start > 0 else html
    cut = seg.find('id="pagination"')
    if cut > 0:
        seg = seg[:cut]
    ps = re.findall(r'(?is)<p[^>]*>(.*?)</p>', seg)
    out = []
    for x in ps:
        t = re.sub(r'(?s)<[^>]+>', '', x)
        t = re.sub(r'[ \t\r\n\u3000]+', ' ', t).strip()
        for a, b in [('&nbsp;', ' '), ('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'),
                     ('&quot;', '"'), ('&ldquo;', '“'), ('&rdquo;', '”'), ('&mdash;', '—')]:
            t = t.replace(a, b)
        if len(t) > 4:
            out.append(t)
    return out


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs('corpus', exist_ok=True)
    for name, url in SRC:
        if only and only not in name:
            continue
        try:
            paras = paragraphs(fetch(url))
            body = '\n\n'.join(paras)
            open('corpus/%s.txt' % name, 'w', encoding='utf-8').write(body)
            print('%-14s %3d 段 %6d 字' % (name, len(paras), len(body)))
        except Exception as e:
            print('%-14s 失败：%s' % (name, e))


if __name__ == '__main__':
    main()
