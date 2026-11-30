"""렌더링 전 자가 점검표. 편집 가이드 + 확정 취향 + 삽입 자료가 대본에 반영됐는지 표로 만든다.

  python tools/precheck.py episodes/ep1.py             drafts/ep1/점검표.md 만들기 (이미 적어 둔 판정·메모는 유지)
  python tools/precheck.py episodes/ep1.py --verify    위반이나 빈칸(□)이 있으면 실패(종료 코드 1) → 고친 뒤 다시

판정은 통과 / 위반 / 해당 없음. 기계로 잴 수 있는 것(자막 쇼츠 자리, 삽입 자료가 대본에 있는지)은 자동으로 채우고,
나머지는 □로 두어 편집 담당이 대본·시안을 보고 직접 채운다. 위반이 하나라도 있으면 렌더링하지 않는다.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from reviewloop.paths import REVIEW, ROOT
from draft import SAFE, CAP_Y, CAP_SIZE, H

GUIDES = ROOT / 'guides'
OK, BAD, NA, TODO = '통과', '위반', '해당 없음', '□'


def latest_guide():
    gs = sorted(GUIDES.glob('편집가이드_v*.md'), key=lambda p: [int(x) for x in re.findall(r'\d+', p.stem)])
    return gs[-1] if gs else None


def bullets(md, want=None):
    """'## 제목' 아래의 '- ' 줄. want가 있으면 제목에 그 말이 든 섹션만"""
    out, sec = [], ''
    for line in md.splitlines():
        if line.startswith('#'): sec = line.lstrip('#').strip()
        elif line.startswith('- ') and (not want or any(w in sec for w in want)): out.append((sec, line[2:].strip()))
    return out


def inserts(ep):
    """리뷰 폴더 메모에서 이 편의 삽입 자료"""
    if not REVIEW or not (REVIEW / '피드백').is_dir(): return []
    out = []
    for f in sorted((REVIEW / '피드백').glob(f'{ep}*.json')):
        try: items = json.loads(f.read_text(encoding='utf-8')).get('items', [])
        except (ValueError, OSError): continue
        for it in items:
            for at in it.get('attachments') or []:
                if at.get('use') == '삽입': out.append((it, at, f.parent / at['path']))
    return out


def rows(ep_path):
    ep = ep_path.stem; src = ep_path.read_text(encoding='utf-8'); R = []
    top, bot = SAFE['top'], H - SAFE['bottom']; a, b = CAP_Y - CAP_SIZE, CAP_Y + CAP_SIZE
    R.append(('자막이 쇼츠 버튼 자리(위 13%·아래 25%)를 피한다', '화면 규칙', OK if top <= a and b <= bot else BAD, f'자막 {a}~{b}px, 허용 {top}~{bot}px (draft.py 기준)'))
    R.append(('자막 크기·위치가 처음부터 끝까지 같다', '화면 규칙', TODO, ''))
    R.append(('자막·글자·삽입 자료가 얼굴을 가리지 않는다', '화면 규칙', TODO, ''))
    g = latest_guide()
    if g:
        rules = bullets(g.read_text(encoding='utf-8'), ('규칙', '할 것', '하지 말', '권장')) or bullets(g.read_text(encoding='utf-8'))
        R += [(t, g.stem, TODO, '') for _, t in rules]
    else:
        R.append(('편집 가이드', '가이드 없음', NA, 'guides/편집가이드_v*.md 가 아직 없음'))
    tp = GUIDES / 'taste_profile.md'
    taste = [(s, t) for s, t in bullets(tp.read_text(encoding='utf-8'), ('유지할 스타일', '피할 것')) if t.startswith('**')] if tp.exists() else []
    R += [(re.sub(r'\s*_\(확인:.*?\)_', '', t), '취향·' + s, TODO, '') for s, t in taste]
    for it, at, p in inserts(ep):
        used = p.name in src or p.stem in src
        R.append((f'삽입 자료 {p.name} ({at.get("how", "방식 미정")}' + (f', {at["sec"]}초' if at.get('sec') is not None else '') + f') → {it["time"]}',
                  '리뷰 삽입 요청', OK if used else BAD, '대본에 있음 (얼굴·버튼 자리·남이 만든 자료인지 눈으로 확인)' if used else '대본에 아직 없음'))
    return R


def parse(md):
    old = {}
    for line in md.splitlines():
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        if len(c) == 5 and c[0].isdigit(): old[c[1]] = (c[3], c[4])
    return old


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('episode'); ap.add_argument('--verify', action='store_true'); a = ap.parse_args()
    ep = Path(a.episode); out = ROOT / 'drafts' / ep.stem / '점검표.md'
    if a.verify:
        if not out.exists(): sys.exit(f'점검표가 없습니다. 먼저 python tools/precheck.py {a.episode}')
        bad = [(k, v) for k, v in parse(out.read_text(encoding='utf-8')).items() if v[0] not in (OK, NA)]
        for k, v in bad: print(f'  {v[0]}: {k}  {v[1]}')
        if bad: print(f'렌더링 보류: 위반·빈칸 {len(bad)}개. 고친 뒤 점검표를 갱신하세요.'); sys.exit(1)
        return print('점검 통과: 렌더링해도 됩니다')
    old = parse(out.read_text(encoding='utf-8')) if out.exists() else {}
    R = [(t, s, j if j != TODO else old.get(t, (TODO, ''))[0], m or old.get(t, ('', ''))[1]) for t, s, j, m in rows(ep)]
    L = [f'# {ep.stem} 렌더링 전 점검표', '', '판정: 통과 / 위반 / 해당 없음. □는 직접 확인해 채운다. 위반이 있으면 고친 뒤 `--verify`가 통과해야 렌더링한다.', '',
         '| # | 항목 | 출처 | 판정 | 메모 |', '|---|---|---|---|---|']
    L += [f'| {i} | {t.replace("|", "/")} | {s} | {j} | {m.replace("|", "/")} |' for i, (t, s, j, m) in enumerate(R, 1)]
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text('\n'.join(L) + '\n', encoding='utf-8')
    n = {k: sum(r[2] == k for r in R) for k in (OK, BAD, NA, TODO)}
    print(f'저장: {out}\n  통과 {n[OK]} · 위반 {n[BAD]} · 해당 없음 {n[NA]} · 채울 것 {n[TODO]}')


if __name__ == '__main__':
    main()
