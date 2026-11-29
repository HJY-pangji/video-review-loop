# 작업 규칙

기존 엔진(`reviewloop/`), 리뷰 페이지(`review/`), `tools/feedback.py`는 고치지 않고 덧붙인다.
원본 영상 폴더(`config.json`의 `sources`)는 절대 수정·삭제하지 않는다.

## 편집 순서

1. 편집 전 항상 `guides/`의 최신 편집 가이드(가장 높은 버전 `편집가이드_v*.md`)를 먼저 읽는다.
2. `python tools/draft.py episodes/<편>.py`로 시안(폰트 3개, 장면 표, 주요 장면 3개, 효과 A/B/C)을 `drafts/`에 만든다.
3. 사용자가 시안을 고르기 전에는 영상을 렌더링하지 않는다.
4. 고른 시안대로 렌더링 → 리뷰 → `tools/feedback.py`로 메모 반영.

## 화면 규칙

- 얼굴을 가리지 않는다. 자막·글자가 얼굴과 겹치면 시안 단계에서 고친다.
- 자막 크기·위치는 처음부터 끝까지 동일하다.
- 쇼츠 버튼 자리(위 약 13%, 아래 약 25%, 오른쪽 약 12%)를 피한다. `draft.py` 시안의 빨간 띠가 그 자리다.

## 가이드 갱신

- 리뷰 메모를 반영한 뒤, 두 번 이상 반복된 수정 사항은 편집 가이드에 규칙으로 추가하고 버전을 올린다 (v0.1 → v0.2, 새 파일로 저장하고 "바뀐 내용"에 한 줄 기록).
- 레퍼런스가 바뀌면 `python tools/style_guide.py --version <새 버전>`으로 다시 잰다.

## yt-dlp

- 사용자가 준 링크만, 한 번에 하나씩 받는다.
- 분석용이므로 720p 이하: `yt-dlp -f "bv*[height<=720]+ba/b[height<=720]" -o "references/%(title).60s.%(ext)s" <링크>`
- 로그인 정보(쿠키, 계정, 브라우저 쿠키 옵션)를 연결하지 않는다.

## 완성본 폴더

- 완성본·캡처·테스트 렌더링은 모두 `out/` 한 곳에 둔다 (엔진 `reviewloop/paths.py` 기준). `output/` 폴더는 만들지 않는다.
- Remotion 렌더링: `remotion/` 폴더에서 `npm run render` → `out/remotion/`.

## 새 도구 사용 규칙 (Agent Reach·Claude SEO·real-sfx·Remotion·브라우저 MCP)

- 로그인 연결 금지: Agent Reach에 레딧·X·인스타·페이스북·샤오훙수 등 계정 로그인·쿠키를 연결하지 않는다. 로그인 없이 되는 범위(유튜브 자막·깃허브·웹페이지)만 쓴다. Claude SEO도 구글 API 키 연결 없이 쓴다.
- 브라우저 자동화(Playwright MCP·Chrome DevTools MCP·agent-browser)는 내 크롬 프로필·저장된 비밀번호·쿠키 없이 깨끗한 별도 브라우저로만 실행한다.
- 결제·주문·회원가입 등 되돌릴 수 없는 동작은 내 확인 후에만 한다.
- 설치는 GitHub 원본 저장소·공식 배포처에서만. PyPI의 `agent-reach`는 원본이 아니므로 쓰지 않는다.
- 효과음·음원은 쓰기 전에 출처와 라이선스(상업 사용 가능 여부, 출처 표기 필요 여부)를 확인하고 `assets/sfx/SOURCES.md`에 기록한다. uisfx(real-sfx 동봉)는 CC0.
- Remotion은 개인 채널용으로만 쓴다. 직원 4명 이상 영리 회사는 유료 Company License 대상이라, 회사 영상에 쓰려면 먼저 라이선스를 확인한다.
- SEO 진단 결과는 보고만 하고, 사이트 수정은 별도 승인 후 진행한다.
