from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pathlib import Path
import json
import time
import os

app = FastAPI()

# =========================
# 1) 질문/답변(캐시) 데이터
# =========================
# qid -> 고정 답변 텍스트 (검수 초보자 가이드: 통제형)
ANSWERS = {
    # Getting Started (3)
    "start_1": (
        "검수(상품/콘텐츠 QA)는 ‘정답 기준’에 맞는지 빠르게 확인하고 기록하는 작업입니다.\n"
        "초보자는 아래 3가지만 먼저 잡으면 됩니다:\n"
        "1) 기준(정책/가이드) 확인\n"
        "2) 핵심 필드(상품명/가격/옵션/이미지/카테고리/판매자) 비교\n"
        "3) 결과를 증빙(스크린샷/URL/시간)과 함께 기록\n"
        "처음엔 정확도보다 ‘누락 없이 체크’가 더 중요합니다."
    ),
    "start_2": (
        "검수 시작 전에 준비하면 실수가 확 줄어요.\n"
        "필수 준비 체크리스트:\n"
        "- 기준 문서(정책/가이드) 최신 버전 확인\n"
        "- 검수 대상의 식별자(상품번호/EPIN/카탈로그ID 등) 확보\n"
        "- 비교 기준 원본 소스(내부 시스템/외부 사이트) 링크 열기\n"
        "- 기록 양식(엑셀/툴)에서 필수 컬럼 확인\n"
        "- 시간/타임존(특히 가격/재고 변동) 메모\n"
        "이 5가지만 하고 시작해도 정확도가 올라갑니다."
    ),
    "start_3": (
        "초보자가 가장 많이 틀리는 포인트는 ‘정확히 무엇을 비교해야 하는지’가 흐려지는 거예요.\n"
        "추천 루틴(1건당 60~90초 목표):\n"
        "① 식별자 확인(상품번호/EPIN)\n"
        "② 상품명 핵심어(브랜드/모델/규격)만 빠르게 스캔\n"
        "③ 가격(판매가/할인가/쿠폰 적용 여부) 확인\n"
        "④ 옵션(색상/용량/수량)과 대표 이미지 확인\n"
        "⑤ 카테고리/속성 값(있다면) 확인\n"
        "⑥ 이상 있으면 증빙 남기고 ‘사유’를 한 문장으로 기록"
    ),

    # Product Name (3)
    "name_1": (
        "상품명 검수는 ‘핵심 정보가 빠졌거나 왜곡됐는지’를 보는 겁니다.\n"
        "특히 초보자는 아래 순서로 보면 좋아요:\n"
        "1) 브랜드/제조사\n"
        "2) 모델명/형번\n"
        "3) 규격(용량/사이즈/수량)\n"
        "4) 구성(본품/리필/세트)\n"
        "5) 금지 표현(과장/오해 소지)\n"
        "핵심 3개(브랜드·모델·규격)만 잡아도 절반은 성공입니다."
    ),
    "name_2": (
        "흔한 실수 3가지:\n"
        "- 모델명 한 글자 차이(예: A12 vs A21)\n"
        "- 수량/단위(예: 1개입 vs 2개입, 500ml vs 0.5L)\n"
        "- 구성(본품+사은품)을 본품처럼 적는 경우\n"
        "의심되면: ‘원본 페이지 스펙/옵션’에서 확정하고 기록하세요."
    ),
    "name_3": (
        "상품명에서 ‘광고성 키워드’는 판단을 흐립니다.\n"
        "초보자 팁:\n"
        "- ‘최고/최저가/정품인증/특가/1위’ 같은 표현은 일단 제외하고\n"
        "- “브랜드 + 모델 + 규격”만 남겨서 비교하세요.\n"
        "결론: 광고 문구보다 스펙이 우선입니다."
    ),

    # Price & Promo (3)
    "price_1": (
        "가격 검수는 ‘같은 조건’에서 비교해야 합니다.\n"
        "체크 순서:\n"
        "1) 판매가(기본)\n"
        "2) 즉시할인/회원할인 적용 여부\n"
        "3) 쿠폰(자동/다운로드) 포함 여부\n"
        "4) 배송비 포함 여부\n"
        "5) 옵션별 가격 차이\n"
        "‘쿠폰 포함인지’만 놓쳐도 결론이 뒤집힐 수 있어요."
    ),
    "price_2": (
        "가격이 계속 바뀌면 이렇게 처리하세요:\n"
        "- 확인 시각(분 단위) 기록\n"
        "- 새로고침 2~3회 후도 변동이면 ‘변동 중’으로 메모\n"
        "- 가능한 경우, 결제창/장바구니 단계에서 최종가 확인\n"
        "초보자는 ‘현재 화면에서 확인 가능한 사실’만 적는 게 안전합니다."
    ),
    "price_3": (
        "할인/프로모션 검수에서 자주 생기는 오해:\n"
        "- ‘최대 혜택가’(조건부)와 ‘즉시 구매가’ 혼동\n"
        "- 특정 카드/멤버십 전용 할인을 일반 할인로 착각\n"
        "기준: ‘모든 사용자에게 기본 적용되는가?’로 먼저 나누면 깔끔해요."
    ),

    # Evidence & Reporting (3)
    "report_1": (
        "검수 결과는 ‘사유 1문장 + 증빙’으로 끝내면 됩니다.\n"
        "좋은 기록 예시:\n"
        "- (사유) 모델명이 원본과 불일치(A12 → A21)\n"
        "- (증빙) 원본 URL, 확인 시각, 해당 영역 스크린샷\n"
        "초보자는 길게 쓰지 말고, ‘누가 봐도 재현 가능한 정보’를 남기세요."
    ),
    "report_2": (
        "스크린샷 팁:\n"
        "- 전체 화면 1장 + 문제 부분 확대 1장 (총 2장)\n"
        "- 주소창(URL)과 시간 정보가 보이면 베스트\n"
        "- 옵션이 문제면 ‘옵션 선택 드롭다운이 열린 상태’로 캡처\n"
        "증빙이 깔끔하면 커뮤니케이션 비용이 확 줄어요."
    ),
    "report_3": (
        "이슈 분류가 필요하면 초보자용으로 이렇게 단순화하세요:\n"
        "A) 명백(즉시 수정 필요)\n"
        "B) 의심(추가 확인 필요)\n"
        "C) 정상(문제 없음)\n"
        "처음부터 세분화하면 오히려 시간만 늘어납니다."
    ),
}

# UI에 보여줄 질문 라벨(프론트용)
QUESTIONS = {
    "Getting Started": [
        ("start_1", "검수(QA)란 뭔가요? 초보자는 어디서 시작해요?"),
        ("start_2", "검수 시작 전에 준비해야 할 것들은?"),
        ("start_3", "초보자용 ‘1건 검수 루틴’ 추천해줘"),
    ],
    "Product Name": [
        ("name_1", "상품명 검수는 무엇을 봐야 하나요?"),
        ("name_2", "상품명에서 자주 틀리는 포인트는?"),
        ("name_3", "광고 문구 때문에 헷갈릴 때는?"),
    ],
    "Price & Promo": [
        ("price_1", "가격 검수 체크 순서는?"),
        ("price_2", "가격이 계속 바뀌면 어떻게 기록해요?"),
        ("price_3", "혜택가/할인가 혼동을 줄이는 방법은?"),
    ],
    "Evidence & Reporting": [
        ("report_1", "결과 기록은 어떻게 남기는 게 좋아요?"),
        ("report_2", "증빙 스크린샷은 어떻게 찍어야 해요?"),
        ("report_3", "이슈 분류를 초보자용으로 단순화하면?"),
    ],
}

# =========================
# 2) 로그 저장(JSONL)
# =========================
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "events.jsonl"

def log_event(event: dict):
    """한 줄 JSON으로 계속 append (로그)."""
    event.setdefault("ts", time.time())
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


# =========================
# 3) 단일 페이지 UI (모달 채팅 / 버튼 고정)
# =========================
HTML = f"""
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>QA Beginner Guide (Controlled)</title>
  <style>
    :root {{
      --bg: #f6f7fb;
      --modal: #ffffff;
      --line: #e6e8ef;
      --text: #1f2430;
      --muted: #6b7280;
      --chip: #f1f2f6;
      --chip-on: #e9e6ff;
      --accent: #4f46e5;
      --shadow: 0 10px 35px rgba(0,0,0,.18);
      --radius: 16px;
    }}
    html, body {{ height: 100%; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, "Noto Sans KR", sans-serif;
      background: var(--bg);
      color: var(--text);
    }}

    /* Page mock (behind modal) */
    .page {{
      padding: 28px;
      opacity: .35;
      filter: blur(0px);
    }}
    .topbar {{
      display:flex; justify-content:space-between; align-items:center;
      padding: 12px 16px; background:#fff; border:1px solid var(--line); border-radius: 12px;
    }}
    .brand {{ font-weight: 800; }}
    .nav {{ display:flex; gap:14px; color: var(--muted); }}
    .btn {{
      background: #fff; border:1px solid var(--line); padding: 10px 12px; border-radius: 10px;
    }}

    /* Modal */
    .overlay {{
      position: fixed; inset: 0;
      background: rgba(0,0,0,.35);
      display:flex; align-items:center; justify-content:center;
      padding: 18px;
    }}
    .modal {{
      width: min(980px, 96vw);
      height: min(680px, 88vh);
      background: var(--modal);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      display:flex; flex-direction:column;
      overflow:hidden;
      border: 1px solid rgba(255,255,255,.4);
    }}
    .modal-header {{
      display:flex; align-items:center; justify-content:space-between;
      padding: 14px 18px;
      border-bottom: 1px solid var(--line);
      background: #fff;
    }}
    .status {{
      display:flex; align-items:center; gap:10px;
      font-weight: 700;
    }}
    .dot {{
      width: 10px; height: 10px; border-radius: 50%;
      background: #22c55e;
      box-shadow: 0 0 0 4px rgba(34,197,94,.18);
    }}
    .close {{
      border:none; background:transparent; font-size: 22px; cursor:pointer;
      color: var(--muted);
      line-height: 1;
    }}

    /* ✅ chat만 스크롤 되게: flex column + min-height:0 */
    .modal-body {{
      flex: 1;
      display: flex;
      flex-direction: column;
      background: linear-gradient(180deg, #fff 0%, #fafbff 100%);
      min-height: 0;
    }}

    .agent {{
      display:flex; flex-direction:column; align-items:center;
      padding: 16px 18px 0 18px;
      gap: 8px;
      flex: 0 0 auto;
    }}
    .avatar {{
      width: 84px; height: 84px; border-radius: 50%;
      display:grid; place-items:center;
      background: radial-gradient(circle at 30% 30%, #e0e7ff, #fff);
      border: 2px solid #f3f4f7;
      box-shadow: 0 12px 25px rgba(0,0,0,.12);
      overflow:hidden;
    }}
    .avatar span {{
      font-size: 30px;
      font-weight: 900;
      color: var(--accent);
    }}
    .agent-name {{
      font-weight: 900;
      color: var(--accent);
    }}
    .agent-sub {{
      font-size: 12px;
      color: var(--muted);
      margin-top: -4px;
    }}

    .chat {{
      flex: 1;
      min-height: 0;
      padding: 12px 18px 10px 18px;
      overflow: auto;
    }}
    .bubble-row {{
      display:flex; gap:10px; margin: 10px 0;
      align-items:flex-end;
    }}
    .bubble-row.user {{ justify-content:flex-end; }}
    .bubble {{
      max-width: 76%;
      padding: 12px 14px;
      border-radius: 16px;
      border: 1px solid var(--line);
      background: #fff;
      white-space: pre-wrap;
      line-height: 1.35;
      font-size: 15px;
    }}
    .bubble.ai {{ background: #ffffff; }}
    .bubble.user {{
      background: #eef2ff;
      border-color: #c7d2fe;
    }}

    /* ✅ 하단 고정 영역 */
    .bottom-area {{
      position: sticky;
      bottom: 0;
      background: #fff;
      border-top: 1px solid var(--line);
      flex: 0 0 auto;
    }}

    .chips {{
      padding: 10px 18px 6px 18px;
      background: #fff;
      display:flex;
      flex-wrap:wrap;
      gap: 8px;
    }}
    .chip {{
      border: 1px solid var(--line);
      background: var(--chip);
      padding: 8px 10px;
      border-radius: 999px;
      cursor:pointer;
      font-size: 13px;
      user-select:none;
    }}
    .chip.active {{
      background: var(--chip-on);
      border-color: #d8d2ff;
    }}

    .composer {{
      padding: 10px 18px 12px 18px;
      background:#fff;
      display:flex; gap:10px;
      align-items:center;
      border-top: 0;
    }}
    .input {{
      flex:1;
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 12px 12px;
      color: var(--muted);
      background: #fafafa;
    }}
    .send {{
      border:none;
      background: var(--accent);
      color:#fff;
      padding: 11px 14px;
      border-radius: 12px;
      font-weight: 800;
      opacity: .55;
      cursor:not-allowed;
    }}
    .hint {{
      font-size: 12px;
      color: var(--muted);
      padding: 0 18px 12px 18px;
      background:#fff;
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="topbar">
      <div class="brand">검수 초보자 가이드</div>
      <div class="nav">
        <div>Home</div><div>Guide</div><div>Practice</div>
      </div>
      <button class="btn">Help</button>
    </div>
  </div>

  <div class="overlay" id="overlay">
    <div class="modal">
      <div class="modal-header">
        <div class="status"><span class="dot"></span><span>Guide Online</span></div>
        <button class="close" id="closeBtn" aria-label="close">×</button>
      </div>

      <div class="modal-body">
        <div class="agent">
          <div class="avatar" title="QA Guide Bot"><span>Q</span></div>
          <div class="agent-name" id="agentName">QA Guide</div>
          <div class="agent-sub">초보자용 선택형 가이드</div>
        </div>

        <div class="chat" id="chat"></div>

        <div class="bottom-area">
          <div class="chips" id="chips"></div>

          <div class="composer">
            <div class="input">자유 입력은 비활성화되어 있습니다. 아래 질문 버튼을 선택해 주세요.</div>
            <button class="send">Send</button>
          </div>

          <div class="hint">※ 실험/교육 통제를 위해 질문은 미리 정의된 선택지로만 진행됩니다.</div>
        </div>
      </div>
    </div>
  </div>

<script>
  // 각 탭/브라우저마다 개인 세션이 되게 sessionStorage 사용
  function uuidv4() {{
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, c => {{
      const r = Math.random() * 16 | 0, v = c === "x" ? r : (r & 0x3 | 0x8);
      return v.toString(16);
    }});
  }}
  let sid = sessionStorage.getItem("sid");
  if(!sid) {{
    sid = uuidv4();
    sessionStorage.setItem("sid", sid);
  }}

  const chat = document.getElementById("chat");
  const chips = document.getElementById("chips");

  const QUESTIONS = {json.dumps(QUESTIONS, ensure_ascii=False)};

  function addBubble(role, text) {{
    const row = document.createElement("div");
    row.className = "bubble-row " + (role === "USER" ? "user" : "ai");

    const bubble = document.createElement("div");
    bubble.className = "bubble " + (role === "USER" ? "user" : "ai");
    bubble.textContent = text;

    row.appendChild(bubble);
    chat.appendChild(row);
    chat.scrollTop = chat.scrollHeight;
  }}

  let activeCategory = null;

  function renderCategories() {{
    chips.innerHTML = "";
    Object.keys(QUESTIONS).forEach(cat => {{
      const c = document.createElement("div");
      c.className = "chip" + (cat === activeCategory ? " active" : "");
      c.textContent = cat;
      c.onclick = () => {{
        activeCategory = cat;
        renderCategories();
        renderQuestions(cat);
      }};
      chips.appendChild(c);
    }});
  }}

  function renderQuestions(cat) {{
    chips.innerHTML = "";

    const back = document.createElement("div");
    back.className = "chip";
    back.textContent = "← categories";
    back.onclick = () => {{
      activeCategory = null;
      renderCategories();
    }};
    chips.appendChild(back);

    QUESTIONS[cat].forEach(([qid, label]) => {{
      const q = document.createElement("div");
      q.className = "chip active";
      q.textContent = label;
      q.onclick = () => {{
        addBubble("USER", label);
        wsSend({{ type: "question", sid, qid, label }});
      }};
      chips.appendChild(q);
    }});
  }}

  renderCategories();

  const wsProto = (location.protocol === "https:") ? "wss" : "ws";
  const ws = new WebSocket(`${{wsProto}}://${{location.host}}/ws?sid=${{encodeURIComponent(sid)}}`);

  function wsSend(obj) {{
    if(ws.readyState === 1) ws.send(JSON.stringify(obj));
  }}

  ws.onopen = () => {{
    wsSend({{ type: "hello", sid }});
  }};

  ws.onmessage = (ev) => {{
    try {{
      const msg = JSON.parse(ev.data);
      if(msg.type === "ai") {{
        addBubble("AI", msg.text);
      }}
    }} catch {{
      // ignore
    }}
  }};

  ws.onerror = () => {{
    addBubble("AI", "[연결 오류] 네트워크 상태를 확인해 주세요.");
  }};

  ws.onclose = () => {{
    addBubble("AI", "[연결 종료] 새로고침하면 다시 연결됩니다.");
  }};

  document.getElementById("closeBtn").onclick = () => {{
    document.getElementById("overlay").style.display = "none";
  }};
</script>
</body>
</html>
"""

@app.get("/")
async def home():
    return HTMLResponse(HTML)

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()

    sid = None
    try:
        sid = ws.query_params.get("sid")
    except Exception:
        sid = None
    sid = (sid or "unknown")[:64]

    client_ip = ws.client.host if ws.client else None
    log_event({"event": "connect", "sid": sid, "ip": client_ip})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"type": "unknown", "raw": raw}

            mtype = payload.get("type")

            if mtype == "hello":
                log_event({"event": "hello", "sid": sid})
                first_msg = (
                    "안녕하세요! 저는 ‘검수 초보자 가이드’입니다.\n"
                    "아래 카테고리에서 질문을 선택하면, 초보자 기준으로 단계별로 안내해드릴게요.\n"
                    "※ 통제를 위해 자유 입력은 비활성화되어 있습니다."
                )
                await ws.send_text(json.dumps({"type": "ai", "text": first_msg}, ensure_ascii=False))

            elif mtype == "question":
                qid = str(payload.get("qid", ""))[:64]
                label = str(payload.get("label", ""))[:200]
                log_event({"event": "question", "sid": sid, "qid": qid, "label": label})

                answer = ANSWERS.get(qid)
                if not answer:
                    answer = "해당 질문은 현재 가이드 구성상 제공되지 않습니다. 다른 질문을 선택해 주세요."
                await ws.send_text(json.dumps({"type": "ai", "text": answer}, ensure_ascii=False))

            else:
                log_event({"event": "blocked_input", "sid": sid, "raw": str(payload)[:500]})
                await ws.send_text(json.dumps({
                    "type": "ai",
                    "text": "자유 입력은 비활성화되어 있습니다. 하단 질문 버튼을 선택해 주세요."
                }, ensure_ascii=False))

    except WebSocketDisconnect:
        log_event({"event": "disconnect", "sid": sid})
    except Exception as e:
        log_event({"event": "error", "sid": sid, "err": str(e)[:300]})
        try:
            await ws.close()
        except Exception:
            pass

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
