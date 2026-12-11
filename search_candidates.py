#!/usr/bin/env python3
"""키워드로 유튜브 새 영상을 검색해, 승인 대기용 '후보' GitHub 이슈를 만든다.

- YouTube Data API v3 search (호출 1회 = 100 유닛, 하루 기본 한도 10,000)
- 검색어에 따라 '추천 라벨'(어느 채널에 올리면 좋을지)을 이슈에 표시
- channels.py 에 있는 채널(이미 자동 게시되는 채널)은 후보에서 제외
- 이미 이슈로 만든 영상은 candidates.json 에 기록해 중복 방지
"""
import html
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from channels import CHANNELS
from servers import SERVER_TAGS, guess_server

KEYWORDS = [   # 검색어 (수정 가능) - 개수 x 하루 실행 횟수 x 100 이 하루 할당량(기본 10,000)을 넘지 않게
    "연운", "동맹전", "연운 허수", "연운 DPS",
    "where winds meet speedrun", "연운 스피드런", "where winds meet dps",
    "#where winds meet outfit", "#wwmface",
]

# 검색어 -> 추천 채널(승인 라벨). 여기 없는 검색어는 DEFAULT_ROUTE 로 추천.
DEFAULT_ROUTE = "승인-기타유튜브"
KEYWORD_ROUTES = {
    "연운 허수": "승인-스피드런",
    "연운 DPS": "승인-스피드런",
    "where winds meet dps": "승인-스피드런",
    "where winds meet speedrun": "승인-스피드런",
    "연운 스피드런": "승인-스피드런",
    "#where winds meet outfit": "승인-외관",
    "#wwmface": "승인-외관",
}

LOOKBACK_DAYS = 30       # 업로드된 지 이 기간(일) 이내 영상만 후보로
MAX_RESULTS = 10         # 키워드당 최대 결과 수 (최대 50)

# 이미 자동 게시되는 채널은 후보에서 제외 (channels.py 기준)
EXCLUDE_CHANNEL_IDS = {c["id"] for c in CHANNELS}

STATE_FILE = Path(__file__).with_name("candidates.json")
UA = "Mozilla/5.0 (yt-discord-notifier)"
API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
REVIEW_WEBHOOK = os.environ.get("DISCORD_REVIEW_WEBHOOK_URL", "")  # 선택: 비공개 알림 채널

LABELS = {
    "candidate": ("fbca04", "승인 대기 중인 후보 영상"),
    "승인": ("0e8a16", "승인 -> 추천 라벨의 채널에 게시"),
    "승인-기타유튜브": ("0e8a16", "승인 -> 기타-유튜브-영상 채널에 게시"),
    "승인-스피드런": ("1d76db", "승인 -> 스피드런-dps-영상 채널에 게시"),
    "승인-외관": ("a2eeef", "승인 -> 외관-커스텀-영상 채널에 게시"),
    "추천-기타유튜브": ("e4e669", "추천 채널: 기타-유튜브-영상"),
    "추천-스피드런": ("e4e669", "추천 채널: 스피드런-dps-영상"),
    "추천-외관": ("e4e669", "추천 채널: 외관-커스텀-영상"),
    "서버-GL": ("5319e7", "게시할 때 [GL] 태그 + 봇 이름 '연운 GL'"),
    "서버-CN": ("b60205", "게시할 때 [CN] 태그 + 봇 이름 '연운 CN'"),
}


def request(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        # URL(키/토큰 포함 가능)은 로그에 남기지 않고 호스트만 표시
        host = urllib.parse.urlparse(url).netloc
        raise RuntimeError(f"HTTP {e.code} ({host}): {e.read().decode(errors='replace')[:300]}")


def gh(method, path, payload=None):
    return request(
        f"https://api.github.com/repos/{REPO}{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {GH_TOKEN}",
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "Content-Type": "application/json"},
    )


def ensure_labels():
    for name, (color, desc) in LABELS.items():
        try:
            gh("POST", "/labels", {"name": name, "color": color, "description": desc})
        except RuntimeError:
            try:  # 이미 있으면 색/설명만 갱신
                gh("PATCH", f"/labels/{urllib.parse.quote(name)}", {"color": color, "description": desc})
            except RuntimeError:
                pass


def yt_search(keyword):
    after = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    params = {"part": "snippet", "q": keyword, "type": "video", "order": "date",
              "maxResults": MAX_RESULTS, "publishedAfter": after,
              "key": API_KEY}
    data = request("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(params))
    results = []
    for it in data.get("items", []):
        sn = it["snippet"]
        results.append({
            "id": it["id"]["videoId"],
            "title": html.unescape(sn["title"]),
            "channel_id": sn["channelId"],
            "channel": html.unescape(sn["channelTitle"]),
            "published": sn["publishedAt"],
        })
    return results


def recommend(keywords):
    """걸린 검색어들로 추천 라벨 목록을 만든다. 구체적인 추천이 있으면 기본 추천은 뺀다."""
    routes = []
    for k in keywords:
        r = KEYWORD_ROUTES.get(k)
        if r and r not in routes:
            routes.append(r)
    return routes or [DEFAULT_ROUTE]


def load_state():
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else []


def main():
    if not API_KEY:
        raise SystemExit("YOUTUBE_API_KEY 가 설정되지 않았습니다.")

    ensure_labels()
    seen_list = load_state()
    seen = set(seen_list)

    # 1) 모든 키워드 검색 결과를 영상 단위로 모은다 (한 영상이 여러 키워드에 걸릴 수 있음)
    found = {}
    for kw in KEYWORDS:
        try:
            results = yt_search(kw)
        except Exception as e:
            print(f"[검색 실패: {kw}] {e}")
            continue
        for v in results:
            if v["id"] in seen or v["channel_id"] in EXCLUDE_CHANNEL_IDS:
                continue
            if v["id"] in found:
                found[v["id"]]["keywords"].append(kw)
            else:
                v["keywords"] = [kw]
                found[v["id"]] = v

    # 2) 오래된 것부터 후보 이슈 생성
    created = 0
    for v in sorted(found.values(), key=lambda x: x["published"]):
        routes = recommend(v["keywords"])
        rec_text = " / ".join(f"`{r}`" for r in routes)
        server = guess_server(f"{v['title']} {v['channel']}")
        server_text = f"{server} (자동 추정)" if server else "미지정"
        link = f"https://www.youtube.com/watch?v={v['id']}"
        body = (
            f"<!-- video:{v['id']} -->\n{link}\n\n"
            f"- 채널: {v['channel']}\n"
            f"- 업로드: {v['published']}\n"
            f"- 검색어: {', '.join(v['keywords'])}\n"
            f"- 추천: {rec_text}\n"
            f"- 서버: {server_text}\n\n"
            "연운 관련 영상이 맞으면 라벨을 붙이세요.\n"
            "- `승인` : 추천 채널에 그대로 게시\n"
            "- `승인-기타유튜브` / `승인-스피드런` / `승인-외관` : 채널을 직접 선택해 게시\n\n"
            "서버 표시(`서버-GL` / `서버-CN`)는 제목으로 추정한 값이에요. 틀리면 **승인 전에** 라벨을 바꾸세요.\n\n"
            "아니면 이슈를 그냥 닫으면 됩니다. (다시 후보로 올라오지 않아요)\n"
        )
        labels = ["candidate"] + ["추천-" + r.split("-", 1)[1] for r in routes]
        if server:
            labels.append(SERVER_TAGS[server]["label"])
        try:
            issue = gh("POST", "/issues", {"title": f"[후보] {v['title']}"[:250],
                                            "body": body, "labels": labels})
        except Exception as e:
            print(f"[이슈 생성 실패] {v['title']}: {e}")
            continue
        seen.add(v["id"])
        seen_list.append(v["id"])
        created += 1
        print(f"[후보] {v['title']} (추천: {', '.join(routes)}) -> {issue['html_url']}")

        if REVIEW_WEBHOOK:
            try:
                request(REVIEW_WEBHOOK,
                        data=json.dumps({"content": f"🔎 새 후보: {v['title']}\n{link}\n추천: {rec_text} / 서버: {server_text}\n승인하러 가기: {issue['html_url']}"}).encode(),
                        headers={"Content-Type": "application/json"}, method="POST")
            except Exception as e:
                print(f"[비공개 채널 알림 실패] {e}")

    STATE_FILE.write_text(json.dumps(seen_list[-2000:], indent=1))
    print(f"완료: 새 후보 {created}개")


if __name__ == "__main__":
    main()
