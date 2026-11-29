"""레퍼런스 영상 2~3개를 재서 편집 가이드 초안을 만든다.

  python tools/style_guide.py                 references/ 의 영상 최대 3개
  python tools/style_guide.py --n 2 --version 0.2
  python tools/style_guide.py --no-asr        받아쓰기 없이 (모델이 없을 때)

잰 것(숫자): 컷 길이, 처음 3초 컷 수·첫 대사 시각, 무음 구간, 음량, 자막 띠 위치·높이·색(화면 분석), 작은 화면 변화(줌/팝업 후보) 빈도.
추측: 자막 한 줄 글자 수(받아쓰기 길이로 대신), 음악 유무, 줌/팝업 구분, CTA 위치. 가이드에 "추측"으로 표시한다.
캡처: out/style/<영상>/ (git에 올리지 않음, tools/sheet.py 재사용). 받아쓰기: 기존 tools/transcribe.py 를 references 영상에 그대로 돌린다.
결과: guides/편집가이드_v<버전>.md (이미 있으면 --force 없이는 덮어쓰지 않음)
"""
import argparse, json, re, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from reviewloop.paths import ROOT, VIDEO_EXT, run
from reviewloop.engine import loudness

REFS, GUIDES = ROOT / 'references', ROOT / 'guides'
CUT, SMALL = 0.30, 0.08            # 장면 점수: 이 이상이면 컷, 그 사이면 줌/팝업 후보
CTA_WORDS = ('구독', '좋아요', '댓글', '알림', '팔로우', '저장', '공유', '링크', '프로필', '다음 편')


def probe(f):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=width,height,codec_type', '-of', 'json', str(f)],
            capture_output=True, text=True, encoding='utf-8')
    j = json.loads(r.stdout); v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    return float(j['format']['duration']), v['width'], v['height']


def scenes(f):
    """프레임마다 장면 변화 점수 → [(시각, 점수)]"""
    err = run(['ffmpeg', '-hide_banner', '-i', str(f), '-an', '-vf', f"scale=320:-2,select='gt(scene,{SMALL})',metadata=print", '-f', 'null', '-'],
              capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    return [(float(t), float(s)) for t, s in re.findall(r'pts_time:([0-9.]+)\s*\n.*?lavfi\.scene_score=([0-9.]+)', err)]


def silences(f, db):
    err = run(['ffmpeg', '-hide_banner', '-i', str(f), '-vn', '-af', f'silencedetect=n={db}dB:d=0.3', '-f', 'null', '-'],
              capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    return [float(x) for x in re.findall(r'silence_duration:\s*([0-9.]+)', err)]


def caption_band(f):
    """1초마다 화면을 읽어 가로 경계가 꾸준히 많은 띠(=자막 자리)를 찾는다. 반환: (중심 y%, 높이%, 색 hex) 또는 None"""
    w, h = 360, 640                                   # 비율만 쓰므로 세로 화면 크기로 맞춰 읽는다
    raw = run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', f'fps=1,scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)
    if not len(fr): return None
    g = fr.mean(axis=3); edge = np.abs(np.diff(g, axis=2)) > 60
    dens = edge.mean(axis=(0, 2))                     # 행마다 경계 비율 (전체 프레임 평균)
    hot = dens > max(0.04, np.median(dens) * 2.5)
    best, cur = (0, 0), None                          # 가장 긴 연속 구간 (2행 틈까지 이어 봄)
    for y in range(h):
        if hot[y]: cur = (cur[0], y) if cur and y - cur[1] <= 3 else (y, y)
        if cur and cur[1] - cur[0] > best[1] - best[0]: best = cur
    a, b = best
    if b - a < 6: return None
    band = fr[:, a:b + 1].reshape(-1, 3); lum = band.mean(axis=1)
    col = band[lum >= np.percentile(lum, 97)].mean(axis=0)
    return round((a + b) / 2 / h * 100, 1), round((b - a + 1) / h * 100, 1), '#%02x%02x%02x' % tuple(int(c) for c in col)


def captures(f, out):
    out.mkdir(parents=True, exist_ok=True); sheet = ROOT / 'out' / 'sheets' / (f.stem[:40] + '_0.jpg')   # tools/sheet.py 결과 이름
    for name, extra in (('full.jpg', []), ('first3s.jpg', ['--dur', '3', '--every', '0.5'])):      # 전체 24칸, 처음 3초
        run([sys.executable, str(ROOT / 'tools' / 'sheet.py'), str(f), *extra])
        if sheet.exists(): sheet.replace(out / name)
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(f), '-vf', f"select='gt(scene,{CUT})',scale=-2:240,tile=6x3", '-frames:v', '1', '-fps_mode', 'vfr',
         str(out.relative_to(ROOT) / 'cuts.jpg')])


def transcripts(files, use_asr):
    """기존 transcribe.py 를 references 영상에 돌린다 (원본 폴더 목록 대신 이 영상들만 보게 바꿔 끼움)"""
    tf = ROOT / 'private' / 'transcripts.json'
    if use_asr:
        try:
            import transcribe
            transcribe.all_videos = lambda: files
            argv, sys.argv = sys.argv, ['transcribe.py', '--all']
            try: transcribe.main()
            finally: sys.argv = argv
        except (SystemExit, ImportError) as e:
            print('받아쓰기를 건너뜁니다:', e)
    data = json.loads(tf.read_text(encoding='utf-8')) if tf.exists() else {}
    return {f.name: data.get(f.name) for f in files}


def analyze(f, tr):
    dur, w, h = probe(f)
    sc = scenes(f); cuts = [0.0] + [t for t, s in sc if s >= CUT] + [dur]
    lens = [b - a for a, b in zip(cuts, cuts[1:]) if b - a > 0.05]
    small = [t for t, s in sc if s < CUT]
    sil, sil50 = silences(f, -35), silences(f, -50)
    I, lra, pk = loudness(str(f))
    segs = (tr or {}).get('segs', [])
    return dict(name=f.name, dur=dur, w=w, h=h, cuts=len(lens), avg=st.mean(lens), med=st.median(lens), mn=min(lens), mx=max(lens),
                cuts3=sum(1 for t in cuts[1:-1] if t < 3), small_pm=len(small) / dur * 60,
                sil_n=len(sil), sil_sum=sum(sil), sil_max=max(sil, default=0), sil50=sum(sil50),
                lufs=I, lra=lra, peak=pk, band=caption_band(f), segs=segs,
                first_line=segs[0] if segs else None, chars=st.mean(len(s[2]) for s in segs) if segs else None,
                cta=[s for s in segs if any(k in s[2] for k in CTA_WORDS)])


def fmt(v, unit='', nd=1):
    return '-' if v is None else f'{v:.{nd}f}{unit}'


def report(rows, version):
    L = [f'# 편집 가이드 v{version}', '', f'레퍼런스 {len(rows)}개를 `tools/style_guide.py`로 잰 결과. 숫자는 측정값, **(추측)**은 측정이 아닌 판단.',
         '캡처: `out/style/<영상>/` 의 cuts.jpg(컷 지점), full.jpg(전체 24칸), first3s.jpg(처음 3초). 가이드를 고치면 버전을 올린다.', '',
         '## 1. 영상별 측정값', '', '| 항목 | ' + ' | '.join(r['name'][:24] for r in rows) + ' |', '|---|' + '---|' * len(rows)]
    def row(label, fn): L.append(f'| {label} | ' + ' | '.join(fn(r) for r in rows) + ' |')
    row('길이 / 해상도', lambda r: f"{r['dur']:.1f}초 / {r['w']}x{r['h']}")
    row('컷 수', lambda r: str(r['cuts']))
    row('컷 길이 평균 / 중앙값', lambda r: f"{r['avg']:.2f} / {r['med']:.2f}초")
    row('컷 길이 최소 / 최대', lambda r: f"{r['mn']:.2f} / {r['mx']:.2f}초")
    row('처음 3초 컷 수', lambda r: str(r['cuts3']))
    row('첫 대사 시작', lambda r: f"{r['first_line'][0]:.1f}초" if r['first_line'] else '받아쓰기 없음')
    row('무음(-35dB, 0.3초+) 횟수 / 합계', lambda r: f"{r['sil_n']}회 / {r['sil_sum']:.1f}초 ({r['sil_sum']/r['dur']*100:.0f}%)")
    row('가장 긴 무음', lambda r: f"{r['sil_max']:.2f}초")
    row('음량 LUFS / 폭 LU / 피크', lambda r: f"{r['lufs']:.1f} / {r['lra']:.1f} / {r['peak']:.1f}dB")
    row('자막 띠 중심 높이(위에서)', lambda r: f"{r['band'][0]}%" if r['band'] else '못 찾음')
    row('자막 띠 높이 (1920 기준)', lambda r: f"{r['band'][1]}% ≈ {r['band'][1]*19.2:.0f}px" if r['band'] else '-')
    row('자막 밝은 색', lambda r: r['band'][2] if r['band'] else '-')
    row('작은 화면 변화(줌/팝업 후보)', lambda r: f"분당 {r['small_pm']:.0f}회")
    row('대사 한 덩어리 평균 글자 수', lambda r: fmt(r['chars'], '자'))
    ok = [r for r in rows if r['band']]
    m = lambda k: st.mean(r[k] for r in rows)
    L += ['', '## 2. 편집 규칙 초안', '',
          '| 항목 | 규칙 | 근거 |', '|---|---|---|',
          f"| 컷 길이 | 평균 {m('avg'):.1f}초 안팎, {max(r['mx'] for r in rows):.1f}초 넘는 컷은 피하기 | 측정 평균 {m('avg'):.2f}초, 중앙값 {m('med'):.2f}초 |",
          f"| 처음 3초 | 컷 {m('cuts3'):.0f}개 정도, 첫 대사는 " + (f"{st.mean(r['first_line'][0] for r in rows if r['first_line']):.1f}초 안에" if any(r['first_line'] for r in rows) else '바로 (추측)') + " | 측정 |",
          f"| 무음 처리 | 0.3초 넘는 무음은 전체의 {st.mean(r['sil_sum']/r['dur'] for r in rows)*100:.0f}% 수준까지만, 가장 긴 무음 {max(r['sil_max'] for r in rows):.1f}초 이하 | 측정 |",
          ("| 자막 위치·크기 | 띠 중심 위에서 {:.0f}%, 높이 약 {:.0f}px(1920 기준), 처음부터 끝까지 같게 | 측정(화면 경계 분석, 캡처로 확인 필요) |".format(
              st.mean(r['band'][0] for r in ok), st.mean(r['band'][1] for r in ok) * 19.2) if ok else '| 자막 위치·크기 | 자동 측정 실패, 캡처를 보고 정하기 | - |'),
          f"| 자막 색 | {', '.join(r['band'][2] for r in ok) or '-'} 계열 (추측: 가장 밝은 글자색만 잼, 테두리 색은 캡처로 확인) | 측정+추측 |",
          ("| 자막 한 줄 글자 수 | {:.0f}자 안팎, 엔진 상한 16자 | 추측: 받아쓰기 한 덩어리 길이로 대신 잼 |".format(
              st.mean(r['chars'] for r in rows if r['chars'])) if any(r['chars'] for r in rows) else '| 자막 한 줄 글자 수 | 엔진 상한 16자 유지 | 추측(받아쓰기 없음) |'),
          f"| 줌/팝업 | 분당 {m('small_pm'):.0f}회 정도의 작은 화면 변화 | 추측: 컷이 아닌 화면 변화를 센 값, 줌·팝업·손떨림을 구분 못 함 |",
          f"| 음악 | {'말 사이에도 소리가 깔림 → 배경음악 있음' if m('sil50') < 1 else '조용한 구간이 있음 → 음악이 없거나 작음'} | 추측: -50dB 무음 합계 {m('sil50'):.1f}초 |",
          f"| 음량 | 완성본 {m('lufs'):.0f} LUFS 근처 (엔진 기본 -15) | 측정 |"]
    cta = [(r['name'][:24], s) for r in rows for s in r['cta']]
    L.append('| CTA | ' + ('; '.join(f"{n} {s[0]:.0f}초 \"{s[2][:20]}\"" for n, s in cta) if cta else '말로 하는 CTA를 찾지 못함, 마지막 화면 캡처 확인') + ' | 추측: 받아쓰기 낱말 검색 |')
    L += ['', '## 3. 고정 규칙 (CLAUDE.md와 같음)', '', '- 얼굴을 가리지 않는다.', '- 자막 크기·위치는 처음부터 끝까지 같다.',
          '- 쇼츠 버튼 자리(위 약 13%, 아래 약 25%, 오른쪽 약 12%)에 자막·글자를 두지 않는다.', '',
          '## 4. 바뀐 내용', '', f'- v{version}: 레퍼런스 {len(rows)}개 첫 측정.', '']
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=3); ap.add_argument('--version', default='0.1')
    ap.add_argument('--no-asr', action='store_true'); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
    files = sorted(p for p in REFS.glob('*') if p.suffix.lower() in VIDEO_EXT)[:a.n]
    if not files: sys.exit('references/ 폴더에 영상이 없습니다. 레퍼런스 영상 2~3개를 넣고 다시 실행하세요.')
    dst = GUIDES / f'편집가이드_v{a.version}.md'
    if dst.exists() and not a.force: sys.exit(f'{dst.name}이 이미 있습니다. 새 버전은 --version, 덮어쓰기는 --force')
    tr = transcripts(files, not a.no_asr)
    rows = []
    for f in files:
        print('분석:', f.name, flush=True)
        captures(f, ROOT / 'out' / 'style' / f.stem[:40])
        rows.append(analyze(f, tr.get(f.name)))
    GUIDES.mkdir(exist_ok=True); dst.write_text(report(rows, a.version), encoding='utf-8')
    print('저장:', dst)


if __name__ == '__main__':
    main()
