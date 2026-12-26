"""구조 점검에서 찾은 버그가 다시 생기지 않는지 확인한다."""

import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from conftest import contents, names, new_thread, run

IDLE = """
SELECT count(*) FROM pg_stat_activity
WHERE datname = 'memo_test' AND state = 'idle in transaction'
"""


def work_once(client):
    from memo.worker import work_once

    return client.portal.call(work_once, client.app.state.agent)


def ask_delete(client, me):
    note = client.post("/notes", json={"content": "지울 것"}, headers=me).json()
    thread = new_thread(client, me)
    assert "approval" in names(run(client, me, thread, text=f"삭제: {note['id']}"))
    return thread


def idle_during(db, call):
    """느린 모델이 답하는 동안 트랜잭션을 연 채 노는 DB 연결의 수."""
    with ThreadPoolExecutor(1) as pool, psycopg.connect(db, autocommit=True) as c:
        future = pool.submit(call)
        time.sleep(0.5)
        assert not future.done()
        count = c.execute(IDLE).fetchone()[0]
        future.result()
    return count


def test_에이전트가_긴_메모를_저장해도_목록이_열린다(client, me):
    run(client, me, new_thread(client, me), text="메모: " + "가" * 2500)
    assert contents(client, me) == ["가" * 2500]


def test_승인_대기_중에는_작업을_받지_않는다(client, me):
    thread = ask_delete(client, me)
    response = client.post(f"/jobs/{thread}", json={"text": "안녕"}, headers=me)
    assert response.status_code == 409
    assert names(run(client, me, thread, approve=True))[-1] == "done"
    assert contents(client, me) == []


def test_먼저_접수된_작업이_있어도_승인_요청은_남는다(client, me):
    note = client.post("/notes", json={"content": "지울 것"}, headers=me).json()
    thread = new_thread(client, me)
    while work_once(client):  # 다른 테스트가 남긴 작업 비우기
        pass
    first, second = (
        client.post(f"/jobs/{thread}", json={"text": text}, headers=me).json()["id"]
        for text in (f"삭제: {note['id']}", "안녕")
    )
    while work_once(client):
        pass
    assert client.get(f"/jobs/{first}", headers=me).json()["status"] == "waiting"
    assert client.get(f"/jobs/{second}", headers=me).json()["status"] == "failed"
    assert names(run(client, me, thread, approve=True))[-1] == "done"
    assert contents(client, me) == []


def test_스트리밍_중에_DB_연결을_붙잡지_않는다(client, me, db):
    thread = new_thread(client, me)
    assert idle_during(db, lambda: run(client, me, thread, text="느리게")) == 0


def test_워커도_실행_중에_DB_연결을_붙잡지_않는다(client, me, db):
    thread = new_thread(client, me)
    while work_once(client):
        pass
    client.post(f"/jobs/{thread}", json={"text": "느리게"}, headers=me)
    assert idle_during(db, lambda: work_once(client)) == 0


def test_빈_메모는_DB도_거절한다(client, me, db):
    note = client.post("/notes", json={"content": "준비"}, headers=me).json()
    with psycopg.connect(db) as c, pytest.raises(psycopg.errors.CheckViolation):
        c.execute("UPDATE notes SET content = '' WHERE id = %s", [note["id"]])
