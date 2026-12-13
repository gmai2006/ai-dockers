# communication_dockers

Shared local sinks for e-mail (Mailpit) and SMS (Buggregator). One copy serves every app on this machine.

```bash
./start_dockers.sh   # starts both and waits for their health checks
./stop_dockers.sh    # stops and removes both (messages are lost)
```

| What | From the host | From a container on `loveland-shared` |
|---|---|---|
| Mailpit SMTP | `localhost:1026` | `mailpit:1025` |
| Mailpit inbox | http://localhost:8026 | |
| Buggregator (SMS inbox, fake Twilio `POST /sms/twilio`, JSON `GET /api/events`) | http://localhost:8027 | `http://buggregator:8000` |

Change a host port with `MAILPIT_SMTP_PORT`, `MAILPIT_UI_PORT` or `BUGGREGATOR_PORT` in a `.env` here. Apps check that these are running before their tests (the loveland_cms dev script stops with a warning if not). All apps see all messages: tell them apart by sender or recipient address.
