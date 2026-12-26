"""테스트 준비.

테스트는 memo_test라는 별도 DB를 지우고 다시 만들며 진행합니다. 평소 쓰는 DB는 건드리지 않습니다.
"""

import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from sqlalchemy.engine import make_url

ROOT = Path(__file__).parent.parent


def pytest_configure(config):
    from memo.core.config import settings

    url = make_url(settings.database_url).set(database="memo_test")
    config.plain_url = url.set(drivername="postgresql")
    # 이 프로세스가 쓸 설정과, 테스트가 띄우는 서버와 alembic이 쓸 환경 변수를 함께 바꾼다.
    settings.database_url = url.render_as_string(hide_password=False)
    settings.model = "practice"
    settings.model_timeout = 1
    os.environ["DATABASE_URL"] = settings.database_url
    os.environ["MODEL"] = settings.model
    os.environ["MODEL_TIMEOUT"] = "1"


@pytest.fixture(scope="session")
def target() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def empty_db(request) -> str:
    url = request.config.plain_url
    admin = url.set(database="postgres").render_as_string(hide_password=False)
    try:
        with psycopg.connect(admin, autocommit=True) as connection:
            connection.execute("DROP DATABASE IF EXISTS memo_test WITH (FORCE)")
            connection.execute("CREATE DATABASE memo_test")
    except psycopg.OperationalError as error:
        pytest.fail(
            f"PostgreSQL에 연결하지 못했습니다. 켜져 있는지, .env의 주소가 맞는지 보세요.\n{error}"
        )
    return url.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def db(empty_db, target) -> str:
    """마이그레이션을 적용한 DB."""
    done = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=target,
        check=False,
        capture_output=True,
        text=True,
        env=os.environ | {"PYTHONPATH": str(target)},
    )
    if done.returncode:
        pytest.fail(f"alembic upgrade head가 실패했습니다.\n{done.stderr[-1500:]}")
    return empty_db


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from memo.main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def signup(client) -> dict:
    """새 사용자의 인증 헤더."""
    response = client.post("/users")
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def me(client) -> dict:
    return signup(client)


def read_events(response) -> list[SimpleNamespace]:
    assert response.status_code == 200, response.text
    events = []
    for block in re.split(r"\r?\n\r?\n", response.text):
        fields = dict(
            line.split(": ", 1) for line in block.splitlines() if ": " in line
        )
        if "event" in fields:
            events.append(
                SimpleNamespace(event=fields["event"], data=json.loads(fields["data"]))
            )
    return events


def run(client, headers, thread_id, **body) -> list[SimpleNamespace]:
    return read_events(
        client.post(f"/threads/{thread_id}/runs", json=body, headers=headers)
    )


def new_thread(client, headers) -> str:
    response = client.post("/threads", headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def names(events) -> list[str]:
    return [e.event for e in events]


def contents(client, headers, q="") -> list[str]:
    return [
        n["content"]
        for n in client.get("/notes", params={"q": q}, headers=headers).json()
    ]


class Server:
    """진짜 서버 프로세스. 강제로 죽여 볼 수 있다."""

    def __init__(self, target: Path):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.target = target
        self.url = f"http://127.0.0.1:{self.port}"

    def start(self):
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "memo.main:app",
                "--port",
                str(self.port),
            ],
            cwd=self.target,
            env=os.environ | {"PYTHONPATH": str(self.target)},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", self.port)) == 0:
                    return
            time.sleep(0.1)
        pytest.fail("서버가 10초 안에 켜지지 않았습니다")

    def kill(self):
        self.process.kill()
        self.process.wait()


@pytest.fixture
def server(db, target):
    server = Server(target)
    server.start()
    yield server
    server.kill()
