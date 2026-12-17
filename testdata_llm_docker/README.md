# Test-data generator (local LLM in Docker)

Reads a PostgreSQL schema and writes `test_data.sql`: INSERT statements with realistic values that load into the schema as it
is. The model runs on this machine (NVIDIA GPU, Ollama); nothing is sent to an outside service.

## What is in the zip

| File | What it is |
|---|---|
| `start_docker.sh` | builds and starts both containers, pulls the model the first time, waits until `/health` says ready |
| `stop_docker.sh` | stops and removes the containers; the model stays in `/srv/models/ollama` (the shared model folder) |
| `Dockerfile` | the API image (Python 3.12, FastAPI, uvicorn, httpx) |
| `docker-compose.yml` | the two containers, the ports, the GPU, the model folder |
| `api.py` | the FastAPI service in front of the model (Ollama has an API of its own, but not one that knows about schemas) |
| `README.md` | this file |

## The model

Default: **`qwen3:30b-a3b-instruct-2507-q4_K_M`** (Qwen3-30B-A3B Instruct 2507, Apache 2.0, 18.6 GB download).
A mixture-of-experts model with 3B active parameters, so it is fast. It follows a JSON schema well, has good multilingual
text (Greek included), and is an instruct model rather than a thinking or coding one: no hidden reasoning tokens to wait for.
Any other Ollama tag works: `TESTDATA_MODEL=gpt-oss:120b ./start_docker.sh` (65 GB, best reasoning, slower, English-centric),
`TESTDATA_MODEL=gemma3:27b` (17 GB, good Greek).

## Requirements

- Docker with Compose V2, and an NVIDIA GPU that Docker can see (`docker run --rm --gpus all ollama/ollama nvidia-smi -L`
  must list it). Without a GPU, remove the `deploy:` block of `docker-compose.yml`: it runs on the CPU, much slower.
- Memory for the model: about 20 GB for the default one (the 120 GB machine this was made on has plenty).
- Disk: 18.6 GB in `/srv/models/ollama` for the default model, the first time.
- Free ports 8195 and 11437 on 127.0.0.1.

## Set up and run

```bash
unzip testdata_llm_docker.zip        # makes the folder testdata_llm_docker/
cd testdata_llm_docker
./start_docker.sh          # first time: builds the image and downloads the model (about 18.6 GB), then waits for ready
```

| Port (only on 127.0.0.1) | What |
|---|---|
| **8195** | the API (`http://127.0.0.1:8195`, interactive docs at `/docs`) |
| 11437 | Ollama itself, for debugging (`curl 127.0.0.1:11437/api/tags`) |

Stop with `./stop_docker.sh`. Options of `start_docker.sh`: `--no-pull`, `--no-wait`, and `TESTDATA_MODEL=<ollama tag>`.
Settings (environment variables of `docker-compose.yml`): `TESTDATA_TIMEOUT` (900 s per model call), `TESTDATA_RETRIES` (3 extra
asks for rows that failed), `TESTDATA_BATCH` (20 rows per call), `TESTDATA_NUM_CTX` (8192), `TESTDATA_TEMPERATURE` (0.8).

## How it makes the data

1. `api.py` parses the `CREATE TABLE` statements: columns, types, lengths, NOT NULL, defaults, identity, primary keys, unique
   constraints and foreign keys.
2. Tables are generated parents first (foreign-key order).
3. For each table the model gets only that table's definition, the domain, and the real key values of the parent rows already
   made, and answers with JSON rows (Ollama structured output).
4. The service checks every row itself and keeps only the good ones: NOT NULL, type, length, primary key, unique and foreign
   keys. Rows that fail are dropped and the model is asked again, with the problems named, up to `TESTDATA_RETRIES` times.
5. Identity columns are numbered by the service (`OVERRIDING SYSTEM VALUE` and a `setval` are written for them).
6. The result is one transaction: `BEGIN; ... INSERT ... ON CONFLICT DO NOTHING; COMMIT;` (see `transaction` and `idempotent` below).

The checks prove types, keys and lengths. They cannot prove that a business rule holds (a total that matches its parts, a date
range that makes sense). Read the output before you rely on it; the report says which tables needed retries.

## Use it

Health, and what the model is:

```bash
curl -s http://127.0.0.1:8195/health
```

Generate for a whole schema (a job; this can take minutes to hours for many tables):

```bash
python3 - <<'PY' > request.json
import json
print(json.dumps({
  "schema_sql": open("schema.sql").read(),
  "rows": 20,                                   # for every table, or {"table_name": n, ...}
  "skip": ["afxinfo", "afxoperators"],          # tables a seed script already fills
  "domain": "payroll and human resources of a public organisation",
  "locale": "el-GR (Greek script)",             # language and style of the text values
  "hints": {"misth_final": "one payroll run per period"},
}))
PY
curl -s -X POST http://127.0.0.1:8195/generate -H 'content-type: application/json' -d @request.json
#  -> {"job_id": "068d73be518b", "status": "queued", "poll": "/jobs/068d73be518b"}
curl -s http://127.0.0.1:8195/jobs/068d73be518b            # status, progress (table x of y), the report when done
curl -s http://127.0.0.1:8195/jobs/068d73be518b/sql > test_data.sql
```

`"wait": true` in the request holds the connection and returns the finished job.

- `known_rows`: `{"table": [{"column": value}, ...]}`, rows that are **already in the database** (for example the rows of a seed script) for tables you put in `skip`. The model is only allowed to point foreign keys at those values, so the generated rows load without a foreign-key error.
- `idempotent` (default `true`): `INSERT ... ON CONFLICT DO NOTHING`, so the file can be loaded twice.
- `transaction` (default `true`): wraps the file in `BEGIN; ... COMMIT;`. Use `false` when the loader does it (`psql --single-transaction`).

The PowerBuilder migration calls this service from its `testdata` step (`python -m src.pb.testdata`), which sends the seed rows as `known_rows` and installs the result in the baseline's `seed/` folder and docker test stack.

| Endpoint | What |
|---|---|
| `GET /live` | the process is up |
| `GET /health` | `{"ready": true}` when Ollama answers and the model is downloaded |
| `POST /schema/parse` | `{"schema_sql"}` -> the tables, keys and the order the data is made in (check this first) |
| `POST /generate` | `schema_sql`, `rows`, `tables` (only these, plus the parents they need), `skip`, `domain`, `locale`, `hints`, `known_rows`, `idempotent`, `transaction`, `wait` |
| `GET /jobs/{id}` | `status` (queued, running, done, failed), `progress`, `report` per table (rows, attempts, problems), `sql` |
| `GET /jobs/{id}/sql` | the finished `test_data.sql` as plain text |
| `POST /chat` | `{"prompt", "system", "json_mode"}` a plain call to the model, for any other use |

Load the result: `psql -d <database> -f test_data.sql` (the schema must exist; the file sets `search_path` to the schema names
it found).

Jobs are kept in memory: restarting `testdata-api` forgets them, so download `test_data.sql` when the job is done.

## Notes

- One model call at a time, so a big schema takes a long while: time per batch depends on the model and the table width (the first run on your machine will tell). With the 80B coder model, 13 rows over 3 tables took 138 seconds including loading it.
- A table whose parent has no rows (or whose parent is in `skip`) gets no foreign-key check against it: keep the parents in
  the run, or the child rows may point at keys that do not exist in the database.
- A column the model keeps getting wrong is reported in `report.<table>.problems`; add a `hints` entry for that table.
- Ports are bound to 127.0.0.1 only. The API has no login: do not publish it on a network.
