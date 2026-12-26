import subprocess
import sys

import psycopg
from conftest import contents, signup


def test_토큰이_없거나_틀리면_401(client):
    assert client.get("/notes").status_code == 401
    assert (
        client.get("/notes", headers={"Authorization": "Bearer nope"}).status_code
        == 401
    )


def test_남의_메모는_없는_것처럼_보인다(client):
    a, b = signup(client), signup(client)
    note = client.post("/notes", json={"content": "a의 비밀"}, headers=a).json()
    assert client.get(f"/notes/{note['id']}", headers=b).status_code == 404
    assert client.delete(f"/notes/{note['id']}", headers=b).status_code == 404
    assert contents(client, b) == []
    assert contents(client, a) == ["a의 비밀"]


def test_최신_메모가_먼저_온다(client, me):
    for content in ["하나", "둘", "셋"]:
        client.post("/notes", json={"content": content}, headers=me)
    assert contents(client, me) == ["셋", "둘", "하나"]


def test_퍼센트_기호도_글자로_찾는다(client, me):
    for content in ["할인 50%", "할인 없음"]:
        client.post("/notes", json={"content": content}, headers=me)
    assert contents(client, me, q="%") == ["할인 50%"]


def test_토큰_원문을_저장하지_않는다(client, me, db):
    token = me["Authorization"].removeprefix("Bearer ")
    with psycopg.connect(db) as connection:
        rows = connection.execute("SELECT users::text FROM users").fetchall()
    assert not any(token in row for (row,) in rows)


def test_모델과_마이그레이션이_일치한다(client, target):
    # client가 서버를 한 번 켰으므로 6단계부터는 체크포인트 테이블도 있는 상태다
    done = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=target,
        check=False,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": str(target)},
    )
    assert done.returncode == 0, done.stdout[-1500:] + done.stderr[-1500:]
