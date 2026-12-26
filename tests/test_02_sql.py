import psycopg
import pytest


@pytest.fixture
def cur(empty_db, target):
    path = target / "schema.sql"
    assert path.exists(), "schema.sql 파일을 만들어 주세요"
    connection = psycopg.connect(empty_db)
    cursor = connection.cursor()
    cursor.execute("CREATE SCHEMA practice; SET search_path TO practice")
    cursor.execute(path.read_text())
    yield cursor
    connection.rollback()
    connection.close()


def add_user(cur, token="t1"):
    return cur.execute(
        "INSERT INTO users (token_hash) VALUES (%s) RETURNING id", [token]
    ).fetchone()[0]


def test_메모를_넣을_수_있다(cur):
    user = add_user(cur)
    row = cur.execute(
        "INSERT INTO notes (user_id, content) VALUES (%s, '우유') RETURNING id, created_at",
        [user],
    ).fetchone()
    assert row[0] and row[1].tzinfo, "created_at은 시간대가 있는 timestamptz여야 합니다"


def test_없는_사용자의_메모는_거절한다(cur):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        cur.execute("INSERT INTO notes (user_id, content) VALUES (999999, '우유')")


def test_내용이_없으면_거절한다(cur):
    with pytest.raises(psycopg.errors.NotNullViolation):
        cur.execute(
            "INSERT INTO notes (user_id, content) VALUES (%s, NULL)", [add_user(cur)]
        )


def test_빈_내용도_거절한다(cur):
    with pytest.raises(psycopg.errors.CheckViolation):
        cur.execute(
            "INSERT INTO notes (user_id, content) VALUES (%s, '')", [add_user(cur)]
        )


def test_토큰은_겹칠_수_없다(cur):
    add_user(cur, "same")
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_user(cur, "same")


def test_내_메모_목록은_인덱스를_쓴다(cur):
    a, b = add_user(cur, "a"), add_user(cur, "b")
    cur.execute(
        "INSERT INTO notes (user_id, content) SELECT CASE WHEN n %% 1000 = 0 THEN %s ELSE %s END, 'x'"
        " FROM generate_series(1, 20000) n",
        [a, b],
    )
    cur.execute("ANALYZE notes")
    plan = cur.execute(
        "EXPLAIN SELECT * FROM notes WHERE user_id = %s ORDER BY created_at DESC LIMIT 20",
        [a],
    ).fetchall()
    text = "\n".join(line for (line,) in plan)
    assert "Seq Scan" not in text, (
        f"전체를 훑고 있습니다. 인덱스를 추가해 보세요.\n{text}"
    )
