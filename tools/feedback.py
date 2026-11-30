"""리뷰 페이지에서 남긴 메모(JSON)를 읽고, 반영한 항목에 체크 표시를 한다. 반영할 때마다 취향 기록부에 자동으로 적는다.

  python tools/feedback.py list                         가장 최근 메모 파일의 대기 항목
  python tools/feedback.py list --all                   반영된 항목까지
  python tools/feedback.py done <id> "무엇을 어떻게 고쳤는지" --in example_v2_1080p.mp4 [--cat 자막] [--scene S03]
  python tools/feedback.py note <id> "반영하지 못한 이유 또는 되묻는 질문"     (대기 상태 유지)
  --file <경로> 로 다른 메모 파일을 지정할 수 있다.

  python tools/feedback.py taste                        기록부 → guides/taste_profile.md 다시 쓰기 (확정/임시)
  python tools/feedback.py confirm <기록 번호> [--version v0.2]   사용자가 "규칙으로 해"라고 한 임시 항목 확정 (가이드에 넣었으면 버전)
  python tools/feedback.py trend                        편마다 👎 개수 추세, 5편마다 정리 알림

규칙: id, t, time, text는 절대 바꾸지 않는다. 파일을 통째로 다시 쓰지 말고 이 도구로만 고친다.
참고 사진: 메모에 "참고 사진"이 붙어 있으면 사용자가 "이렇게 해 달라"며 보낸 예시다.
  반영하기 전에 출력된 경로의 사진을 반드시 열어 보고, 그 모습(자막 모양·색·위치, 효과, 구도 등)에 맞춘다.
삽입할 자료: 사용자가 그 장면에 넣어 달라는 사진·영상. 얼굴 가리지 않기·쇼츠 버튼 자리 피하기 규칙을 똑같이 지킨다.
  남이 만든 사진·영상(캡처, 다운로드 이미지 등)으로 보이면 넣지 말고 참고로만 쓰며, 애매하면 사용자에게 확인한다.
참고 링크: tools/ref_link.py로 해당 구간만 분석해 references/에 메모로 저장한 뒤 반영한다.
"""
import argparse, csv, json, os, re, shutil, sys
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from reviewloop.paths import REVIEW, ROOT

GUIDES = Path(os.environ.get('REVIEWLOOP_GUIDES') or ROOT / 'guides')     # 시험할 때만 바꾼다
LOG, PROFILE, EXAMPLES = GUIDES / 'feedback_log.csv', GUIDES / 'taste_profile.md', GUIDES / 'examples'
COLS = ['날짜', '편', '장면/시간', '분류', '판정', '메모 원문', '첨부 경로·링크', '반영 여부', '같은 유형 누적 횟수', '승격된 가이드 버전']
CATS = ['자막', '컷', '속도', '음악', '효과음', '색감', '구도', '삽입자료', '기타']
KEYWORDS = [('효과음', '효과음|사운드|띵|뿅|sfx'), ('음악', '음악|bgm|브금|노래'), ('자막', '자막|글자|폰트|글씨|문구|타이틀'),
            ('색감', '색감|색|밝기|어둡|채도|톤|보정'), ('속도', '속도|빠르|느리|템포|길어|짧아|늘어'), ('컷', '컷|자르|잘라|전환|편집점|넘어가'),
            ('구도', '구도|줌|확대|크롭|화면 위치|각도|얼굴')]
VERDICT = {'good': '좋음', 'fix': '고침', 'hold': '보류'}
ALWAYS = re.compile('항상|절대|무조건|매번|언제나')


def guess_cat(it):
    if it.get('cat') in CATS: return it['cat']
    if any(a.get('use') == '삽입' for a in it.get('attachments') or []): return '삽입자료'
    t = it.get('text', '').lower()
    return next((c for c, pat in KEYWORDS if re.search(pat, t)), '기타')


def read_log():
    if not LOG.exists(): return []
    with LOG.open(encoding='utf-8-sig', newline='') as fh: return list(csv.DictReader(fh))


def write_log(rows):
    GUIDES.mkdir(parents=True, exist_ok=True); tmp = LOG.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8-sig', newline='') as fh:      # 엑셀에서 한글이 깨지지 않게 BOM
        w = csv.DictWriter(fh, COLS); w.writeheader(); w.writerows(rows)
    os.replace(tmp, LOG)


def attach_lists(it, base):
    """(참고 사진, 삽입할 자료, 참고 링크) — 예전 메모의 refs도 참고 사진으로 읽는다"""
    atts = it.get('attachments') or []
    refs = [a['path'] for a in atts if a.get('use') != '삽입'] or list(it.get('refs') or [])
    ins = [a for a in atts if a.get('use') == '삽입']
    return [(base / p).resolve() for p in refs], [((base / a['path']).resolve(), a) for a in ins], it.get('links') or []


def log_item(it, d, f, cat, scene):
    """반영한 메모 한 줄을 기록부에 적는다. 참고 사진은 guides/examples/에 복사해 연결한다"""
    rows = read_log(); ep = Path(d.get('video') or f.stem).stem
    refs, ins, links = attach_lists(it, f.parent); paths = []
    for k, rp in enumerate(refs, 1):
        if not rp.exists(): continue
        EXAMPLES.mkdir(parents=True, exist_ok=True); dst = EXAMPLES / f'{ep}_{it["id"]}_{k}{rp.suffix.lower()}'
        shutil.copy2(rp, dst); paths.append('examples/' + dst.name)
    paths += [f'삽입:{p}' for p, _ in ins] + [l['url'] + (f' ({l["at"]})' if l.get('at') else '') for l in links]
    verdict = VERDICT.get(it.get('verdict') or 'fix')
    n = 1 + sum(r['분류'] == cat and r['판정'] == verdict for r in rows)
    rows.append({'날짜': datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d'), '편': ep,
                 '장면/시간': ' '.join(x for x in (scene, it['time']) if x), '분류': cat, '판정': verdict, '메모 원문': it['text'],
                 '첨부 경로·링크': ' | '.join(paths), '반영 여부': '반영' if verdict == '고침' else '기록', '같은 유형 누적 횟수': n, '승격된 가이드 버전': ''})
    write_log(rows); return n


def groups(rows):
    """(판정, 분류)별로 묶고 확정/임시를 가른다. 확정: 2회 이상, '항상/절대' 메모, 사용자 확인(승격 칸)"""
    g = {}
    for i, r in enumerate(rows, 1): g.setdefault((r['판정'], r['분류']), []).append((i, r))
    out = []
    for (v, c), rs in g.items():
        sure = any(r['승격된 가이드 버전'] for _, r in rs) or (v != '보류' and (len(rs) >= 2 or any(ALWAYS.search(r['메모 원문']) for _, r in rs)))
        out.append(dict(verdict=v, cat=c, rows=rs, sure=sure))
    return out


def taste():
    rows = read_log(); G = groups(rows); now = datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')
    L = ['# 취향 프로필', '', f'`tools/feedback.py taste`가 `feedback_log.csv`({len(rows)}줄)로 만든 파일 ({now}). 직접 고치지 말고 기록부·confirm으로 바꾼다.',
         '편집 전에 최신 편집 가이드와 함께 읽는다. 지금 받은 지시가 이 프로필과 다르면 지금 지시를 따르고, 프로필을 고칠지 한 줄로 묻는다.', '',
         '확정 기준: 같은 유형 2회 이상, "항상/절대" 메모 1회, 또는 사용자가 확인함. 임시는 확정 전에 "이걸 규칙으로 할까요?"라고 한 줄 묻는다.', '']

    def entry(x):
        rs = x['rows']; head = f'- **{x["cat"]}** ({len(rs)}회): {rs[-1][1]["메모 원문"]}'
        promo = sorted({r['승격된 가이드 버전'] for _, r in rs if r['승격된 가이드 버전']})
        if promo: head += f'  _(확인: {", ".join(promo)})_'
        if not x['sure']: head += f'  → 이걸 규칙으로 할까요? (`feedback.py confirm {rs[-1][0]}`)'
        out = [head]
        for i, r in rs:
            ex = [p for p in r['첨부 경로·링크'].split(' | ') if p.startswith('examples/')]
            out.append(f'  - 근거 #{i}: {r["편"]} · {r["장면/시간"]} · "{r["메모 원문"]}"' + ''.join(f' [예시]({p})' for p in ex))
        return out
    for title, pick in (('유지할 스타일', lambda x: x['sure'] and x['verdict'] == '좋음'),
                        ('피할 것', lambda x: x['sure'] and x['verdict'] == '고침'),
                        ('임시', lambda x: not x['sure'])):
        L += [f'## {title}', '']; items = [x for x in G if pick(x)]
        L += sum((entry(x) for x in items), []) or ['- (아직 없음)']; L.append('')
    GUIDES.mkdir(parents=True, exist_ok=True); PROFILE.write_text('\n'.join(L), encoding='utf-8')
    print(f'{PROFILE} 갱신: 확정 {sum(x["sure"] for x in G)} / 임시 {sum(not x["sure"] for x in G)}')
    for x in G:
        if not x['sure']: print(f'  임시 → 물어볼 것: [{x["verdict"]}·{x["cat"]}] {x["rows"][-1][1]["메모 원문"][:40]}  (confirm {x["rows"][-1][0]})')


def trend():
    rows = read_log(); eps = list(dict.fromkeys(r['편'] for r in rows))
    if not eps: return print('기록이 없습니다:', LOG)
    print('편마다 판정 개수 (👎 고침이 줄면 취향을 잘 배우는 중)')
    prev = None
    for e in eps:
        c = Counter(r['판정'] for r in rows if r['편'] == e); bad = c['고침']
        arrow = '' if prev is None else (' ↓' if bad < prev else ' ↑' if bad > prev else ' →')
        print(f'  {e}: 👎 {bad}{arrow}  👍 {c["좋음"]}  ⏸ {c["보류"]}'); prev = bad
    if len(eps) % 5 == 0:
        G = groups(rows)
        print(f'\n{len(eps)}편 도달: 프로필·가이드 정리안을 사용자에게 보여 주고 확인받은 뒤 반영한다.')
        for x in G:
            promo = any(r['승격된 가이드 버전'].startswith('v') for _, r in x['rows'])
            if x['sure'] and not promo: print(f'  가이드 승격 후보: [{x["verdict"]}·{x["cat"]}] {x["rows"][-1][1]["메모 원문"][:50]} ({len(x["rows"])}회)')
            if not x['sure']: print(f'  임시(확정 또는 삭제 물어볼 것): [{x["verdict"]}·{x["cat"]}] {x["rows"][-1][1]["메모 원문"][:50]}')


def confirm(n, version):
    rows = read_log()
    if not 1 <= n <= len(rows): sys.exit(f'그런 기록 번호가 없습니다: {n} (1~{len(rows)})')
    rows[n - 1]['승격된 가이드 버전'] = version or '확인'; write_log(rows)
    print(f'확정: #{n} [{rows[n-1]["판정"]}·{rows[n-1]["분류"]}] {rows[n-1]["메모 원문"][:40]} → {version or "확인"}'); taste()


ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['list', 'done', 'note', 'taste', 'trend', 'confirm']); ap.add_argument('id', nargs='?'); ap.add_argument('reply', nargs='?')
ap.add_argument('--in', dest='fixed_in'); ap.add_argument('--file'); ap.add_argument('--all', action='store_true')
ap.add_argument('--cat', choices=CATS); ap.add_argument('--scene', default=''); ap.add_argument('--version'); a = ap.parse_args()
if a.cmd == 'taste': taste(); sys.exit()
if a.cmd == 'trend': trend(); sys.exit()
if a.cmd == 'confirm':
    if not (a.id or '').isdigit(): sys.exit('기록 번호가 필요합니다 (taste 출력의 #번호)')
    confirm(int(a.id), a.version); sys.exit()
if a.file: f = Path(a.file)
else:
    if not REVIEW: sys.exit('config.json에 review_dir이 없습니다')
    fs = sorted((REVIEW / '피드백').glob('*.json'), key=lambda p: p.stat().st_mtime)
    if not fs: sys.exit('메모 파일이 없습니다: ' + str(REVIEW / '피드백'))
    f = fs[-1]
d = json.loads(f.read_text(encoding='utf-8')); items = d.get('items', [])
if a.cmd == 'list':
    print(f'{f.name}  (영상: {d.get("video")}, 대기 {sum(i["status"] != "done" for i in items)} / 전체 {len(items)})')
    for i in items:
        if i['status'] == 'done' and not a.all: continue
        vd = {'good': '  👍 좋음(유지할 것, 기록만)', 'hold': '  ⏸ 보류(기록만)'}.get(i.get('verdict'), '')
        print(f'\n[{i["id"]}] {i["time"]} ({i["t"]}초)  {"✓ 반영됨" if i["status"] == "done" else "대기"}' + vd + f'  분류: {guess_cat(i)}' + ('' if i.get('cat') else '(자동)')
              + ('  ← 다시 요청됨' if i.get('reopened') and i['status'] != 'done' else ''))
        print('  메모: ' + i['text'].replace('\n', '\n        '))
        if i.get('caption'): print('  그 시점 자막: ' + i['caption'])
        refs, ins, links = attach_lists(i, f.parent)
        for rp in refs:
            print('  참고 사진(이렇게 해 달라는 예시, 열어 볼 것): ' + str(rp) + ('' if rp.exists() else '  ← 파일 없음'))
        for rp, x in ins:
            print(f'  삽입할 자료(영상에 넣을 것, {x.get("how", "방식 미정")}' + (f', {x["sec"]}초' if x.get('sec') is not None else '') + '): '
                  + str(rp) + ('' if rp.exists() else '  ← 파일 없음'))
        if ins: print('    ※ 얼굴·쇼츠 버튼 자리 피하기. 남이 만든 사진·영상이면 넣지 말고 참고로만, 애매하면 사용자에게 확인')
        for l in links:
            print(f'  참고 링크(분석할 것): {l["url"]}' + (f'  구간 {l["at"]}' if l.get('at') else '') + (f'  참고할 것: {",".join(l["focus"])}' if l.get('focus') else ''))
            print(f'    → python tools/ref_link.py "{l["url"]}"' + (f' --at "{l["at"]}"' if l.get('at') else '') + (f' --focus {",".join(l["focus"])}' if l.get('focus') else ''))
        if i.get('reply'): print('  이전 답: ' + i['reply'])
    sys.exit()
if not a.id or not a.reply: sys.exit('id와 답글이 필요합니다')
it = next((i for i in items if i['id'] == a.id), None)
if not it: sys.exit('그런 id가 없습니다: ' + a.id)
now = datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
it['reply'] = a.reply
if a.cmd == 'done': it['status'] = 'done'; it['done_at'] = now; it['fixed_in'] = a.fixed_in
d['updated'] = now
tmp = f.with_suffix('.tmp'); tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'); os.replace(tmp, f)
print(('반영됨으로 표시: ' if a.cmd == 'done' else '답글만 기록(대기 유지): ') + f'[{it["id"]}] {it["time"]} {it["text"][:30]}')
if a.cmd == 'done':
    cat = a.cat or guess_cat(it); n = log_item(it, d, f, cat, a.scene)
    print(f'기록부에 추가: {LOG.name}  [{VERDICT.get(it.get("verdict") or "fix")}·{cat}] 같은 유형 {n}회' + ('  → taste로 프로필 갱신' if n >= 2 or ALWAYS.search(it['text']) else ''))
