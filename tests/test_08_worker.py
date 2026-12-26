import asyncio

import pytest
from conftest import contents, new_thread, signup


def add_job(client, me, text, thread=None):
    thread = thread or new_thread(client, me)
    response = client.post(f"/jobs/{thread}", json={"text": text}, headers=me)
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    return response.json()["id"]


def status(client, me, job_id):
    return client.get(f"/jobs/{job_id}", headers=me).json()


def work(client, workers=1):
    """서버와 같은 이벤트 루프에서 워커 여러 개를 할 일이 없을 때까지 돌린다."""
    from memo.worker import work_once

    async def worker():
        count = 0
        while await work_once(client.app.state.agent):
            count += 1
        return count

    async def all_workers():
        return await asyncio.gather(*(worker() for _ in range(workers)))

    return client.portal.call(all_workers)


@pytest.fixture(autouse=True)
def empty_queue(client):
    work(client)


def test_요청은_바로_끝나고_워커가_처리한다(client, me):
    job = add_job(client, me, "메모: 나중에 저장")
    assert contents(client, me) == []
    work(client)
    done = status(client, me, job)
    assert done["status"] == "done" and "저장했습니다" in done["output"]
    assert contents(client, me) == ["나중에 저장"]


def test_워커가_여럿이어도_한_번씩만_처리한다(client, me):
    jobs = [add_job(client, me, f"메모: {n}") for n in range(12)]
    counts = work(client, workers=4)
    assert sum(counts) == 12
    assert sorted(contents(client, me), key=int) == [str(n) for n in range(12)]
    assert {status(client, me, j)["status"] for j in jobs} == {"done"}


def test_잠긴_작업은_기다리지_않고_건너뛴다(client, me, db):
    import psycopg

    first, second = add_job(client, me, "안녕"), add_job(client, me, "안녕")
    with psycopg.connect(db) as other:
        other.execute("SELECT 1 FROM jobs WHERE id = %s FOR UPDATE", [first])

        async def limited():
            from memo.worker import work_once

            return await asyncio.wait_for(work_once(client.app.state.agent), 5)

        assert client.portal.call(limited)
        assert status(client, me, second)["status"] == "done"
        assert status(client, me, first)["status"] == "queued"


def test_실패한_작업도_기록하고_다음으로_넘어간다(client, me):
    bad, good = add_job(client, me, "오류"), add_job(client, me, "안녕")
    work(client)
    assert status(client, me, bad)["status"] == "failed"
    assert status(client, me, good)["status"] == "done"


def test_승인이_필요하면_기다린다(client, me):
    note = client.post("/notes", json={"content": "지울 것"}, headers=me).json()
    job = add_job(client, me, f"삭제: {note['id']}")
    work(client)
    assert status(client, me, job)["status"] == "waiting"
    assert contents(client, me) == ["지울 것"]


def test_남의_작업은_볼_수_없다(client, me):
    job = add_job(client, me, "안녕")
    assert client.get(f"/jobs/{job}", headers=signup(client)).status_code == 404
