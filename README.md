# YouTube → Discord 알림 봇

GitHub Actions로 동작하는 유튜브 → 디스코드 알림 봇입니다.

## 기능

1. **채널 자동 게시** (10분마다) - `channels.py` 에 등록한 채널에 새 영상이 올라오면 지정한 디스코드 채널로 바로 게시
   - 채널마다 보낼 웹훅(텍스트/포럼)을 따로 지정, 선택적으로 `filter` 단어가 있는 영상만 게시
2. **키워드 후보 + 승인** (3시간마다) - 키워드로 검색한 영상을 GitHub 이슈로 올리고, 검색어에 따라 **추천 채널**을 표시.
   라벨을 붙이면 해당 채널에 게시
3. **수동 등록** - 검색에 안 잡히는 영상은 URL을 넣어 후보로 등록

## 파일 구조

```
channels.py                 자동 게시할 채널 목록 (여기만 수정)
servers.py                  서버(글로벌/중국) 구분: 자동 추정 + 봇 이름/태그 설정
yt_to_discord.py            채널 RSS 감시 -> 디스코드 (자동 게시)
search_candidates.py        키워드 검색 -> 후보 이슈 + 추천 라벨
approve.py                  승인 라벨 -> 해당 채널에 게시
add_video.py                URL로 직접 후보 등록
.github/workflows/
  notify.yml                yt_to_discord.py 를 10분마다 실행
  search.yml                search_candidates.py 를 3시간마다 실행
  approve.yml               승인 라벨이 붙으면 approve.py 실행
  add_video.yml             URL을 입력해 수동으로 후보 등록 (Run workflow)
```

`seen.json`, `candidates.json` 은 봇이 자동으로 만들고 커밋합니다 (이미 처리한 영상 기록). 지우지 마세요.

## 설정

### Secrets (Settings → Secrets and variables → Actions)

| 이름 | 용도 |
|---|---|
| `DISCORD_WEBHOOK_URL` | 기존 텍스트 채널 웹훅 |
| `DISCORD_FORUM_WEBHOOK_URL` | WWM 삼평방 Speedrun 포럼 웹훅 |
| `YOUTUBE_API_KEY` | 키워드 검색용 YouTube Data API v3 키 |
| `DISCORD_APPROVED_WEBHOOK_URL` | 기타-유튜브-영상 채널 웹훅 |
| `DISCORD_APPROVED_WEBHOOK_URL_2` | 스피드런-dps-영상 채널 웹훅 |
| `DISCORD_APPROVED_WEBHOOK_URL_3` | 외관-커스텀-영상 채널 웹훅 |
| `DISCORD_REVIEW_WEBHOOK_URL` | (선택) 후보 알림을 받을 비공개 채널 웹훅 |

### 저장소 설정

- Settings → Actions → General → Workflow permissions → **Read and write permissions**
- Settings → General → Features → **Issues** 체크

## 사용

### 후보 승인

후보 이슈(`[후보] 제목`)의 본문에 **추천 라벨**이 적혀 있습니다.

| 라벨 | 동작 |
|---|---|
| `승인` | 추천 라벨의 채널에 그대로 게시 (가장 간단) |
| `승인-기타유튜브` | 기타-유튜브-영상 채널에 게시 |
| `승인-스피드런` | 스피드런-dps-영상 채널에 게시 |
| `승인-외관` | 외관-커스텀-영상 채널에 게시 |

게시 후 이슈는 자동으로 닫히고 `게시됨-*` 라벨이 붙습니다. 아니면 이슈를 그냥 닫으세요 (다시 후보로 올라오지 않음).

### 서버 구분 (글로벌 GL / 중국 CN)

후보 이슈에는 제목/채널명으로 **자동 추정한 서버 라벨**(`서버-GL` / `서버-CN`)이 붙습니다. 틀리면 승인 전에 라벨을 바꾸세요.
게시할 때 라벨에 따라 봇 이름이 `연운 GL` / `연운 CN` 으로 바뀌고, 메시지 앞(포럼은 게시글 제목 앞)에 `[GL]` / `[CN]` 이 붙습니다.
서버 라벨이 없거나 둘 다 붙어 있으면 표시 없이 게시됩니다.
이름, 태그, 추정 규칙은 `servers.py` 에서 수정합니다. 자동 게시 채널은 `channels.py` 에 `"server": "CN"` 을 넣으면 됩니다.

### 믿을 만한 채널 자동 게시

`channels.py` 의 `CHANNELS` 에 채널을 추가하고 `webhook_env` 로 보낼 채널을 지정하세요 (파일 안 예시 참고).
다른 게임 영상도 올리는 채널이면 `filter` 로 연운 관련 단어를 지정하세요.
등록된 채널은 키워드 검색 후보에서 자동으로 제외됩니다.
새로 추가한 채널은 첫 실행 때 기존 영상을 기록만 하고 게시하지 않습니다.

### 수정 포인트

- 감시 채널: `channels.py`
- 검색 키워드 / 추천 규칙 / 기간 / 개수: `search_candidates.py` 위쪽 `KEYWORDS`, `KEYWORD_ROUTES`, `LOOKBACK_DAYS`, `MAX_RESULTS`
- 라벨 ↔ 웹훅 연결: `approve.py` 의 `ROUTES`
