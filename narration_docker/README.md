# Narration model container (mistral-small3.2:24b, CPU, docker)

A local language model and a small service in front of it, used by the applications to write the spoken walkthroughs of
their test cases. Nothing leaves this machine. How an application uses it is in that application's
`README_narration_generation.md` (construction_management, loveland_app/legislative_management, loveland_app/loveland_cms,
loveland_app/resident).

| | |
|---|---|
| `docker-compose-narration.yml` | two containers: `narration-ollama` (Ollama with the model) and `narration-api` (FastAPI, `127.0.0.1:8190`) |
| `start_docker.sh` / `stop_docker.sh` | start (and wait until ready) / stop |
| `/srv/models/ollama` | the model files (15 GB) in the shared host model folder (one Ollama store for every stack, see `../ai-cpu-stack/README.md`), a bind mount, kept when the containers are removed |
| `api/` | the service: `app.py` (endpoints), `rules.py` (the prompts and the rule checker), `Dockerfile` |
| `cases/` | empty; the folder mounted as the service's test cases unless `TEST_CASES=...` is set (see below) |

## Start

```bash
~/apps/dockers/narration_docker/start_docker.sh
```

It builds and starts both containers, pulls `mistral-small3.2:24b` into `/srv/models/ollama` the first time (15 GB, about 4 minutes at
75 MB/s), and waits until `GET http://127.0.0.1:8190/health` answers `{"ready": true, ...}` (the first load of the model takes about
3 minutes). Options: `--no-pull` (fail instead of downloading), `--no-wait` (return at once). Environment: `NARRATION_MODEL`
(another Ollama model), `WAIT_SECONDS` (default 600), `TEST_CASES=/path/to/app/test-cases` (only needed to call
`POST /narrate {"case_id": ...}` by hand; the applications send the whole case).

It needs about **16 GB of free memory** while it runs (the model stays loaded: `OLLAMA_KEEP_ALIVE=-1`).

Check by hand:

```bash
curl -s http://127.0.0.1:8190/health        # {"ready":true,"model":"mistral-small3.2:24b","model_present":true}
docker logs -f narration-api                # the service's log
```

## Stop

```bash
~/apps/dockers/narration_docker/stop_docker.sh
```

It removes both containers and frees the memory. The model stays in `/srv/models/ollama`, so the next start doesn't download it again.
Don't stop or rebuild the containers while an application is generating narration: the request in progress is lost.

## Rebuild after changing the service

After an edit to `api/rules.py` or `api/app.py`:

```bash
docker compose -f ~/apps/dockers/narration_docker/docker-compose-narration.yml up -d --build narration-api
```
