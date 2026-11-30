"""네이버 API HUB 검색(블로그·카페글) 읽기 전용 도구.

사용 예:
  python tools/naver_search.py "FINIS 오리발"
  python tools/naver_search.py "FINIS 오리발" --type cafe --display 10 --sort date
  python tools/naver_search.py "FINIS 오리발" --json out/naver_finis.json

키는 저장소 루트의 .env 에서 읽는다 (NAVER_CLIENT_ID, NAVER_CLIENT_SECRET).
공식 문서: https://api.ncloud-docs.com/docs/naver-api-hub-search-blog
         https://api.ncloud-docs.com/docs/naver-api-hub-search-cafearticle
하루 호출 한도 25,000회 (위 문서 기준).
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://naverapihub.apigw.ntruss.com/search/v1/"
TYPES = {"blog": "blog", "cafe": "cafearticle"}
ROOT = Path(__file__).resolve().parent.parent


def load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def clean(text):
    return html.unescape(re.sub(r"</?b>", "", text or ""))


def search(query, kind, display, start, sort):
    cid = os.environ.get("NAVER_CLIENT_ID")
    secret = os.environ.get("NAVER_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("키가 없습니다. .env.example 을 .env 로 복사하고 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 을 채우세요.")
    params = urllib.parse.urlencode({"query": query, "display": display, "start": start, "sort": sort})
    req = urllib.request.Request(BASE + TYPES[kind] + "?" + params)
    req.add_header("X-NCP-APIGW-API-KEY-ID", cid)
    req.add_header("X-NCP-APIGW-API-KEY", secret)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        hint = {401: "키가 틀렸거나 Application에 이 검색 API가 선택되지 않았습니다.",
                429: "호출 한도 초과입니다. 잠시 후 다시 시도하세요."}.get(e.code, "")
        sys.exit(f"HTTP {e.code} {hint}\n{body}")


def main():
    ap = argparse.ArgumentParser(description="네이버 블로그·카페글 검색 (읽기 전용)")
    ap.add_argument("query")
    ap.add_argument("--type", choices=TYPES, default="blog")
    ap.add_argument("--display", type=int, default=5, help="1~100")
    ap.add_argument("--start", type=int, default=1, help="1~1000")
    ap.add_argument("--sort", choices=["sim", "date"], default="sim", help="sim=정확도, date=최신순")
    ap.add_argument("--json", help="결과를 저장할 JSON 경로 (예: out/naver.json)")
    a = ap.parse_args()

    load_env(ROOT / ".env")
    data = search(a.query, a.type, a.display, a.start, a.sort)
    items = data.get("items", [])
    print(f"[{a.type}] '{a.query}' 전체 {data.get('total', 0):,}건 중 {len(items)}건")
    for i, it in enumerate(items, 1):
        who = it.get("bloggername") or it.get("cafename") or ""
        date = it.get("postdate", "")
        print(f"{i}. {clean(it.get('title'))}")
        print(f"   {who} {date}  {it.get('link')}")
        print(f"   {clean(it.get('description'))[:120]}")
    if a.json:
        out = ROOT / a.json
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"저장: {out}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
