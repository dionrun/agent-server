# agent-server: 메모 비서 에이전트 서버

말로 부탁하면 메모를 저장하고, 찾고, 지워주는 AI 에이전트 백엔드입니다.
FastAPI, PostgreSQL, SQLAlchemy 2.0, LangChain, LangGraph를 공부하며 만들었습니다.

## 할 수 있는 것

- 사용자별 토큰 인증과 메모 저장, 검색, 삭제 API
- 에이전트 대화를 SSE로 스트리밍 (도구 호출 내역 포함)
- 대화 기록을 PostgreSQL 체크포인터에 저장
- 삭제 전에 사람의 승인을 받고 이어서 실행
- 오래 걸리는 실행은 작업으로 저장하고 별도 워커가 처리
- 모델 타임아웃, 반복 횟수 제한, 같은 도구 호출의 중복 저장 방지

## 실행 방법

macOS 기준입니다. API 키 없이 연습용 모델로 동작합니다.

### 1. 준비

```bash
brew install uv postgresql@17
brew services start postgresql@17
"$(brew --prefix postgresql@17)/bin/createdb" memo
```

### 2. 설정

저장소 폴더에 `.env` 파일을 만듭니다. 이 파일은 커밋하지 않습니다.

```
DATABASE_URL=postgresql+psycopg://localhost:5432/memo
MODEL=practice
MODEL_TIMEOUT=30
```

### 3. 설치와 DB 마이그레이션

```bash
uv sync
uv run alembic upgrade head
```

### 4. 실행

터미널 두 개를 씁니다.

```bash
uv run fastapi dev memo/main.py      # 서버
uv run python -m memo.worker         # 워커 (백그라운드 작업용)
```

- 데모 화면: http://127.0.0.1:8000/demo/
- API 문서: http://127.0.0.1:8000/docs

### 5. 테스트

`memo_test`라는 별도 DB를 지우고 다시 만들며 실행합니다.

```bash
uv run pytest
```

## 연습용 모델이 알아듣는 말

| 입력 | 동작 |
| --- | --- |
| `메모: 우유 사기` | 메모 저장 |
| `찾기: 우유` | 메모 검색 |
| `삭제: 1` | 1번 메모 삭제 (승인 필요) |
| `느리게`, `반복`, `오류` | 실패 상황 재현 |

## API

`POST /users`로 받은 토큰을 `Authorization: Bearer <토큰>` 헤더에 넣습니다.

| 메서드와 주소 | 설명 |
| --- | --- |
| `POST /users` | 사용자 만들기 |
| `POST /notes`, `GET /notes?q=` | 메모 저장, 검색 |
| `GET /notes/{id}`, `DELETE /notes/{id}` | 메모 조회, 삭제 |
| `POST /threads` | 새 대화 |
| `POST /threads/{thread_id}/runs` | 에이전트 실행 (SSE). `{"text": ...}` 또는 `{"approve": true}`, 거절은 `{"approve": false}` |
| `POST /jobs/{thread_id}` | 백그라운드 작업 접수 |
| `GET /jobs/{job_id}` | 작업 상태 조회 |

### SSE 이벤트

`POST /threads/{thread_id}/runs`는 아래 이벤트를 차례로 보냅니다. `data`는 모두 JSON입니다.

| 이벤트 | `data` | 뜻 |
| --- | --- | --- |
| `token` | `"안녕하세요. "` | 답의 글자 조각. 이어 붙이면 전체 답이 된다 |
| `node` | `{"node", "tool_calls", "tool_results"}` | 그래프의 노드 하나가 끝남 |
| `approval` | `{"action": "delete_note", "note_id": 1}` | 승인이 필요함. `approve`로 답한다 |
| `error` | `"답을 만드는 중에 문제가 생겼어요."` | 실패로 끝남 |
| `done` | `{}` | 정상으로 끝남. 승인 대기로 멈출 때도 온다 |

### 409가 나오는 경우

- 승인을 기다리는 대화에 `text`나 새 작업을 보낼 때
- 기다리는 승인이 없는데 `approve`를 보낼 때

## 구조

```
memo/
  main.py          # app, lifespan, 라우터 등록
  dependencies.py  # 여러 라우터가 함께 쓰는 의존성
  worker.py        # 백그라운드 작업 처리
  core/            # 설정, DB, 인증
  models/          # 테이블
  schemas/         # 요청과 응답의 모양
  services/        # 메모 DB 로직, 에이전트 실행
  routers/         # API
  agent/           # 모델, 루프, 도구, 그래프
migrations/        # Alembic
demo/              # 확인용 화면
tests/             # 자동 테스트
```

## 프롬프트 인젝션에 대한 방어

메모 내용에 섞인 지시를 모델이 따를 수 있다고 가정합니다. 문구를 걸러내지 않고, 도구에서 피해를 막습니다.

- 삭제는 사람이 승인해야 실행됩니다.
- 사용자 ID는 모델이 아니라 로그인 토큰에서 옵니다. 남의 메모는 지울 수 없습니다.

## 아직 약한 부분

- 워커가 처리 중에 죽으면 작업이 `running`에 멈춥니다.
- 승인 대기(`waiting`) 작업을 이어서 실행하는 API가 없습니다. `/runs`로 승인해도 작업 상태는 `waiting`으로 남습니다.
- 먼저 접수한 작업이 승인 대기에 들어가면, 같은 대화의 다음 작업은 실행되지 않고 `failed`가 됩니다.
- 같은 대화의 작업 두 개를 워커 두 개가 동시에 처리할 수 있습니다.
- DB 연결이 끊기면 `/runs`와 워커는 재시작해야 합니다. 체크포인터가 연결 하나만 쓰기 때문입니다.
- 승인 화면에 메모 번호만 보입니다.
- 메모 저장은 승인 없이 실행됩니다.

## 공부 자료

따라 만든 학습 플로우는 [docs/study-plan.md](docs/study-plan.md)에 있습니다.
