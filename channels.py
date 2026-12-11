"""감시할 유튜브 채널 목록 (자동 게시). 여기만 수정하면 됩니다.

각 항목:
  name         로그에 표시될 이름
  id           유튜브 채널 ID (UC로 시작)
  mode         "text"(일반 채널) 또는 "forum"(포럼 채널)
  webhook_env  보낼 디스코드 웹훅이 들어 있는 GitHub 시크릿 이름
  server       (선택) "GL" 또는 "CN". 지정하면 게시할 때 봇 이름/[GL]·[CN] 태그가 붙음 (servers.py 참고)
  filter       (선택) 제목/설명에 이 단어들 중 하나라도 있을 때만 게시.
               연운 외 다른 게임 영상도 올리는 채널에 쓰세요. 생략하면 모든 새 영상을 게시.

시크릿 -> 채널 연결
  DISCORD_WEBHOOK_URL              기존 텍스트 채널
  DISCORD_FORUM_WEBHOOK_URL        WWM 삼평방 Speedrun 포럼
  DISCORD_APPROVED_WEBHOOK_URL     기타-유튜브-영상
  DISCORD_APPROVED_WEBHOOK_URL_2   스피드런-dps-영상
  DISCORD_APPROVED_WEBHOOK_URL_3   외관-커스텀-영상
"""

CHANNELS = [
    {"name": "fromage-e", "id": "UCbxIxKqO3T_PkhZgFLsxVCg",
     "mode": "text", "webhook_env": "DISCORD_WEBHOOK_URL"},
    {"name": "emfa1213", "id": "UCxgLmjOYux1dfiuC_2czDcw",
     "mode": "text", "webhook_env": "DISCORD_WEBHOOK_URL"},
    {"name": "WWM 삼평방 Speedrun", "id": "UCYlTdLiS-sQ0R-4RAJ0Icwg",
     "mode": "forum", "webhook_env": "DISCORD_FORUM_WEBHOOK_URL"},

    # ---- 믿을 만한 채널 (승인 없이 정해진 채널로 자동 게시) 예시 ----
    # {"name": "스피드런 유튜버", "id": "UCxxxxxxxxxxxxxxxxxxxxxx",
    #  "mode": "text", "webhook_env": "DISCORD_APPROVED_WEBHOOK_URL_2",
    #  "filter": ["연운", "where winds meet", "wwm", "yeonun"]},
    # {"name": "외관 유튜버", "id": "UCxxxxxxxxxxxxxxxxxxxxxx",
    #  "mode": "text", "webhook_env": "DISCORD_APPROVED_WEBHOOK_URL_3"},
]
