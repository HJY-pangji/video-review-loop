"""참고 링크(유튜브·인스타·웹페이지)의 해당 구간만 받아 재고, references/에 메모로 저장한다. /watch가 없을 때 쓰는 경로.

  python tools/ref_link.py <링크> --at 1:23-1:40 --focus 자막,컷 [--note "리뷰 메모 원문"]
  --at 하나만 주면 그 시각부터 10초, 안 주면 처음 30초

규칙(CLAUDE.md yt-dlp): 사용자가 준 링크만 한 번에 하나, 720p 이하, 로그인·쿠키 없이. 받은 영상은 references/(git 제외)에만 둔다.
결과: references/<제목>_<구간>.mp4, 같은 이름의 .md(메모), _sheet.jpg(1초마다 미리보기)
받지 못하면(웹페이지·로그인 필요 등) 실패 사유를 담은 메모만 남기고 끝낸다: 웹페이지는 직접 읽고, 인스타 등은 사용자에게 화면 녹화 첨부를 부탁한다.
"""
import argparse, re, subprocess, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from reviewloop.paths import ROOT, run
from reviewloop.engine import loudness
from style_guide import probe, scenes, caption_band, CUT

REFS = ROOT / 'references'


def secs(s):
    """'1:23', '83', '1분 23초', '1:02:03' → 초"""
    s = s.strip()
    m = re.fullmatch(r'(?:(\d+)\s*분)?\s*(?:(\d+(?:\.\d+)?)\s*초)?', s)
    if m and any(m.groups()): return int(m[1] or 0) * 60 + float(m[2] or 0)
    return sum(float(x) * 60 ** k for k, x in enumerate(reversed(s.split(':'))))


def window(at):
    parts = [p for p in re.split(r'\s*[-~]\s*', at or '') if p.strip()]
    if not parts: return 0.0, 30.0
    a = secs(parts[0]); b = secs(parts[1]) if len(parts) > 1 else a + 10
    if b <= a: sys.exit(f'구간 끝이 시작보다 빠릅니다: {at}')
    return a, b


def color(f):
    """1초마다 화면 평균: 밝기(0~255), 채도(0~1), 평균색"""
    raw = run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', 'fps=1,scale=64:-2', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.float32)
    if not len(px): return None
    mx, mn = px.max(axis=1), px.min(axis=1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    return px.mean(), sat.mean(), '#%02x%02x%02x' % tuple(int(c) for c in px.mean(axis=0))


def mmss(t): return f'{int(t // 60)}:{t % 60:04.1f}'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('url'); ap.add_argument('--at', default=''); ap.add_argument('--focus', default=''); ap.add_argument('--note', default='')
    a = ap.parse_args()
    if not re.match(r'https?://\S+$', a.url): sys.exit('http(s) 링크만 받습니다')
    s, e = window(a.at); focus = [x for x in re.split(r'[,\s]+', a.focus) if x]; REFS.mkdir(exist_ok=True)
    tag = f'{int(s)}-{int(e)}s'
    # 로그인·쿠키 옵션 없이, 720p 이하, 해당 구간만
    r = subprocess.run(['yt-dlp', '--no-playlist', '-f', 'bv*[height<=720]+ba/b[height<=720]', '--download-sections', f'*{s}-{e}',
                        '-o', str(REFS / f'%(title).50s_{tag}.%(ext)s'), '--print', 'after_move:filepath', '--merge-output-format', 'mp4', a.url],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=str(ROOT))
    head = [f'# 참고 링크 메모', '', f'- 링크: {a.url}', f'- 구간: {mmss(s)} ~ {mmss(e)}' + (f' (입력: {a.at})' if a.at else ' (구간 미지정)'),
            f'- 참고할 것: {", ".join(focus) or "(지정 안 함)"}', f'- 날짜: {date.today()}'] + ([f'- 리뷰 메모: {a.note}'] if a.note else [])
    path = (r.stdout.strip().splitlines() or [''])[-1]
    if r.returncode or not path or not Path(path).exists():
        err = (r.stderr.strip().splitlines() or ['알 수 없는 오류'])[-1]
        md = REFS / f'링크실패_{re.sub(r"[^0-9A-Za-z]+", "_", a.url)[-40:]}_{tag}.md'
        md.write_text('\n'.join(head + ['', '## 받기 실패', '', f'- {err}', '- 웹페이지면 직접 읽어서 이 메모에 정리한다. 인스타 등 로그인이 필요한 곳이면 로그인을 연결하지 말고, 사용자에게 화면 녹화를 📎로 첨부해 달라고 부탁한다.', '']), encoding='utf-8')
        print('받지 못했습니다:', err, '\n메모만 저장:', md); sys.exit(2)
    f = Path(path); md = f.with_suffix('.md'); sheet = f.with_name(f.stem + '_sheet.jpg')
    dur, w, h = probe(f); sc = scenes(f); cuts = [t for t, x in sc if x >= CUT]
    lens = [b - a_ for a_, b in zip([0.0] + cuts, cuts + [dur]) if b - a_ > 0.05]
    band = caption_band(f); col = color(f); I, lra, pk = loudness(str(f))
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(f), '-vf', 'fps=1,scale=-2:240,tile=6x' + str(max(1, -(-int(dur) // 6))), '-frames:v', '1', str(sheet)])
    L = head + [f'- 받은 파일: references/{f.name} ({w}x{h}, {dur:.1f}초)', '', '## 잰 것 (숫자는 측정값)', '',
                f'- 컷: {len(lens)}개, 평균 {sum(lens) / len(lens):.2f}초 (짧게 {min(lens):.2f} ~ 길게 {max(lens):.2f})' if lens else '- 컷: 측정 안 됨',
                f'- 컷 시각(구간 기준): {", ".join(f"{t:.1f}" for t in cuts) or "없음"}',
                f'- 자막 띠: 화면 위에서 {band[0]}% 위치, 높이 {band[1]}%, 글자색 {band[2]}' if band else '- 자막 띠: 찾지 못함 (자막이 없거나 매번 위치가 다름)',
                f'- 색감: 밝기 {col[0]:.0f}/255, 채도 {col[1]:.2f}, 평균색 {col[2]}' if col else '- 색감: 측정 안 됨',
                f'- 음량: {I} LUFS, 피크 {pk} dB (음악 유무·종류는 들어 보고 판단)', f'- 미리보기: references/{sheet.name} (1초마다 한 칸)', '',
                '## 관찰 (미리보기를 열어 "참고할 것"을 눈으로 확인하고 적는다)', '', *[f'- {x}: ' for x in focus or ['전체']], '']
    md.write_text('\n'.join(L), encoding='utf-8'); print('저장:', md, '\n미리보기:', sheet)


if __name__ == '__main__':
    main()
