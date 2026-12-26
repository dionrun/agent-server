-- 학습용(2단계). 실제 테이블은 memo/models/와 migrations/가 만듭니다.
CREATE TABLE users (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  token_hash text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE notes (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  content text NOT NULL CHECK (content <> ''),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX notes_user_created_at_idx ON notes (user_id, created_at DESC);
