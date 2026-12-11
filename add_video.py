#!/usr/bin/env python3
"""검색에 안 잡히는 영상을 URL로 직접 후보 이슈에 등록한다. (이후 승인 라벨로 게시)"""
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from servers import SERVER_TAGS, guess_server

STATE_FILE = Path(__file__).with_name("candidates.json")
UA = "Mozilla/5.0 (yt-discord-notifier)"
API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
REVIEW_WEBHOOK = os.environ.get("DISCORD_REVIEW_WEBHOOK_URL", "")
ROUTE = os.environ.get("ROUTE", "").strip()   # 기타유튜브 / 스피드런 / 외관 (선택)
VALID_ROUTES = {"기타유튜브", "스피드런", "외관"}
SERVER = os.environ.get("SERVER", "자동").strip()   # 자동 / GL / CN / 없음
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


def parse_video_id(text):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", text)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text.strip()):
        return text.strip()
    return None


def main():
    urls = [u for u in re.split(r"[\s,]+", os.environ.get("VIDEO_URL", "")) if u]
    if not urls:
        raise SystemExit("VIDEO_URL 이 비어 있습니다.")
    if not API_KEY:
        raise SystemExit("YOUTUBE_API_KEY 가 설정되지 않았습니다.")

    for name, (color, desc) in LABELS.items():
        try:
            gh("POST", "/labels", {"name": name, "color": color, "description": desc})
        except RuntimeError:
            try:
                gh("PATCH", f"/labels/{urllib.parse.quote(name)}", {"color": color, "description": desc})
            except RuntimeError:
                pass

    seen_list = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else []
    seen = set(seen_list)

    for u in urls:
        vid = parse_video_id(u)
        if not vid:
            print(f"[건너뜀] 영상 ID를 찾지 못함: {u}")
            continue
        if vid in seen:
            print(f"[건너뜀] 이미 후보로 등록된 영상: {vid}")
            continue

        params = {"part": "snippet", "id": vid, "key": API_KEY}
        data = request("https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(params))
        items = data.get("items", [])
        if not items:
            print(f"[건너뜀] 영상을 찾을 수 없음(비공개/삭제?): {vid}")
            continue
        sn = items[0]["snippet"]
        title = html.unescape(sn["title"])
        link = f"https://www.youtube.com/watch?v={vid}"
        channel_name = html.unescape(sn["channelTitle"])
        if SERVER == "자동":
            server = guess_server(f"{title} {channel_name}")
        else:
            server = SERVER if SERVER in SERVER_TAGS else None
        server_text = (f"{server}" + (" (자동 추정)" if SERVER == "자동" else "")) if server else "미지정"
        labels = ["candidate"] + ([f"추천-{ROUTE}"] if ROUTE in VALID_ROUTES else [])
        if server:
            labels.append(SERVER_TAGS[server]["label"])
        rec_text = f"`승인-{ROUTE}`" if ROUTE in VALID_ROUTES else "없음 (채널을 직접 선택하세요)"
        body = (
            f"<!-- video:{vid} -->\n{link}\n\n"
            f"- 채널: {html.unescape(sn['channelTitle'])}\n"
            f"- 업로드: {sn['publishedAt']}\n"
            f"- 등록: 수동\n"
            f"- 추천: {rec_text}\n"
            f"- 서버: {server_text}\n\n"
            "연운 관련 영상이 맞으면 라벨을 붙이세요.\n"
            "- `승인` : 추천 채널에 그대로 게시\n"
            "- `승인-기타유튜브` / `승인-스피드런` / `승인-외관` : 채널을 직접 선택해 게시\n\n"
            "서버 표시(`서버-GL` / `서버-CN`)가 틀리면 **승인 전에** 라벨을 바꾸세요.\n\n"
            "아니면 이슈를 그냥 닫으면 됩니다.\n"
        )
        issue = gh("POST", "/issues", {"title": f"[후보] {title}"[:250], "body": body, "labels": labels})
        seen.add(vid)
        seen_list.append(vid)
        print(f"[등록] {title} -> {issue['html_url']}")

        if REVIEW_WEBHOOK:
            try:
                request(REVIEW_WEBHOOK,
                        data=json.dumps({"content": f"🔎 수동 등록: {title}\n{link}\n승인하러 가기: {issue['html_url']}"}).encode(),
                        headers={"Content-Type": "application/json"}, method="POST")
            except Exception as e:
                print(f"[비공개 채널 알림 실패] {e}")

    STATE_FILE.write_text(json.dumps(seen_list[-2000:], indent=1))


if __name__ == "__main__":
    main()
