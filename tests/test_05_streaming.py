from uuid import uuid4

from conftest import contents, names, new_thread, run, signup


def test_답을_조각으로_보낸다(client, me):
    events = run(client, me, new_thread(client, me), text="안녕")
    tokens = [e.data for e in events if e.event == "token"]
    assert len(tokens) > 1, "한 번에 보내지 말고 조각마다 보내세요"
    assert "".join(tokens).startswith("안녕하세요")
    assert names(events)[-1] == "done"


def test_에이전트가_만든_메모가_API에도_보인다(client, me):
    run(client, me, new_thread(client, me), text="메모: 우유 사기")
    assert contents(client, me) == ["우유 사기"]


def test_도구_결과는_token으로_보내지_않는다(client, me):
    client.post("/notes", json={"content": "표식"}, headers=me)
    events = run(client, me, new_thread(client, me), text="찾기: 표식")
    assert "".join(e.data for e in events if e.event == "token").count("표식") == 1


def test_에이전트도_남의_메모를_못_본다(client):
    a, b = signup(client), signup(client)
    client.post("/notes", json={"content": "a의 비밀"}, headers=a)
    events = run(client, b, new_thread(client, b), text="찾기: 비밀")
    assert "a의 비밀" not in str(events)


def test_남의_대화에는_들어갈_수_없다(client):
    a, b = signup(client), signup(client)
    thread = new_thread(client, a)
    for headers, thread_id, expected in [
        (b, thread, 404),
        (a, uuid4(), 404),
        ({}, thread, 401),
    ]:
        response = client.post(
            f"/threads/{thread_id}/runs", json={"text": "안녕"}, headers=headers
        )
        assert response.status_code == expected
