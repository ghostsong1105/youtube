#!/usr/bin/env python3
"""후보 이슈에 승인 라벨이 붙으면 해당 채널(텍스트/포럼 자동 판별)에 게시하고 이슈를 닫는다.

  승인-기타유튜브 / 승인-스피드런 / 승인-외관 : 그 채널에 게시
  승인                                          : 이슈에 붙은 '추천-*' 라벨의 채널에 게시
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from servers import decorate, server_from_labels

UA = "Mozilla/5.0 (yt-discord-notifier)"
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "")

# 라벨 -> 웹훅 시크릿 이름. 채널을 늘리려면 한 줄 추가하고 approve.yml 의 env 에도 같은 시크릿을 추가하세요.
ROUTES = {
    "승인-기타유튜브": "DISCORD_APPROVED_WEBHOOK_URL",     # 기타-유튜브-영상
    "승인-스피드런":   "DISCORD_APPROVED_WEBHOOK_URL_2",   # 스피드런-dps-영상
    "승인-외관":       "DISCORD_APPROVED_WEBHOOK_URL_3",   # 외관-커스텀-영상
}


def request(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        host = urllib.parse.urlparse(url).netloc  # 웹훅 토큰이 로그/댓글에 남지 않게 호스트만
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


def send(webhook, link, title, server=None):
    """게시 후 채널 종류(텍스트/포럼)를 반환. server(GL/CN)가 있으면 이름/태그를 입힌다."""
    headers = {"Content-Type": "application/json"}
    try:
        # 일반 텍스트 채널이면 이대로 전송됨
        payload = decorate({"content": f"📺 새 영상\n{link}"}, server)
        request(webhook, data=json.dumps(payload).encode(), headers=headers, method="POST")
        return "텍스트"
    except RuntimeError as e:
        if "thread_name" not in str(e):
            raise
    # 포럼 채널이면 영상 제목으로 새 게시글(스레드) 생성
    payload = decorate({"content": link, "thread_name": title[:100]}, server)
    request(webhook, data=json.dumps(payload).encode(), headers=headers, method="POST")
    return "포럼"


def main():
    n = os.environ["ISSUE_NUMBER"]
    label = os.environ["LABEL"]

    issue = gh("GET", f"/issues/{n}")
    names = {l["name"] for l in issue.get("labels", [])}
    if "candidate" not in names:
        print("후보 이슈가 아니어서 건너뜀")
        return

    m = re.search(r"<!-- video:([A-Za-z0-9_-]{11}) -->", issue.get("body") or "")
    if not m:
        print("영상 ID를 찾지 못함")
        return
    server = server_from_labels(names)   # GL / CN / None
    link = f"https://www.youtube.com/watch?v={m.group(1)}"
    title = re.sub(r"^\[후보\]\s*", "", issue["title"])

    # 어느 채널에 올릴지 결정
    if label in ROUTES:
        targets = [label]
    elif label == "승인":
        targets = ["승인-" + x[len("추천-"):] for x in sorted(names) if x.startswith("추천-")]
        targets = [t for t in targets if t in ROUTES]
        if not targets:
            gh("POST", f"/issues/{n}/comments",
               {"body": "⚠️ 추천 라벨이 없어서 채널을 정할 수 없어요. `승인-기타유튜브` / `승인-스피드런` / `승인-외관` 중 하나를 붙여 주세요."})
            return
    else:
        print(f"알 수 없는 라벨: {label}")
        return

    done, failed = [], False
    for t in targets:
        posted_label = "게시됨-" + t.split("-", 1)[1]
        if posted_label in names:
            print(f"이미 {t} 채널에 게시된 이슈라 건너뜀")
            continue
        secret_name = ROUTES[t]
        webhook = os.environ.get(secret_name, "")
        if not webhook:
            gh("POST", f"/issues/{n}/comments", {"body": f"❌ {secret_name} 시크릿이 설정되어 있지 않습니다. ({t})"})
            failed = True
            continue
        try:
            kind = send(webhook, link, title, server)
        except RuntimeError as e:
            gh("POST", f"/issues/{n}/comments", {"body": f"❌ 디스코드 전송 실패 ({t}): {e}"})
            failed = True
            continue
        gh("POST", f"/issues/{n}/labels", {"labels": [posted_label]})
        done.append(f"`{t}`({kind})")

    if done:
        gh("POST", f"/issues/{n}/comments", {"body": f"✅ {', '.join(done)} 채널에 게시했습니다." + (f" (서버 표시: {server})" if server else "")})
        if not failed:
            gh("PATCH", f"/issues/{n}", {"state": "closed", "state_reason": "completed"})
        print(f"게시 완료: {title}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
