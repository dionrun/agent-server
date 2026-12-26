def test_만들고_읽는다(client, me):
    made = client.post("/notes", json={"content": "우유 사기"}, headers=me)
    assert made.status_code == 201
    note = made.json()
    assert note["content"] == "우유 사기"
    assert {"id", "content", "created_at"} == set(note)
    assert client.get(f"/notes/{note['id']}", headers=me).json() == note


def test_단어로_찾는다(client, me):
    for content in ["빵 사기", "책 읽기"]:
        client.post("/notes", json={"content": content}, headers=me)
    found = client.get("/notes", params={"q": "빵"}, headers=me).json()
    assert [n["content"] for n in found] == ["빵 사기"]


def test_지우면_없어진다(client, me):
    note = client.post("/notes", json={"content": "잠깐"}, headers=me).json()
    assert client.delete(f"/notes/{note['id']}", headers=me).status_code == 204
    assert client.get(f"/notes/{note['id']}", headers=me).status_code == 404
    assert client.delete(f"/notes/{note['id']}", headers=me).status_code == 404


def test_잘못된_입력은_422(client, me):
    for body in [{}, {"content": ""}, {"content": "가" * 2001}, {"content": None}]:
        assert client.post("/notes", json=body, headers=me).status_code == 422, body
    assert client.get("/notes/abc", headers=me).status_code == 422
