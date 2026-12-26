import httpx
import pytest
from conftest import contents, names, new_thread, run, signup


def ask_delete(client, me):
    note = client.post("/notes", json={"content": "지울 것"}, headers=me).json()
    thread = new_thread(client, me)
    events = run(client, me, thread, text=f"삭제: {note['id']}")
    approval = next((e for e in events if e.event == "approval"), None)
    assert approval, "삭제하기 전에 approval 이벤트로 물어봐야 합니다"
    assert approval.data == {"action": "delete_note", "note_id": note["id"]}
    return thread


def test_승인_전에는_지우지_않는다(client, me):
    ask_delete(client, me)
    assert contents(client, me) == ["지울 것"]


def test_승인하면_지운다(client, me):
    thread = ask_delete(client, me)
    assert names(run(client, me, thread, approve=True))[-1] == "done"
    assert contents(client, me) == []


def test_거절하면_지우지_않는다(client, me):
    thread = ask_delete(client, me)
    assert names(run(client, me, thread, approve=False))[-1] == "done"
    assert contents(client, me) == ["지울 것"]


def test_순서가_맞지_않는_요청은_409(client, me):
    thread = ask_delete(client, me)
    url = f"/threads/{thread}/runs"
    assert client.post(url, json={"text": "안녕"}, headers=me).status_code == 409
    run(client, me, thread, approve=False)
    assert client.post(url, json={"approve": True}, headers=me).status_code == 409


def test_남이_대신_승인할_수_없다(client, me):
    thread = ask_delete(client, me)
    other = signup(client)
    response = client.post(
        f"/threads/{thread}/runs", json={"approve": True}, headers=other
    )
    assert response.status_code == 404
    assert contents(client, me) == ["지울 것"]


def test_text와_approve는_하나만(client, me):
    thread = new_thread(client, me)
    for body in [{}, {"text": "안녕", "approve": True}]:
        assert (
            client.post(f"/threads/{thread}/runs", json=body, headers=me).status_code
            == 422
        )


def test_강제_종료_후에도_이어서_실행한다(server):
    with httpx.Client(base_url=server.url, timeout=10, trust_env=False) as client:
        me = signup(client)
        thread = ask_delete(client, me)
        server.kill()
        with pytest.raises(httpx.TransportError):
            client.get("/notes", headers=me)
        server.start()
        assert contents(client, me) == ["지울 것"]
        assert names(run(client, me, thread, approve=True))[-1] == "done"
        assert contents(client, me) == []
