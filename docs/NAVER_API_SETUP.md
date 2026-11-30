# 네이버 검색 API 키 발급 (NAVER API HUB)

기준: 네이버 클라우드 공식 문서 (2026-11-24 갱신본)
- 개요·키 발급: https://api.ncloud-docs.com/docs/naver-api-hub-overview
- 블로그 검색: https://api.ncloud-docs.com/docs/naver-api-hub-search-blog
- 카페글 검색: https://api.ncloud-docs.com/docs/naver-api-hub-search-cafearticle
- 이전 안내: https://guide.ncloud-docs.com/docs/apihub-migration

예전 네이버 개발자센터(developers.naver.com) 키는 API HUB에서 쓸 수 없다 (이전 안내 문서).

## 발급 순서
1. 네이버 클라우드 플랫폼(ncloud.com) 가입·로그인 후 콘솔 열기
2. 오른쪽 위 **리전 & 플랫폼** > 리전·플랫폼 선택 > **[적용]**
3. 왼쪽 위 **Menu** > **All Services** > **Application Services** > **NAVER API HUB**
4. **Subscription** 메뉴에서 **[서비스 이용 신청]** > 약관 동의
5. 왼쪽 메뉴 **Application** > **[Application 등록]**
6. API 선택: **블로그 검색**, **카페글 검색** 체크 > **[다음]**
7. 이름 입력 (예: pangji-search) > **[완료]**
8. 만든 Application 선택 > **API 관리** > **[인증 정보]**
9. 팝업의 **Client ID**, **Client Secret** 복사 > **[확인]**

## .env 저장 (Windows)
```
cd C:\Users\zlvmf\code\video-review-loop
copy .env.example .env
notepad .env
```
`NAVER_CLIENT_ID=` 와 `NAVER_CLIENT_SECRET=` 뒤에 붙여 넣고 저장.
메모장이 `.env.txt` 로 저장하지 않았는지 확인 (`dir .env*`).

## 실행
```
python tools/naver_search.py "FINIS 오리발"
python tools/naver_search.py "FINIS 오리발" --type cafe --sort date
```

## 주의
- 하루 호출 한도 25,000회 (공식 문서).
- 요금·결제수단 필요 여부는 문서에 없음. 신청 화면에서 직접 확인.
- Secret 이 노출되면 인증 정보 팝업의 **[재발급]** 으로 바꾼다.
- .env 는 .gitignore 에 들어 있어 git에 올라가지 않는다.
