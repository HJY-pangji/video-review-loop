"""편집 전 시안 만들기 (세로 1080x1920). 시안을 고르기 전에는 영상을 렌더링하지 않는다.

  python tools/draft.py episodes/example.py              시안 전부 → drafts/<대본 이름>/
  python tools/draft.py episodes/ep1.py --line "같은 대사"   폰트 비교 대사 지정
  python tools/draft.py test                              5초 세로 테스트 영상 (도구 동작 확인용)

만드는 것
  fonts.png        폰트 후보 3개(assets/fonts, Pretendard 우선)로 같은 대사
  scenes.md        장면별 표: 시간 / 대사 / 화면 / 자막 / 효과음(장면 키 sfx)
  still_1~3.png    주요 장면 3개(자막 있는 장면 중 긴 순) 정지 화면 + 자막. 원본이 없으면 회색 화면
  effect_A~C.png   효과 강도 A(약) / B(중) / C(강) 같은 장면 비교
빨간 띠는 쇼츠 버튼 자리(위·아래·오른쪽)로, 자막을 두면 안 되는 곳이다.
"""
import argparse, importlib.util, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw, ImageFont
from reviewloop.draw import shadow_text
from reviewloop.paths import FONTS, ROOT, run

W, H = 1080, 1920
SAFE = dict(top=250, bottom=480, right=130)        # 쇼츠 UI가 덮는 곳(px): 위 13%, 아래 25%, 오른쪽 12%
CAP_Y, CAP_SIZE = 1250, 72                          # 자막 자리·크기: 전 장면 동일 (가이드가 정해지면 여기만 바꾼다)
EFFECTS = {'A': dict(zoom=1.00, size=1.0, color=(255, 255, 255), label='A 약: 컷 + 기본 자막'),
           'B': dict(zoom=1.08, size=1.1, color=(255, 230, 90), label='B 중: 줌 1.08 + 강조색 자막'),
           'C': dict(zoom=1.18, size=1.2, color=(255, 120, 60), label='C 강: 줌 1.18 + 큰 자막 + 효과음')}


def fonts():
    """(이름, 파일, 변형) 3개. Pretendard 먼저, 그다음 다른 서체"""
    out = []
    p = FONTS / 'Pretendard-Bold.otf'
    if p.exists(): out.append(('Pretendard Bold', p, None))
    for f in sorted(FONTS.glob('*.[ot]tf')):
        fam = f.stem.split('-')[0]
        if fam == 'Pretendard' or any(fam in n for n, _, _ in out): continue
        try: var = b'Bold' if b'Bold' in ImageFont.truetype(str(f), 10).get_variation_names() else None
        except OSError: var = None                    # 가변 서체가 아니면 그대로
        out.append((f'{fam} Bold' if var else fam, f, var))
    if not out: sys.exit('assets/fonts 에 서체가 없습니다 (docs/SETUP_WINDOWS.md 2번)')
    return out[:3]


def font(spec, size):
    f = ImageFont.truetype(str(spec[1]), size)
    if spec[2]: f.set_variation_by_name(spec[2])
    return f


def caption(im, text, spec, size=CAP_SIZE, color=(255, 255, 255)):
    t = shadow_text(text, font(spec, int(size)), fill=color, stroke=4)
    x = (W - SAFE['right'] - t.width) // 2       # 오른쪽 버튼 자리를 빼고 가운데
    im.alpha_composite(t, (max(40, x), CAP_Y - t.height // 2))
    return im


def zones(im):
    z = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(z); red = (255, 40, 40, 60)
    d.rectangle((0, 0, W, SAFE['top']), fill=red); d.rectangle((0, H - SAFE['bottom'], W, H), fill=red)
    d.rectangle((W - SAFE['right'], SAFE['top'], W, H - SAFE['bottom']), fill=red)
    return Image.alpha_composite(im, z)


def frame(src, t, zoom=1.0):
    """원본의 t초 화면을 세로로 꽉 채워 자른다. 원본이 없으면 회색"""
    if Path(str(src)).exists():
        vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},scale=iw*{zoom}:-2,crop={W}:{H}'
        raw = run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(src), '-vf', vf, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
                  capture_output=True).stdout
        if len(raw) == W * H * 4: return Image.frombytes('RGBA', (W, H), raw)
    im = Image.new('RGBA', (W, H), (70, 74, 80, 255))
    ImageDraw.Draw(im).text((60, H // 2), f'원본 없음: {Path(str(src)).name}  {t:.1f}s', font=font(fonts()[0], 40), fill=(200, 200, 200))
    return im


def lines(sc):
    caps = sc.get('caps') or []
    return [c if isinstance(c, str) else c[0] for c in caps] or [x for x in (sc.get('card') or sc.get('endcard') or ()) if x]


def load(path):
    spec = importlib.util.spec_from_file_location('ep', path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.S


def scenes_md(S, name):
    L = [f'# {name} 장면 시안', '', '| # | 시간 | 대사(말소리) | 화면 | 자막 | 효과음 |', '|---|---|---|---|---|---|']; t = 0
    for i, sc in enumerate(S):
        voice = ' / '.join(c[0] for c in sc.get('caps', []) if isinstance(c, tuple) and not c[0].startswith('(')) if sc.get('mode') == 'voice' else ''
        scr = 'card' if (sc.get('card') or sc.get('endcard')) else f"{Path(str(sc.get('src', ''))).name} {sc.get('ss', 0)}s"
        L.append(f"| S{i:02d} | {int(t//60)}:{t%60:04.1f}-{int((t+sc['dur'])//60)}:{(t+sc['dur'])%60:04.1f} | {voice} | {scr} | {' / '.join(lines(sc))} | {sc.get('sfx', '')} |")
        t += sc['dur']
    return '\n'.join(L) + '\n'


def drafts(ep, line):
    S = load(ep); name = Path(ep).stem; out = ROOT / 'drafts' / name; out.mkdir(parents=True, exist_ok=True)
    F = fonts()
    line = line or next((l for sc in S for l in lines(sc)), '같은 대사로 비교합니다')
    # 1. 폰트 비교
    im = Image.new('RGBA', (W, 300 * len(F) + 40), (40, 44, 50, 255)); d = ImageDraw.Draw(im)
    for k, spec in enumerate(F):
        y = 40 + k * 300; d.text((40, y), f'{k+1}. {spec[0]}  ({spec[1].name})', font=font(F[0], 34), fill=(180, 180, 180))
        t = shadow_text(line, font(spec, CAP_SIZE), stroke=4); im.alpha_composite(t, ((W - t.width) // 2, y + 70))
    im.convert('RGB').save(out / 'fonts.png')
    # 2. 장면 표
    (out / 'scenes.md').write_text(scenes_md(S, name), encoding='utf-8')
    # 3. 주요 장면 3개: 자막 있는 실사 장면 중 긴 순, 순서는 원래대로
    real = [i for i, sc in enumerate(S) if sc.get('src') and lines(sc)]
    key = sorted(sorted(real, key=lambda i: -S[i]['dur'])[:3])
    for n, i in enumerate(key, 1):
        sc = S[i]; im = frame(sc['src'], sc.get('ss', 0) + sc['dur'] / 2)
        zones(caption(im, lines(sc)[0], F[0])).convert('RGB').save(out / f'still_{n}.png')
    # 4. 효과 강도 A/B/C (첫 주요 장면)
    if key:
        sc = S[key[0]]
        for k, e in EFFECTS.items():
            im = caption(frame(sc['src'], sc.get('ss', 0) + sc['dur'] / 2, e['zoom']), lines(sc)[0], F[0], CAP_SIZE * e['size'], e['color'])
            ImageDraw.Draw(im).text((60, SAFE['top'] + 20), e['label'], font=font(F[0], 40), fill=(255, 255, 255))
            zones(im).convert('RGB').save(out / f'effect_{k}.png')
    print('시안 저장:', out, '\n  ' + '  '.join(sorted(p.name for p in out.iterdir())))


def test():
    """5초 세로 테스트 영상: 배경 + 자막 PNG + 소리. libx264/aac 로 인코딩 후 길이·크기·음량 확인"""
    from reviewloop.engine import loudness
    out = ROOT / 'drafts' / 'test'; out.mkdir(parents=True, exist_ok=True)
    ov = zones(caption(Image.new('RGBA', (W, H), (0, 0, 0, 0)), '테스트 자막입니다', fonts()[0])); ov.save(out / 'cap.png')
    mp4 = out / 'test_1080x1920.mp4'
    r = run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s={W}x{H}:r=30:d=5', '-loop', '1', '-t', '5', '-i', 'drafts/test/cap.png',
             '-f', 'lavfi', '-i', 'sine=f=440:d=5:sample_rate=48000', '-filter_complex', '[0:v][1:v]overlay,format=yuv420p[v];[2:a]volume=-6dB[a]',
             '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '23', '-preset', 'faster', '-c:a', 'aac', '-b:a', '192k', '-t', '5', 'drafts/test/test_1080x1920.mp4'])
    if r.returncode: sys.exit('테스트 영상 만들기 실패')
    import json
    j = json.loads(run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,codec_name:format=duration', '-of', 'json',
                        str(mp4)], capture_output=True, text=True).stdout)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video'); a = next(s for s in j['streams'] if s['codec_type'] == 'audio')
    dur = float(j['format']['duration']); I, lra, pk = loudness(str(mp4))
    print(f"{mp4}\n  {v['width']}x{v['height']} {v['codec_name']}/{a['codec_name']} {dur:.2f}초, {I} LUFS, 피크 {pk} dB")
    assert (v['width'], v['height'], v['codec_name']) == (1080, 1920, 'h264') and abs(dur - 5) < 0.1, '테스트 영상 규격이 맞지 않습니다'
    print('정상')


if __name__ == '__main__':
    if sys.argv[1:2] == ['test']: test(); sys.exit()
    ap = argparse.ArgumentParser(); ap.add_argument('episode'); ap.add_argument('--line'); a = ap.parse_args()
    drafts(a.episode, a.line)
