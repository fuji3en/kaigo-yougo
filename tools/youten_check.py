#!/usr/bin/env python3
"""要点チェック（youten-check.json）の追加と検査。

  python3 tools/youten_check.py list              もう載っている問題Noを表示
  python3 tools/youten_check.py show 5 8          問題の全文・選択肢・正解・解説・入る場所を表示
  python3 tools/youten_check.py add new.json      追加（検査に通ったときだけ保存）
  python3 tools/youten_check.py verify            全体を検査

new.json は配列。1件の形：
 {"no":5, "date":"2026-12-21",
  "trap_ja":"まちがえやすい所", "trap_si":"そのシンハラ語",
  "point_ja":"正しい覚え方",   "point_si":"そのシンハラ語",
  "mark":["教科書の本文の言葉", ...]}
mark は、教科書の本文で赤文字にする所。show で出る「教科書の本文」の行から、その行だけに
ある言葉をそのまま写す（1〜4か所）。合う所がなければ [] にする（説明だけが項目の終わりに出る）。
ふりがなは {漢字|かんじ} と書く。_ja の漢字には必ずふりがなを付ける。
置き場所（sec）は問題Noから自動で決まる。HTMLタグは使えない。
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'youten-check.json')
TEXT = ('trap_ja', 'trap_si', 'point_ja', 'point_si')
KANJI = re.compile(r'[\u3400-\u9fff々]')
RUBY = re.compile(r'\{([^{}|]+)\|([ぁ-ゖァ-ヺー]+)\}')
SINHALA = re.compile(r'[\u0d80-\u0dff]')


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as f:
        return f.read()


def book():
    h = read('index.html')
    qs = json.loads(re.search(r'id="mq">(.*?)</script>', h, re.S).group(1))['qs']
    yref = json.loads(re.search(r'var YREF = (\[\[.*?\]\]);', h).group(1))
    return qs, yref


def section(no, yref):
    # 126以降（D1 試験の日本語）は「よくあるひっかけ」に入れる
    return '%s-%d' % tuple(yref[no - 1][:2]) if no <= len(yref) else 's12-2'


def lines(sec):
    """教科書のその項目の本文を、1行（li・p・表の1行）ずつ、ふりがなとシンハラ語を除いて返す。"""
    h = read('youten.html')
    a = h.index('<h3 id="%s"' % sec)
    a = h.index('</h3>', a) + 5
    ends = [x for x in (h.find('<h3 ', a), h.find('<p class="totop"', a)) if x > 0]
    out = []
    for m in re.finditer(r'<(li|p|tr)\b[^>]*>(.*?)</\1>', h[a:min(ends)], re.S):
        t = ''.join(re.findall(r'<span class="ja">(.*?)</span>', m.group(2), re.S))
        t = re.sub(r'<[^>]+>', '', re.sub(r'<rt>.*?</rt>', '', t))
        if t.strip():
            out.append(t)
    return out


def load():
    return json.loads(read('youten-check.json'))


def check(items):
    qs, yref = book()
    ids = set(re.findall(r'<h3 id="(s\d+-\d+)"', read('youten.html')))
    errs, seen = [], set()
    for it in items:
        no = it.get('no')
        tag = '問題No %s: ' % no
        if type(no) is not int or not 1 <= no <= len(qs):
            errs.append(tag + '番号がアプリの問題にない')
            continue
        if no in seen:
            errs.append(tag + '二重に載っている')
        seen.add(no)
        if set(it) != {'no', 'date', 'sec', 'mark', *TEXT}:
            errs.append(tag + '項目の過不足 %s' % sorted(it))
            continue
        if it['sec'] != section(no, yref) or it['sec'] not in ids:
            errs.append(tag + '置き場所がちがう ' + str(it['sec']))
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', str(it['date'])):
            errs.append(tag + '日付の形がちがう')
        if not isinstance(it['mark'], list) or len(it['mark']) > 4:
            errs.append(tag + 'mark は4か所までの配列にする')
        elif it['sec'] in ids:
            body = lines(it['sec'])
            for w in it['mark']:
                n = sum(w in b for b in body) if isinstance(w, str) and w else 0
                if n != 1:
                    errs.append(tag + 'mark「%s」が本文の%d行にある（1行だけに合う言葉にする）' % (w, n))
        for k in TEXT:
            v = it[k]
            if not isinstance(v, str) or not v.strip():
                errs.append(tag + k + ' が空')
                continue
            rest = RUBY.sub('', v)
            if re.search(r'[<>{}|]', rest):
                errs.append(tag + k + ' に使えない記号、またはふりがなの書き方のまちがい')
            if k.endswith('_ja') and KANJI.search(rest):
                errs.append(tag + k + ' にふりがなのない漢字: ' + ''.join(KANJI.findall(rest)))
            if k.endswith('_si') and not SINHALA.search(v):
                errs.append(tag + k + ' がシンハラ語でない')
            if re.search(r'[ァ-ヺー]{2,}さん', RUBY.sub(r'\1', v)):
                errs.append(tag + k + ' に人の名前らしい言葉（公開ページなので禁止）')
            if len(RUBY.sub(r'\1', v)) > 260:
                errs.append(tag + k + ' が長すぎる（260字まで）')
    return errs


def main(a):
    cmd = a[0] if a else ''
    if cmd == 'list':
        print(sorted(i['no'] for i in load()['items']))
    elif cmd == 'show':
        qs, yref = book()
        plain = lambda s: re.sub(r'<ruby>(.*?)<rt>.*?</rt></ruby>', r'\1', s)
        for no in map(int, a[1:]):
            q = qs[no - 1]
            print('■ No %d（%s）→ %s' % (no, q[0], section(no, yref)))
            print(plain(q[2]))
            for i, o in enumerate(q[3], 1):
                print(' %s%d. %s' % ('◎' if i == q[4] + 1 else '　', i, plain(o)))
            print('解説:', q[5], '\nSI:', q[6])
            print('教科書の本文:')
            for b in lines(section(no, yref)):
                print('  ・' + b)
            print()
    elif cmd == 'add':
        d = load()
        yref = book()[1]
        with open(a[1], encoding='utf-8') as f:
            new = json.load(f)
        for it in new:
            if type(it.get('no')) is int and it['no'] > 0:
                it['sec'] = section(it['no'], yref)
        d['items'] += new
        errs = check(d['items'])
        if errs:
            sys.exit('保存していません。\n' + '\n'.join(errs))
        if new:
            d['updated'] = max(i['date'] for i in d['items'])
        with open(DATA, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('追加 %d件、合計 %d件' % (len(new), len(d['items'])))
    elif cmd == 'verify':
        errs = check(load()['items'])
        sys.exit('\n'.join(errs)) if errs else print('問題なし')
    else:
        sys.exit(__doc__)


main(sys.argv[1:])
