"""feedback.py 확장(기록부·취향 프로필·추세) 자가 점검. 실제 guides/는 건드리지 않는다.

  python tools/test_feedback_ext.py
"""
import csv, json, os, subprocess, sys, tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
FB = Path(__file__).resolve().parent / 'feedback.py'


def run(*args, env):
    r = subprocess.run([sys.executable, str(FB), *args], capture_output=True, text=True, encoding='utf-8', env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp); fb = tmp / '피드백'; (fb / 'ep1_첨부' / '참고').mkdir(parents=True); (fb / 'ep1_첨부' / '삽입').mkdir()
    (fb / 'ep1_첨부' / '참고' / 'a_1.png').write_bytes(b'png'); (fb / 'ep1_첨부' / '삽입' / 'b_1.jpg').write_bytes(b'jpg')
    (fb / 'old_참고사진').mkdir(); (fb / 'old_참고사진' / 'z_1.png').write_bytes(b'png')
    items = [
        dict(id='a', t=1, time='0:01', text='자막이 너무 작아요', status='open', verdict='fix', refs=['ep1_첨부/참고/a_1.png'],
             attachments=[dict(path='ep1_첨부/참고/a_1.png', use='참고', kind='image')]),
        dict(id='b', t=5, time='0:05', text='', status='open', verdict='fix',
             attachments=[dict(path='ep1_첨부/삽입/b_1.jpg', use='삽입', kind='image', how='작은 창', sec=2)]),
        dict(id='c', t=9, time='0:09', text='자막 색이 안 보여요', status='open', verdict='fix', links=[dict(url='https://youtu.be/x', at='0:10', focus=['자막'])]),
        dict(id='d', t=12, time='0:12', text='음악 좋아요. 항상 이런 잔잔한 음악', status='open', verdict='good'),
        dict(id='e', t=15, time='0:15', text='색감은 잘 모르겠음', status='open', verdict='hold'),
        dict(id='z', t=20, time='0:20', text='예전 메모', status='open', refs=['old_참고사진/z_1.png']),   # 예전 형식
    ]
    f = fb / 'ep1_v1.json'; f.write_text(json.dumps(dict(video='ep1_v1.mp4', items=items), ensure_ascii=False), encoding='utf-8')
    env = dict(os.environ, REVIEWLOOP_GUIDES=str(tmp / 'guides'), PYTHONIOENCODING='utf-8')
    out = run('list', '--file', str(f), env=env)
    assert '참고 사진(이렇게 해 달라는 예시, 열어 볼 것)' in out and '삽입할 자료(영상에 넣을 것, 작은 창, 2초)' in out
    assert '참고 링크(분석할 것): https://youtu.be/x' in out and 'tools/ref_link.py' in out and 'old_참고사진' in out and '파일 없음' not in out
    for i in 'abcdez': run('done', i, '처리함', '--file', str(f), '--in', 'ep1_v2.mp4', env=env)
    rows = list(csv.DictReader((tmp / 'guides' / 'feedback_log.csv').open(encoding='utf-8-sig')))
    assert [r['분류'] for r in rows] == ['자막', '삽입자료', '자막', '음악', '색감', '기타'], [r['분류'] for r in rows]
    assert rows[2]['같은 유형 누적 횟수'] == '2' and rows[0]['첨부 경로·링크'] == 'examples/ep1_v1_a_1.png'
    assert (tmp / 'guides' / 'examples' / 'ep1_v1_a_1.png').exists()
    run('taste', env=env); p = (tmp / 'guides' / 'taste_profile.md').read_text(encoding='utf-8')
    keep, avoid, temp = p.split('## 유지할 스타일')[1].split('## 피할 것')[0], p.split('## 피할 것')[1].split('## 임시')[0], p.split('## 임시')[1]
    assert '음악' in keep and '자막' in avoid and '[예시](examples/ep1_v1_a_1.png)' in avoid       # 항상 1회 → 확정, 2회 → 확정
    assert '색감' in temp and '삽입자료' in temp and '이걸 규칙으로 할까요?' in temp
    run('confirm', '5', env=env); p = (tmp / 'guides' / 'taste_profile.md').read_text(encoding='utf-8')
    assert '색감' not in p.split('## 임시')[1]                                                    # 보류도 사용자가 확인하면 확정
    assert '👎 4' in run('trend', env=env)
    assert json.loads(f.read_text(encoding='utf-8'))['items'][0]['status'] == 'done'
print('feedback 확장 점검 통과')
