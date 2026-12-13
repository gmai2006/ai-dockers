"""Minimal client for the local Qwen3-Coder server (OpenAI-compatible API, standard library only).

    python examples/client.py                       # asks the model to convert a small MySQL procedure
    QWEN_URL=http://qwen3-coder:8080/v1 python ...  # from a container on the loveland-shared network

The same endpoint works with the `openai` package:
    OpenAI(base_url="http://localhost:8095/v1", api_key="unused").chat.completions.create(...)
"""

from __future__ import annotations

import json
import os
import urllib.request

BASE_URL = os.environ.get("QWEN_URL", "http://localhost:8095/v1")
MODEL = os.environ.get("QWEN_MODEL", "qwen3-coder-30b")
API_KEY = os.environ.get("LLAMA_API_KEY", "")

SYSTEM = (
    "You convert MySQL 8 stored routines to PostgreSQL 18 PL/pgSQL. "
    "Return only SQL in a single ```sql block. Do not invent tables or columns."
)


def chat(user: str, *, system: str = SYSTEM, max_tokens: int = 2048, timeout: float = 600) -> str:
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,  # deterministic output, so results can be cached and tested
        "max_tokens": max_tokens,
    }
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    req = urllib.request.Request(f"{BASE_URL}/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"]


def extract_sql(text: str) -> str:
    """Return the body of the first ```sql block (or the whole text if there is none)."""
    if "```" not in text:
        return text.strip()
    block = text.split("```", 2)[1]
    return block.removeprefix("sql").strip()


if __name__ == "__main__":
    mysql = """
CREATE PROCEDURE add_points(IN p_user INT, IN p_pts INT)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  INSERT INTO points(user_id, total) VALUES (p_user, p_pts)
    ON DUPLICATE KEY UPDATE total = total + VALUES(total);
  COMMIT;
END
"""
    answer = chat(f"Convert this procedure. Table points(user_id INT PRIMARY KEY, total INT).\n{mysql}")
    print(extract_sql(answer))
