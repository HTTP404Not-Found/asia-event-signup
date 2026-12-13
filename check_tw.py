#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
簡體字／中國用語掃描器（作業 2A 交件前自我檢查）

用法：
    python3 check_tw.py                 # 扫預設檔案
    python3 check_tw.py a.html b.md     # 扫指定檔案

為什麼用 zhconv 而不是手刻清單：
    手刻清單一定会漏。我就漏過「显、标、试、贴、兴、感」。
    改用 zhconv 把全文转成繁體後逐字比對，只要兩边不同就是简體字。
"""
import sys, os
import zhconv

# 中國用語 → 臺灣用語（词彙层級，zhconv 抓不到）
CN_TERMS = {
    '網絡': '網路', '程序': '程式', '軟件': '軟體', '數據': '資料',
    '默認': '預設', '線程': '執行緒', '硬件': '硬體', '接口': '介面',
    '算法': '演算法', '視頻': '影片', '內存': '記憶體', '光盤': '光碟',
    '鼠標': '滑鼠', '打印': '列印', '調試': '除錯', '服務器': '伺服器',
    '客戶端': '用戶端', '質量': '品質', '字段': '欄位', '控件': '控制項',
    '全局': '全域', '異常': '例外', '滾動': '捲動', '因特網': '網路',
    '軟盤': '磁碟', '打印機': '列表機', '程序員': '程式設計師',
    '优先级': '優先順序', '缓冲': '緩衝',
}

# 白名單：zhconv 会把这些字当成简化字，但它们在繁體中文里也是正字
# （例：羣 是 群 的异体字，两者在臺灣都通用）
WHITELIST = {'群'}

FOREIGN = None  # 延遲 import


def _simplified_run(text, idx, ch):
    """把命中字元向兩侧扩充成「连续简體字串」。

    为什么需要：比對是逐字做的，所以「网络→網路」里的「网」
    后面紧接的是「络」而不是箭头。只有扩充成整串才看得到箭头。
    """
    start = idx
    while start > 0 and _is_simplified(text[start - 1]):
        start -= 1
    end = idx + len(ch)
    while end < len(text) and _is_simplified(text[end]):
        end += 1
    return text[start:end], start


def _is_simplified(ch):
    return zhconv.convert(ch, 'zh-hant') != ch and ch not in WHITELIST


def is_citation(text, idx, word):
    """判断这处是不是「规则原文在引用被禁字形」。

    例如「嚴禁出現簡體字：网络→網路」里的「网络」是刻意寫出来当反例的，
    不是真的用错字。判断方式：整串简體字后面紧接著箭头。
    """
    run, start = _simplified_run(text, idx, word)
    tail = text[start + len(run): start + len(run) + 1]
    return tail in ('→', '->', '=>')


def find_simplified(text):
    """回傳 {简體字: 繁體字}。用 zhconv 转全文後逐字比對。"""
    trad = zhconv.convert(text, 'zh-hant')
    diffs = {}
    if len(trad) == len(text):
        for a, b in zip(text, trad):
            if a != b and a not in diffs and a not in WHITELIST:
                # 只收「单字替换」，排除长度变化的片语转换
                diffs[a] = b
    else:
        # 长度不同（有片语级转换）：改用字频差集
        from collections import Counter
        ca, cb = Counter(text), Counter(trad)
        for ch in set(ca) | set(cb):
            if ca.get(ch, 0) != cb.get(ch, 0):
                diffs.setdefault(ch, '?')
    return diffs


def scan(text):
    hits = []
    for bad, good in find_simplified(text).items():
        idx = 0
        while True:
            idx = text.find(bad, idx)
            if idx == -1:
                break
            if not is_citation(text, idx, bad):
                hits.append((bad, good))
                break
            idx += 1
    for cn, tw in CN_TERMS.items():
        if cn in text and cn != tw:
            idx = 0
            while True:
                idx = text.find(cn, idx)
                if idx == -1:
                    break
                if not is_citation(text, idx, cn):
                    hits.append((cn, tw))
                    break
                idx += 1
    return hits


def report(path, text, show=6):
    hits = scan(text)
    name = os.path.basename(path)
    if not hits:
        print(f'  ✅ {name}')
        return 0
    print(f'  ❌ {name}：{len(hits)} 種問題')
    for bad, good in hits:
        idx = text.find(bad)
        s = max(0, idx - 22)
        ctx = text[s:idx + len(bad) + 22].replace('\n', '⏎')
        print(f'      「{bad}」→「{good}」 ×{text.count(bad)}   …{ctx}…')
    if len(hits) > show:
        print(f'      …还有 {len(hits)-show} 種')
    return len(hits)


def main():
    args = sys.argv[1:]
    paths = args or [
        '/home/ubuntu/hw2a/Code.gs',
        '/home/ubuntu/hw2a/index.html',
        '/home/ubuntu/hw2a/test_code_gs.js',
        '/home/ubuntu/hw2b/repo/Code.gs',
        '/home/ubuntu/hw2b/作業2B_繳交單.md',
    ]
    print('簡體字／中國用語掃描（zhconv 逐字比對）')
    print('=' * 62)
    total = 0
    for p in paths:
        if not os.path.exists(p):
            print(f'  ⚠ 找不到 {p}')
            continue
        text = open(p, encoding='utf-8', errors='replace').read()
        total += report(p, text)
    print('=' * 62)
    print(f'總計 {total} 種問題 → ' + ('✅ 可交件' if total == 0 else '❌ 需修後再扫'))
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
