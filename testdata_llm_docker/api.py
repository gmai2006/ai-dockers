"""Test-data generator: reads a PostgreSQL schema and writes INSERT statements (test_data.sql) with a local LLM (Ollama).

  GET  /live              the process is up (container health check)
  GET  /health            is Ollama reachable and is the model there?  {"ready": true, ...}
  POST /chat              {"prompt": "...", "system": "...", "json": false}  a plain call to the model (any use)
  POST /schema/parse      {"schema_sql": "..."}  the tables, columns, keys and the order the data is generated in
  POST /generate          {"schema_sql": "...", "rows": 10 | {"table": n}, "tables": [...], "skip": [...], "domain": "...",
                           "locale": "el-GR", "hints": {"table": "what it holds"}, "known_rows": {"table": [{col: value}]},
                           "idempotent": true, "transaction": true, "wait": false}
                          -> {"job_id"}; with "wait": true the answer is the finished job
  GET  /jobs/{id}         {"status": queued|running|done|failed, "progress": ..., "report": ..., "sql": ...}
  GET  /jobs/{id}/sql     the finished test_data.sql as text/plain

How the data is made: the model never sees the whole database. For each table, in foreign-key order, it gets that table's
DDL, the domain, and real key values of the parent rows already generated, and answers with JSON rows (Ollama structured
output). This service then checks every row itself - NOT NULL, type, length, primary key and unique constraints, foreign
keys - drops the rows that fail, and asks again (naming the problems) for the missing ones. Identity columns are numbered
here. The result is plain INSERTs in dependency order, so it loads into the schema as it is.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

OLLAMA = os.environ.get("OLLAMA_URL", "http://testdata-ollama:11434").rstrip("/")
MODEL = os.environ.get("TESTDATA_MODEL", "qwen3:30b-a3b-instruct-2507-q4_K_M")
TIMEOUT = float(os.environ.get("TESTDATA_TIMEOUT", "900"))
RETRIES = int(os.environ.get("TESTDATA_RETRIES", "3"))        # extra asks for the rows that were missing or wrong
BATCH = int(os.environ.get("TESTDATA_BATCH", "20"))           # rows per model call
NUM_CTX = int(os.environ.get("TESTDATA_NUM_CTX", "8192"))
TEMPERATURE = float(os.environ.get("TESTDATA_TEMPERATURE", "0.8"))
TEXT_LIMIT = int(os.environ.get("TESTDATA_TEXT_LIMIT", "200"))   # characters of a text column that has no length
TOKENS_PER_CELL = int(os.environ.get("TESTDATA_TOKENS_PER_CELL", "60"))   # room per value; bounds a call that runs away

app = FastAPI(title="Test data generator", version="1.0")
lock = asyncio.Lock()                    # one model call at a time: the model is the bottleneck
jobs: dict[str, dict] = {}


# ---------------------------------------------------------------- the schema

@dataclass
class Column:
    name: str
    sql_type: str
    kind: str                            # int | float | text | date | timestamp | bool | uuid | json
    nullable: bool = True
    default: str | None = None
    identity: bool = False
    length: int | None = None            # char(n), varchar(n)
    precision: int | None = None
    scale: int | None = None


@dataclass
class Table:
    schema: str
    name: str
    columns: list[Column] = field(default_factory=list)
    pk: list[str] = field(default_factory=list)
    unique: list[list[str]] = field(default_factory=list)
    fks: list[tuple[list[str], str, list[str]]] = field(default_factory=list)    # (columns, parent table, parent columns)

    def col(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name == name), None)

    @property
    def qname(self) -> str:
        return f"{self.schema}.{self.name}" if self.schema else self.name


def strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def split_top(text: str) -> list[str]:
    """Split on the commas that are not inside parentheses or quotes."""
    parts, depth, cur, quote = [], 0, [], None
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur).strip())
    return parts


def ident(s: str) -> str:
    return s.strip().strip('"').lower()


def cols_of(text: str) -> list[str]:
    return [ident(c) for c in text.split(",") if c.strip()]


def kind_of(sql_type: str) -> str:
    t = sql_type.lower()
    if t.startswith(("timestamp", "datetime")):
        return "timestamp"
    if t.startswith("date"):
        return "date"
    if t.startswith("bool"):
        return "bool"
    if t.startswith(("smallint", "int", "bigint", "serial", "bigserial", "smallserial")):
        return "int"
    if t.startswith(("numeric", "decimal", "real", "double", "float", "money")):
        return "float"
    if t.startswith("uuid"):
        return "uuid"
    if t.startswith(("json",)):
        return "json"
    return "text"


def parse_schema(sql: str) -> dict[str, Table]:
    """CREATE TABLE statements (columns, PRIMARY KEY, UNIQUE, FOREIGN KEY ... REFERENCES) of a PostgreSQL script."""
    sql = strip_comments(sql)
    tables: dict[str, Table] = {}
    for m in re.finditer(r"CREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\".]+)\s*\(", sql, re.I):
        start, depth, i = m.end(), 1, m.end()
        while i < len(sql) and depth:
            depth += {"(": 1, ")": -1}.get(sql[i], 0)
            i += 1
        full = [ident(p) for p in m.group(1).split(".")]
        t = Table(schema=full[-2] if len(full) > 1 else "", name=full[-1])
        for item in split_top(sql[start:i - 1]):
            parse_item(t, item)
        tables[t.qname] = t
    for m in re.finditer(r"ALTER\s+TABLE\s+(?:ONLY\s+)?([\w\".]+)\s+ADD\s+(?:CONSTRAINT\s+\S+\s+)?(PRIMARY\s+KEY|UNIQUE|FOREIGN\s+KEY)([^;]*);", sql, re.I):
        key = ".".join(ident(p) for p in m.group(1).split("."))
        if key in tables:
            parse_item(tables[key], f"{m.group(2)} {m.group(3)}")
    for t in tables.values():           # PRIMARY KEY columns are NOT NULL; resolve parent names without a schema
        for c in t.columns:
            if c.name in t.pk:
                c.nullable = False
        t.fks = [(cs, resolve(tables, p, t.schema), pcs) for cs, p, pcs in t.fks]
    for t in tables.values():           # REFERENCES parent without columns: the parent's primary key
        t.fks = [(cs, p, pcs or (tables[p].pk if p in tables else [])) for cs, p, pcs in t.fks]
    return tables


def resolve(tables: dict[str, Table], name: str, schema: str) -> str:
    if name in tables:
        return name
    return f"{schema}.{name}" if f"{schema}.{name}" in tables else name


def parse_item(t: Table, item: str) -> None:
    body = re.sub(r"^\s*CONSTRAINT\s+\S+\s+", "", item, flags=re.I)
    m = re.match(r"PRIMARY\s+KEY\s*\(([^)]*)\)", body, re.I)
    if m:
        t.pk = cols_of(m.group(1))
        return
    m = re.match(r"UNIQUE\s*\(([^)]*)\)", body, re.I)
    if m:
        t.unique.append(cols_of(m.group(1)))
        return
    m = re.match(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([\w\".]+)\s*(?:\(([^)]*)\))?", body, re.I)
    if m:
        parent = ".".join(ident(p) for p in m.group(2).split("."))
        t.fks.append((cols_of(m.group(1)), parent, cols_of(m.group(3) or "")))
        return
    if re.match(r"(CHECK|EXCLUDE|LIKE)\b", body, re.I):
        return
    m = re.match(r'("?[\w]+"?)\s+([A-Za-z_][\w ]*?(?:\s*\([^)]*\))?(?:\s+with(?:out)?\s+time\s+zone)?)(\s+.*)?$', body, re.I | re.S)
    if not m:
        return
    name, sql_type, rest = ident(m.group(1)), re.sub(r"\s+", " ", m.group(2).strip()), m.group(3) or ""
    # the type ends where a keyword of the column definition begins
    kw = re.search(r"\b(NOT|NULL|DEFAULT|GENERATED|PRIMARY|UNIQUE|REFERENCES|CHECK|COLLATE)\b", sql_type, re.I)
    if kw:
        rest, sql_type = sql_type[kw.start():] + " " + rest, sql_type[:kw.start()].strip()
    c = Column(name=name, sql_type=sql_type.lower(), kind=kind_of(sql_type))
    sz = re.search(r"\((\d+)(?:\s*,\s*(\d+))?\)", sql_type)
    if sz:
        if c.kind == "text":
            c.length = int(sz.group(1))
        else:
            c.precision, c.scale = int(sz.group(1)), int(sz.group(2) or 0)
    c.nullable = not re.search(r"\bNOT\s+NULL\b", rest, re.I)
    d = re.search(r"\bDEFAULT\s+(.+?)(?=\s+(?:NOT|NULL|PRIMARY|UNIQUE|REFERENCES|CHECK|GENERATED|COLLATE)\b|$)", rest, re.I | re.S)
    c.default = d.group(1).strip() if d else None
    c.identity = bool(re.search(r"\bGENERATED\b.*\bIDENTITY\b", rest, re.I)) or sql_type.lower().endswith("serial")
    if re.search(r"\bPRIMARY\s+KEY\b", rest, re.I):
        t.pk = [name]
    if re.search(r"\bUNIQUE\b", rest, re.I):
        t.unique.append([name])
    r = re.search(r"\bREFERENCES\s+([\w\".]+)\s*(?:\(([^)]*)\))?", rest, re.I)
    if r:
        t.fks.append(([name], ".".join(ident(p) for p in r.group(1).split(".")), cols_of(r.group(2) or "")))
    t.columns.append(c)


def order_tables(tables: dict[str, Table]) -> list[str]:
    """Parents before children; a cycle (or a self reference) is broken where it is found."""
    done: list[str] = []
    state: dict[str, int] = {}

    def visit(n: str) -> None:
        if state.get(n):
            return
        state[n] = 1
        for _, parent, _ in tables[n].fks:
            if parent in tables and parent != n:
                visit(parent)
        state[n] = 2
        done.append(n)
    for n in sorted(tables):
        visit(n)
    return done


# ---------------------------------------------------------------- the values

def literal_default(text: str | None) -> bool:
    """A column that has a default can be left out of a row."""
    return text is not None and text.strip() != ""


def coerce(c: Column, v):
    """The value as Python (str, int, Decimal, date, bool...) or raise ValueError with the reason."""
    if v is None or (isinstance(v, str) and v == "" and c.kind != "text"):
        return None
    if c.kind == "int":
        if isinstance(v, bool):
            raise ValueError("not a whole number")
        if isinstance(v, float) and not v.is_integer():
            raise ValueError("not a whole number")
        try:
            return int(str(v).strip()) if not isinstance(v, (int, float)) else int(v)
        except ValueError:
            raise ValueError("not a whole number") from None
    if c.kind == "float":
        try:
            d = Decimal(str(v).strip().replace(",", "."))
        except InvalidOperation:
            raise ValueError("not a number") from None
        if c.scale is not None:
            d = d.quantize(Decimal(1).scaleb(-c.scale))
            if c.precision and len(d.as_tuple().digits) > c.precision:
                raise ValueError(f"too many digits for {c.sql_type}")
        return d
    if c.kind == "bool":
        if isinstance(v, bool):
            return v
        s = str(v).strip().lower()
        if s in ("true", "t", "yes", "y", "1"):
            return True
        if s in ("false", "f", "no", "n", "0"):
            return False
        raise ValueError("not true/false")
    if c.kind == "date":
        try:
            return dt.date.fromisoformat(str(v).strip()[:10])
        except ValueError:
            raise ValueError("not a date (YYYY-MM-DD)") from None
    if c.kind == "timestamp":
        try:
            return dt.datetime.fromisoformat(str(v).strip().replace("T", " ").replace("Z", ""))
        except ValueError:
            raise ValueError("not a timestamp (YYYY-MM-DD HH:MM:SS)") from None
    if c.kind == "uuid":
        try:
            return str(uuid.UUID(str(v)))
        except ValueError:
            raise ValueError("not a UUID") from None
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
    if c.length and len(s) > c.length:
        raise ValueError(f"longer than {c.length} characters")
    return s


def sql_value(c: Column, v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, dt.datetime):
        return f"'{v.isoformat(sep=' ')}'"
    if isinstance(v, dt.date):
        return f"'{v.isoformat()}'"
    return "'" + str(v).replace("'", "''") + "'"


# ---------------------------------------------------------------- the model

def json_schema(t: Table, columns: list[Column]) -> dict:
    kinds = {"int": {"type": ["integer", "null"]}, "float": {"type": ["number", "null"]}, "bool": {"type": ["boolean", "null"]}}
    props = {}
    for c in columns:
        s = dict(kinds.get(c.kind, {"type": ["string", "null"]}))
        # no maxLength for char(n)/varchar(n): the model would be cut off in the middle of a word. The length is
        # checked afterwards, a row that is too long is dropped and the model is told which column to shorten.
        # An unbounded text column does get a limit: without one the model can repeat a phrase until the context is full.
        if c.kind == "text" and not c.length:
            s["maxLength"] = TEXT_LIMIT
        props[c.name] = s
    return {"type": "object", "properties": {"rows": {"type": "array", "items": {
        "type": "object", "properties": props, "required": [c.name for c in columns]}}},
        "required": ["rows"]}


def salvage_rows(text: str) -> list[dict]:
    """The complete row objects of an answer that was cut off (token limit) or is not valid JSON as a whole."""
    i = text.find("[", text.find('"rows"') if '"rows"' in text else 0)
    rows, dec = [], json.JSONDecoder()
    while i != -1 and i < len(text):
        j = text.find("{", i + 1)
        if j == -1:
            break
        try:
            obj, end = dec.raw_decode(text, j)
        except ValueError:
            break                                   # the last row is incomplete: drop it
        if isinstance(obj, dict):
            rows.append(obj)
        i = end
    return rows


def extract_json(text: str):
    text = text.strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    m = re.search(r"\{.*\}|\[.*\]", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except ValueError:
            pass
    rows = salvage_rows(text)
    if rows:
        return {"rows": rows}
    raise ValueError("the answer is not JSON")


async def ask(messages: list[dict], schema: dict | None = None, temperature: float = TEMPERATURE,
              max_tokens: int | None = None) -> str:
    options = {"temperature": temperature, "num_ctx": NUM_CTX}
    if max_tokens:
        options["num_predict"] = max_tokens        # a call that loops stops here; the complete rows it wrote are kept
    body = {"model": MODEL, "messages": messages, "stream": False, "keep_alive": -1, "options": options}
    if schema:
        body["format"] = schema
    async with lock, httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.post(f"{OLLAMA}/api/chat", json=body)
        if r.status_code == 400 and schema:             # a model that does not take a schema: ask for plain JSON
            body.pop("format")
            body["messages"] = messages + [{"role": "user", "content": "Answer with the JSON object only."}]
            r = await client.post(f"{OLLAMA}/api/chat", json=body)
        r.raise_for_status()
        return r.json()["message"]["content"]


SYSTEM = """You create realistic test data for a database. You are given one table. Answer with JSON: {"rows": [...]}, each row an object with exactly the columns asked for.
Rules:
- Values must look real for the domain and the locale: real-looking names, places, descriptions, codes, amounts, dates. No "test", "foo", "lorem ipsum", "string" or placeholder values.
- Respect the column types and lengths: write a text that fits (shorter, not cut off), never one that is longer than the column. Dates are YYYY-MM-DD, timestamps YYYY-MM-DD HH:MM:SS, booleans true/false, numbers are JSON numbers.
- Primary key and unique values must differ from every row already listed and from each other.
- A foreign key column must use one of the allowed values given for it, never a new one. Spread the rows over the allowed values.
- Vary the rows: different sizes, dates, amounts and wording; include a few NULLs in nullable columns where that is natural.
- Keep every text short: a name or title is a few words, a description one sentence. Never repeat a phrase.
- Keep related columns consistent (a start date before its end date, a total equal to its parts, a code that matches its description)."""


def table_prompt(t: Table, cols: list[Column], n: int, domain: str, locale: str, hint: str, allowed: dict, have: list[dict],
                 problems: list[str]) -> str:
    ddl = ", ".join(f"{c.name} {c.sql_type}{'' if c.nullable else ' NOT NULL'}" for c in t.columns)
    lines = [f"Domain: {domain or 'a business application'}. Locale of the text: {locale}.",
             f"Table {t.name}: {ddl}." + (f" Primary key: {', '.join(t.pk)}." if t.pk else "")]
    if t.unique:
        lines.append("Unique: " + "; ".join(", ".join(u) for u in t.unique) + ".")
    if hint:
        lines.append(f"What it holds: {hint}")
    for cols_, vals in allowed.items():
        shown = vals[:40]
        lines.append(f"Allowed values for {cols_} ({len(vals)} in all): " + json.dumps(shown, ensure_ascii=False))
    if have:
        keys = t.pk or [c.name for c in cols[:2]]
        lines.append(f"Rows already made ({len(have)}), do not repeat their {', '.join(keys)}: "
                     + json.dumps([[r.get(k) for k in keys] for r in have[-60:]], ensure_ascii=False))
    lines.append(f"Columns to fill: {', '.join(c.name for c in cols)}.")
    if problems:
        lines.append("The previous answer had these problems, avoid them: " + "; ".join(problems[:8]))
    lines.append(f"Give {n} new rows.")
    return "\n".join(lines)


# ---------------------------------------------------------------- one table

def check_row(t: Table, cols: list[Column], raw: dict, pk_seen: set, uq_seen: list[set], parents: dict) -> tuple[dict | None, str | None]:
    row = {}
    for c in cols:
        v = raw.get(c.name)
        try:
            v = coerce(c, v)
        except ValueError as e:
            return None, f"{c.name}: {e}"
        if v is None and not c.nullable:
            if literal_default(c.default) and c.name not in t.pk:
                continue                                  # the database fills it in
            return None, f"{c.name} is required"
        row[c.name] = v
    for cs, parent, pcs in t.fks:
        if tuple(pcs) not in parents.get(parent, {}) or not all(c in row for c in cs):
            continue
        vals = tuple(row[c] for c in cs)
        if any(v is None for v in vals):
            continue
        if vals not in parents[parent][tuple(pcs)]:
            return None, f"{', '.join(cs)}={list(vals)} is not a value of {parent}"
    if t.pk:
        k = tuple(row.get(c) for c in t.pk)
        if k in pk_seen:
            return None, f"duplicate primary key {list(k)}"
    for i, u in enumerate(t.unique):
        k = tuple(row.get(c) for c in u)
        if None not in k and k in uq_seen[i]:
            return None, f"duplicate unique value {list(k)}"
    return row, None


async def make_table(t: Table, n: int, ctx: dict) -> dict:
    """Rows of one table: asks the model in batches and keeps the rows that pass the checks."""
    parents, generated = ctx["parents"], ctx["rows"]
    identity = [c for c in t.columns if c.identity]
    asked = [c for c in t.columns if not c.identity]
    allowed: dict[str, list] = {}
    for cs, parent, pcs in t.fks:
        if parent in parents:
            pcs = tuple(pcs)
            vals = sorted({tuple(r[p] for p in pcs) for r in generated.get(parent, []) if all(r.get(p) is not None for p in pcs)}, key=str)
            allowed[", ".join(cs)] = [list(v) if len(v) > 1 else v[0] for v in vals]
            parents[parent].setdefault(tuple(pcs), set(vals))
    rows: list[dict] = []
    pk_seen: set = set()
    uq_seen: list[set] = [set() for _ in t.unique]
    problems: list[str] = []
    all_problems: list[str] = []
    attempts = 0
    # a child with no parent rows cannot be filled
    if any(allowed.get(", ".join(cs)) == [] for cs, parent, _ in t.fks if parent in parents) :
        return {"rows": [], "attempts": 0, "problems": ["no parent rows to point to"]}
    while len(rows) < n and attempts < RETRIES + (n // BATCH) + 1:
        attempts += 1
        want = min(BATCH, n - len(rows))
        prompt = table_prompt(t, asked, want, ctx["domain"], ctx["locale"], ctx["hints"].get(t.name, ""), allowed, rows, problems)
        try:
            budget = max(800, min(6000, want * len(asked) * TOKENS_PER_CELL + 200))
            text = await ask([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], json_schema(t, asked),
                             max_tokens=budget)
            data = extract_json(text)
            items = data.get("rows", []) if isinstance(data, dict) else data
        except (ValueError, httpx.HTTPError, KeyError) as e:
            problems = [f"the answer could not be read ({type(e).__name__})"]
            all_problems += problems
            continue
        problems = []
        for raw in items:
            if len(rows) >= n or not isinstance(raw, dict):
                continue
            row, why = check_row(t, asked, raw, pk_seen, uq_seen, parents)
            if why:
                problems.append(why)
                continue
            rows.append(row)
            if t.pk:
                pk_seen.add(tuple(row.get(c) for c in t.pk))
            for i, u in enumerate(t.unique):
                uq_seen[i].add(tuple(row.get(c) for c in u))
        all_problems += problems
    for i, r in enumerate(rows, 1):                       # identity columns are numbered here
        for c in identity:
            r[c.name] = i
    return {"rows": rows, "attempts": attempts, "problems": sorted(set(all_problems))[:10]}


def parent_pk(tables: dict[str, Table], name: str) -> list[str]:
    return tables[name].pk if name in tables else []


def table_sql(t: Table, rows: list[dict], idempotent: bool = True) -> str:
    if not rows:
        return f"-- {t.qname}: no rows\n"
    cols = [c for c in t.columns if any(c.name in r for r in rows)]
    over = " OVERRIDING SYSTEM VALUE" if any(c.identity for c in cols) else ""
    out = [f"-- {t.qname}: {len(rows)} rows"]
    for i in range(0, len(rows), 50):
        values = ",\n  ".join("(" + ", ".join(sql_value(c, r.get(c.name)) if c.name in r else "DEFAULT" for c in cols) + ")"
                              for r in rows[i:i + 50])
        # ON CONFLICT DO NOTHING: loading the file again (a second seed run) leaves the rows that are there
        out.append(f"INSERT INTO {t.qname} ({', '.join(c.name for c in cols)}){over} VALUES\n  {values}"
                   + ("\nON CONFLICT DO NOTHING;" if idempotent else ";"))
    for c in cols:
        if c.identity:
            out.append(f"SELECT setval(pg_get_serial_sequence('{t.qname}', '{c.name}'), (SELECT max({c.name}) FROM {t.qname}));")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- the API

class GenerateRequest(BaseModel):
    schema_sql: str
    rows: int | dict[str, int] = 10
    tables: list[str] | None = None            # only these tables (their parents are still needed for the keys)
    skip: list[str] = []                       # tables that are not generated (for example the ones the seed already fills)
    domain: str = ""
    locale: str = "en-US"
    hints: dict[str, str] = {}
    known_rows: dict[str, list[dict]] = {}     # rows that are already in the database (a seed): foreign keys may point at them
    idempotent: bool = True                    # INSERT ... ON CONFLICT DO NOTHING: the file can be loaded twice
    transaction: bool = True                   # BEGIN / COMMIT around the file (false: the loader, psql --single-transaction, does it)
    wait: bool = False


class ChatRequest(BaseModel):
    prompt: str
    system: str | None = None
    json_mode: bool = False


class ParseRequest(BaseModel):
    schema_sql: str


def short(name: str) -> str:
    return name.split(".")[-1]


@app.get("/live")
async def live():
    return {"live": True}


@app.get("/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            tags = (await client.get(f"{OLLAMA}/api/tags")).json()
        names = [m["name"] for m in tags.get("models", [])]
        return {"ready": MODEL in names or f"{MODEL}:latest" in names, "model": MODEL, "models": names, "ollama": OLLAMA}
    except (httpx.HTTPError, ValueError) as e:
        return {"ready": False, "model": MODEL, "ollama": OLLAMA, "error": str(e)}


@app.post("/chat")
async def chat(req: ChatRequest):
    messages = ([{"role": "system", "content": req.system}] if req.system else []) + [{"role": "user", "content": req.prompt}]
    started = time.time()
    try:
        text = await ask(messages, {"type": "object"} if req.json_mode else None, temperature=0.3)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"the model did not answer: {e}") from e
    return {"text": text, "model": MODEL, "seconds": round(time.time() - started, 1)}


@app.post("/schema/parse")
async def schema_parse(req: ParseRequest):
    tables = parse_schema(req.schema_sql)
    if not tables:
        raise HTTPException(400, "no CREATE TABLE found in schema_sql")
    return {"order": order_tables(tables), "tables": {n: {
        "columns": [{"name": c.name, "type": c.sql_type, "nullable": c.nullable, "default": c.default, "identity": c.identity} for c in t.columns],
        "primary_key": t.pk, "unique": t.unique, "foreign_keys": [{"columns": cs, "references": p, "parent_columns": pcs} for cs, p, pcs in t.fks]}
        for n, t in tables.items()}}


async def run_job(job_id: str, req: GenerateRequest) -> None:
    job = jobs[job_id]
    try:
        tables = parse_schema(req.schema_sql)
        if not tables:
            raise ValueError("no CREATE TABLE found in schema_sql")
        order = order_tables(tables)
        skip = {s.lower() for s in req.skip}
        wanted = {w.lower() for w in req.tables} if req.tables else None
        todo = [n for n in order if short(n) not in skip and n not in skip and (wanted is None or short(n) in wanted or n in wanted)]
        if wanted:                                    # the parents of a wanted table are generated too (their keys are needed)
            need = set(todo)
            for n in reversed(order):
                if n in need:
                    need |= {p for _, p, _ in tables[n].fks if p in tables and short(p) not in skip}
            todo = [n for n in order if n in need]
        ctx = {"tables": tables, "rows": {}, "parents": {}, "domain": req.domain, "locale": req.locale, "hints": req.hints}
        ctx["parents"] = {n: {} for n in tables}
        known = {k.lower(): v for k, v in req.known_rows.items()}
        for n, t in tables.items():            # rows that are already there are parents like the generated ones
            rows_in = known.get(t.name) or known.get(n)
            if not rows_in:
                continue
            made = []
            for raw in rows_in:
                row = {}
                for c in t.columns:
                    try:
                        row[c.name] = coerce(c, raw.get(c.name)) if c.name in raw else None
                    except ValueError:
                        row[c.name] = None
                made.append(row)
            ctx["rows"][n] = made
        job.update(status="running", progress={"done": 0, "total": len(todo), "table": None})
        report, parts = {}, []
        started = time.time()
        for i, n in enumerate(todo):
            t = tables[n]
            count = req.rows.get(t.name, req.rows.get(n, 10)) if isinstance(req.rows, dict) else req.rows
            job["progress"] = {"done": i, "total": len(todo), "table": n}
            result = await make_table(t, count, ctx)
            ctx["rows"][n] = result["rows"]
            report[n] = {"requested": count, "rows": len(result["rows"]), "attempts": result["attempts"], "problems": result["problems"]}
            parts.append(table_sql(t, result["rows"], req.idempotent))
        schemas = sorted({tables[n].schema for n in todo if tables[n].schema})
        head = [f"-- Test data generated by {MODEL} from the schema ({len(todo)} tables, {sum(v['rows'] for v in report.values())} rows).",
                "-- Review it before use: the model writes the values, the checks only prove types, keys and lengths.",
                ] + (["BEGIN;"] if req.transaction else []) + ([f"SET {'LOCAL ' if req.transaction else ''}search_path TO {', '.join(schemas)};"] if schemas else [])
        job.update(status="done", sql="\n".join(head) + "\n\n" + "\n".join(parts) + ("\nCOMMIT;\n" if req.transaction else ""), report=report,
                   seconds=round(time.time() - started, 1), model=MODEL)
    except Exception as e:  # noqa: BLE001 - the job reports it
        job.update(status="failed", error=f"{type(e).__name__}: {e}")


@app.post("/generate")
async def generate(req: GenerateRequest):
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"job_id": job_id, "status": "queued", "model": MODEL}
    task = asyncio.create_task(run_job(job_id, req))
    jobs[job_id]["_task"] = task
    if req.wait:
        await task
        return public(jobs[job_id])
    return {"job_id": job_id, "status": "queued", "poll": f"/jobs/{job_id}"}


def public(job: dict) -> dict:
    return {k: v for k, v in job.items() if not k.startswith("_")}


@app.get("/jobs/{job_id}")
async def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "unknown job")
    return public(jobs[job_id])


@app.get("/jobs/{job_id}/sql", response_class=PlainTextResponse)
async def get_sql(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "unknown job")
    if job["status"] != "done":
        raise HTTPException(409, f"the job is {job['status']}")
    return job["sql"]
