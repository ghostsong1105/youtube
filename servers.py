"""서버(글로벌/중국) 구분: 자동 추정, 라벨 읽기, 디스코드 메시지 꾸미기.

GL/CN 표시는 두 가지로 나타납니다.
  1) 웹훅 보내는 이름(username) 변경  : "연운 GL" / "연운 CN"
  2) 앞에 태그                        : [GL] / [CN]  (포럼 채널은 게시글 제목 앞)
이름/태그는 아래 SERVER_TAGS 에서 바꿀 수 있습니다. avatar_url 을 넣으면 프로필 이미지도 바뀝니다.
"""
import re

SERVER_TAGS = {
    "GL": {"label": "서버-GL", "username": "연운 GL", "prefix": "[GL]"},
    "CN": {"label": "서버-CN", "username": "연운 CN", "prefix": "[CN]"},
    # "CN": {..., "avatar_url": "https://.../cn.png"},   # (선택) 프로필 이미지
}

# 제목/채널명으로 서버를 추정하는 규칙 (틀리면 이슈에서 라벨을 바꾸면 됨)
CN_PATTERN = re.compile(r"(?i)\bCN\b|china|chinese|중국|중섭|国服|中国|燕云|[\u4e00-\u9fff]")
GL_PATTERN = re.compile(r"(?i)\bGL\b|global|글로벌|글섭")


def guess_server(text):
    """'GL' / 'CN' / None. 둘 다 걸리거나 아무것도 안 걸리면 None."""
    is_cn = bool(CN_PATTERN.search(text or ""))
    is_gl = bool(GL_PATTERN.search(text or ""))
    if is_cn and not is_gl:
        return "CN"
    if is_gl and not is_cn:
        return "GL"
    return None


def server_from_labels(label_names):
    """이슈 라벨에서 서버를 읽는다. 둘 다 붙어 있으면(모호) None."""
    found = [k for k, t in SERVER_TAGS.items() if t["label"] in label_names]
    return found[0] if len(found) == 1 else None


def decorate(payload, server):
    """웹훅 payload에 서버 표시(이름 + 태그)를 입힌다. server가 없으면 그대로."""
    tag = SERVER_TAGS.get(server)
    if not tag:
        return payload
    p = dict(payload)
    p["username"] = tag["username"]
    if tag.get("avatar_url"):
        p["avatar_url"] = tag["avatar_url"]
    if "thread_name" in p:                      # 포럼: 게시글 제목 앞에
        p["thread_name"] = f"{tag['prefix']} {p['thread_name']}"[:100]
    else:                                       # 텍스트: 메시지 첫 줄 앞에
        p["content"] = f"{tag['prefix']} {p['content']}"
    return p
