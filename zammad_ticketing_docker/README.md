# Local Zammad help desk (construction management app)

A local Zammad 7.3.1 for developing and testing the app's help-desk integration (todo A3.4:
`ZammadClient`, `ZammadBridge`, `ZammadWebhookResource`). Based on the official
zammad-docker-compose. Local development only: ports are bound to 127.0.0.1, and the passwords
and tokens are in `secrets.env`.

| File | What it does |
|---|---|
| `start_docker.sh` | builds the image, starts the stack, waits for it, seeds and configures it (idempotent) |
| `stop_docker.sh` | stops the stack; `--purge` also deletes the data volumes and `secrets.env` |
| `Dockerfile` | the pinned official image plus `seed/cmp_seed.rb` |
| `docker-compose.yml` | Zammad (init, railsserver, websocket, scheduler, nginx), PostgreSQL 17, Redis, Memcached, Elasticsearch; `webhook-receiver` (profile `test`) |
| `docker-compose.app-network.yml` | overlay: joins the app's Docker network (`CMP_JOIN_APP_NETWORK=true`) |
| `seed/seed.sh` | users and API tokens, then `infra/helpdesk/zammad_configure.py` from the project, then group access |
| `seed/cmp_seed.rb` | rails runner seed: system settings, `admin@cmp.local`, `agent@cmp.local`, tokens |
| `tests/run_tests.sh` | checks container health, then runs `tests/test_zammad.py` |
| `tests/test_zammad.py` | the configuration, the app's API calls, and the webhook (signature and payload) |
| `tests/webhook_receiver.py` | records Zammad's webhook calls for the tests |

## Use

```bash
./start_docker.sh          # first start ~2 min; http://localhost:8090
./tests/run_tests.sh       # PASS / WARN / FAIL per check; exit 1 on any FAIL
./stop_docker.sh           # keep the data;  ./stop_docker.sh --purge  to start over
```

Sign in to the web UI as `admin@cmp.local`, with the password `CMP_ADMIN_PASSWORD` from `secrets.env`.

## Connect the app

App run on the host (`./gradlew bootRun`):

```bash
set -a; . ~/apps/dockers/zammad_ticketing_docker/secrets.env; set +a
export ZAMMAD_URL=http://localhost:8090 ZAMMAD_GROUP="Tier 1"   # ZAMMAD_TOKEN, ZAMMAD_WEBHOOK_SECRET from secrets.env
```

Zammad calls the app's webhook at `CMP_WEBHOOK_URL`, which defaults to
`http://host.docker.internal:8080/api/v1/support/zammad/webhook`. The app must listen on all
interfaces for this to work, not only on 127.0.0.1.

App in its own compose stack: in `.env`, set `CMP_JOIN_APP_NETWORK=true` and
`CMP_WEBHOOK_URL=http://construction-api:8080/api/v1/support/zammad/webhook`. Give the app
`ZAMMAD_URL=http://zammad-nginx:8080`, then run `./start_docker.sh` again.

## Known results (2026-12-08, Zammad 7.3.1-0033)

`./tests/run_tests.sh` reports 28 PASS, 0 WARN, 0 FAIL. One check is skipped unless the app is
running: the app's webhook endpoint. Behaviour of Zammad that the app's code relies on:

- A ticket's organization is its customer's. `HttpZammadClient` therefore puts the customer in the
  agency's organization first: it creates the customer, sets their organization, or adds the
  agency as another one.
- A first article sent by an agent token counts as a first response unless it has
  `"sender": "Customer"`.
- Template times render as `2026-12-08 22:06:20 UTC`; `ZammadEvent` reads this format and ISO-8601.
- There is no `#{ticket.tags}` variable, so the agency in the webhook is the ticket's organization.
  If the organization is empty, the app falls back to the Zammad ticket id.
- A trigger's `ticket.action` condition takes one value, so there is one trigger per action.

The Java client can also be run against this Zammad:

```bash
set -a; . ~/apps/dockers/zammad_ticketing_docker/secrets.env; set +a
ZAMMAD_LIVE_URL=http://localhost:8090 ./gradlew test --tests '*HttpZammadClientLiveTest'
```

Zammad's outgoing email points to `host.example.com`, so the scheduler logs SMTP errors. They
are harmless here.
