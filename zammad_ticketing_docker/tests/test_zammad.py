#!/usr/bin/env python3
"""Verifies the local Zammad the way the construction management app uses it.

Run by tests/run_tests.sh (which loads .env and secrets.env). Standard library only.

  1. Zammad answers; the admin and agent tokens work.
  2. zammad_configure.py's objects exist: calendars, groups, priorities S1-S4, the agency
     organizations, SLAs, the webhook to the app and its trigger.
  3. The app's calls (HttpZammadClient), with the agent token: put the customer in the agency's
     organization, create a ticket (group Tier 1, the agency's organization, priority S<n>, the
     customer's article with a screenshot), add the three tags, find it by tag (search), add a
     City reply.
  4. The webhook (ZammadWebhookResource / ZammadEvent): a test copy of the app's webhook, same
     payload and secret, to tests/webhook_receiver.py. Checks X-Hub-Signature-256 and that the
     payload has what ZammadEvent.parse reads.
  5. Optional: the app's webhook endpoint, if the app is running (bad signature -> 401).

Exit code 0 when nothing FAILed. WARN marks something the app tolerates but should be looked at.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime

URL = os.environ.get("ZAMMAD_LOCAL_URL", "http://localhost:8090").rstrip("/")
ADMIN_TOKEN = os.environ.get("ZAMMAD_ADMIN_TOKEN", "")
AGENT_TOKEN = os.environ.get("ZAMMAD_TOKEN", "")
RECEIVER = os.environ.get("RECEIVER_LOCAL_URL", "http://localhost:8091").rstrip("/")
RECEIVER_IN_DOCKER = "http://webhook-receiver:8000/hook"
SECRET = os.environ.get("ZAMMAD_WEBHOOK_SECRET", "")
WEBHOOK_URL = os.environ.get("CMP_WEBHOOK_URL", "")
AGENCIES = dict(a.split("=", 1) for a in os.environ.get("CMP_AGENCIES", "visalia=City of Visalia").split(","))
APP_URL = os.environ.get("CMP_APP_URL", "http://localhost:8080").rstrip("/")

APP_WEBHOOK_NAME = "CMP application (City copy of tickets)"
APP_TRIGGER_NAMES = ["CMP: new tickets to the application", "CMP: ticket changes to the application"]
TEST_WEBHOOK_NAME = "CMP local test receiver"
MARKER = "[cmp-local-test]"
# 1x1 PNG: the "screenshot" the app attaches
PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")).decode()

results: list[tuple[str, str, str]] = []


def record(status: str, name: str, detail: str = "") -> None:
    results.append((status, name, detail))
    print(f"[{status:4}] {name}" + (f": {detail}" if detail else ""), flush=True)


def ok(name, detail=""):
    record("PASS", name, detail)


def fail(name, detail=""):
    record("FAIL", name, detail)


def warn(name, detail=""):
    record("WARN", name, detail)


def skip(name, detail=""):
    record("SKIP", name, detail)


def call(method: str, url: str, token: str | None = None, body=None, headers=None, raw: bytes | None = None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = f"Token token={token}"
    req = urllib.request.Request(url, method=method, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read()
            try:
                return resp.status, (json.loads(text) if text.strip() else None)
            except ValueError:
                return resp.status, text[:500].decode(errors="replace")  # a page, not JSON
    except urllib.error.HTTPError as ex:
        text = ex.read().decode(errors="replace")
        try:
            return ex.code, json.loads(text)
        except ValueError:
            return ex.code, text[:500]


def api(method, path, token, body=None):
    return call(method, URL + path, token, body)


def by_name(kind: str) -> dict[str, dict]:
    status, items = api("GET", f"/api/v1/{kind}?per_page=500", ADMIN_TOKEN)
    if status != 200 or not isinstance(items, list):
        raise RuntimeError(f"GET {kind}: {status} {items}")
    return {i["name"]: i for i in items}


def upsert(kind: str, body: dict) -> dict:
    existing = by_name(kind).get(body["name"])
    if existing:
        status, out = api("PUT", f"/api/v1/{kind}/{existing['id']}", ADMIN_TOKEN, body)
    else:
        status, out = api("POST", f"/api/v1/{kind}", ADMIN_TOKEN, body)
    if status not in (200, 201):
        raise RuntimeError(f"{kind} {body['name']}: {status} {out}")
    return out


def readable_time(value) -> bool:
    """What ZammadEvent.time() reads: ISO-8601 with an offset, or Zammad's "2026-12-08 22:06:20 UTC"."""
    if not isinstance(value, str) or not value or value.startswith("#{"):
        return False
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S %Z", "%Y-%m-%d %H:%M:%S %z"):
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            continue
    return False


def ensure_customer(email: str, organization: str):
    """HttpZammadClient.customer: find or create the customer, in the agency's organization."""
    query = urllib.parse.quote(f'email:"{email}"')
    status, found = api("GET", f"/api/v1/users/search?query={query}&limit=10&expand=true", AGENT_TOKEN)
    if status != 200 or not isinstance(found, list):
        return f"guess:{email}", f"user search {status}"
    user = next((u for u in found if str(u.get("email", "")).lower() == email.lower()), None)
    if user is None:
        status, created = api("POST", "/api/v1/users", AGENT_TOKEN,
                              {"email": email, "organization": organization, "roles": ["Customer"]})
        return (created["id"], "created") if status in (200, 201) else (f"guess:{email}", f"create {status} {created}")
    others = list(user.get("organizations") or [])
    if not user.get("organization"):
        api("PUT", f"/api/v1/users/{user['id']}", AGENT_TOKEN, {"organization": organization})
        return user["id"], "organization set"
    if user["organization"] != organization and organization not in others:
        api("PUT", f"/api/v1/users/{user['id']}", AGENT_TOKEN, {"organizations": others + [organization]})
        return user["id"], "organization added"
    return user["id"], "already in the organization"


# 1 ----------------------------------------------------------------------------------------------
def test_up_and_tokens() -> bool:
    try:
        status, _ = call("GET", URL + "/")
    except OSError as ex:
        fail("Zammad answers", f"{URL}: {ex}")
        return False
    (ok if status == 200 else fail)("Zammad answers", f"{URL} -> {status}")
    if not ADMIN_TOKEN or not AGENT_TOKEN:
        fail("Tokens present", "ZAMMAD_ADMIN_TOKEN / ZAMMAD_TOKEN missing: run ./start_docker.sh (seed)")
        return False
    status, me = api("GET", "/api/v1/users/me", ADMIN_TOKEN)
    (ok if status == 200 else fail)("Admin token", f"{status} {me.get('email') if isinstance(me, dict) else me}")
    status, me = api("GET", "/api/v1/users/me", AGENT_TOKEN)
    (ok if status == 200 else fail)("Agent token (the app's ZAMMAD_TOKEN)",
                                    f"{status} {me.get('email') if isinstance(me, dict) else me}")
    return status == 200


# 2 ----------------------------------------------------------------------------------------------
def test_configuration() -> dict | None:
    expect = {
        "calendars": ["Support hours", "24x7"],
        "groups": ["Tier 1", "Tier 2", "Security"],
        "ticket_priorities": ["S1", "S2", "S3", "S4"],
        "organizations": list(AGENCIES),
        "slas": ["Severity 1", "Severity 2", "Severity 3", "Severity 4"],
        "webhooks": [APP_WEBHOOK_NAME],
        "triggers": APP_TRIGGER_NAMES,
    }
    found = {}
    for kind, names in expect.items():
        try:
            found[kind] = by_name(kind)
        except RuntimeError as ex:
            fail(f"Configured {kind}", str(ex))
            continue
        missing = [n for n in names if n not in found[kind]]
        (fail if missing else ok)(f"Configured {kind}", f"missing {missing}" if missing else ", ".join(names))
    hook = found.get("webhooks", {}).get(APP_WEBHOOK_NAME)
    if hook:
        if WEBHOOK_URL and hook.get("endpoint") != WEBHOOK_URL:
            fail("App webhook endpoint", f"{hook.get('endpoint')} != CMP_WEBHOOK_URL {WEBHOOK_URL}")
        else:
            ok("App webhook endpoint", hook.get("endpoint", ""))
        try:
            json.loads(hook.get("custom_payload") or "")
            ok("App webhook payload is JSON")
        except ValueError:
            fail("App webhook payload is JSON", str(hook.get("custom_payload"))[:200])
    if hook:
        hook["_app_triggers"] = [found.get("triggers", {}).get(n) for n in APP_TRIGGER_NAMES]
    return hook


# 3 ----------------------------------------------------------------------------------------------
def test_app_calls(tenant: str) -> dict | None:
    city_ticket, request_id = uuid.uuid4(), uuid.uuid4()
    tags = [f"cmp-ticket-{city_ticket}", f"cmp-req-{request_id}", f"cmp-tenant-{tenant}"]
    title = f"{MARKER} Daily report will not save"
    customer_email = f"tester.{city_ticket.hex[:8]}@visalia.example"
    customer_id, how = ensure_customer(customer_email, tenant)
    (ok if isinstance(customer_id, int) else fail)("Customer in the agency's organization (users search/create/update)",
                                                   f"{customer_email}: {how}")
    body = {  # what HttpZammadClient.create sends
        "title": title,
        "group": "Tier 1",
        "customer_id": customer_id,
        "organization": tenant,
        "priority": "S2",
        "article": {
            "subject": title,
            "body": "Severity 2. Page /projects/1/daily-reports, browser Firefox, request "
                    f"{request_id}.\n\nSaving the report gives an error.",
            "type": "web",
            "internal": False,
            "sender": "Customer",
            "content_type": "text/plain",
            "attachments": [{"filename": "screenshot.png", "data": PNG, "mime-type": "image/png"}],
        },
    }
    status, created = api("POST", "/api/v1/tickets", AGENT_TOKEN, body)
    if status not in (200, 201) or not isinstance(created, dict) or not created.get("id"):
        fail("Create ticket (POST /api/v1/tickets)", f"{status} {created}")
        return None
    tid, number = created["id"], created.get("number")
    ok("Create ticket (POST /api/v1/tickets)", f"id {tid}, number {number}")

    status, t = api("GET", f"/api/v1/tickets/{tid}?expand=true", AGENT_TOKEN)
    if status == 200:
        checks = {"group": "Tier 1", "priority": "S2", "customer": customer_email}
        bad = {k: t.get(k) for k, v in checks.items() if t.get(k) != v}
        (fail if bad else ok)("Ticket fields (group, priority, customer)",
                              f"expected {checks}, got {bad}" if bad else json.dumps(checks))
        if t.get("organization") == tenant:
            ok("Ticket organization is the agency", tenant)
        else:
            fail("Ticket organization is the agency",
                 f"got {t.get('organization')!r}: Zammad sets the ticket's organization to the "
                 "customer's (check_default_organization)")
        if t.get("first_response_at"):
            fail("Opening the ticket is not a first response",
                 f"first_response_at {t['first_response_at']} at creation: the first article must "
                 "be sent with sender Customer, else the S1-S4 response SLA starts met")
        else:
            ok("Opening the ticket is not a first response")
    else:
        fail("Read ticket back", f"{status} {t}")

    status, arts = api("GET", f"/api/v1/ticket_articles/by_ticket/{tid}", AGENT_TOKEN)
    atts = arts[0].get("attachments", []) if status == 200 and arts else []
    (ok if any(a.get("filename") == "screenshot.png" for a in atts) else fail)(
        "Screenshot attached to the first article", f"{[a.get('filename') for a in atts]}")

    tag_errors = []
    for tag in tags:  # HttpZammadClient: POST /api/v1/tags/add per tag
        status, out = api("POST", "/api/v1/tags/add", AGENT_TOKEN, {"item": tag, "object": "Ticket", "o_id": tid})
        if status not in (200, 201):
            tag_errors.append(f"{tag}: {status} {out}")
    status, have = api("GET", f"/api/v1/tags?object=Ticket&o_id={tid}", AGENT_TOKEN)
    have_tags = have.get("tags", []) if isinstance(have, dict) else []
    missing = [t for t in tags if t not in have_tags]
    (fail if tag_errors or missing else ok)("Tags added (POST /api/v1/tags/add)",
                                            "; ".join(tag_errors) or (f"missing {missing}" if missing else ", ".join(tags)))

    # HttpZammadClient.findByTag: GET /api/v1/tickets/search?query=tags:"<tag>"&limit=2
    query = urllib.parse.quote(f'tags:"{tags[0]}"')
    hit, last = None, None
    deadline = time.time() + 120  # the search index is updated by a background job
    while time.time() < deadline and hit is None:
        status, last = api("GET", f"/api/v1/tickets/search?query={query}&limit=2", AGENT_TOKEN)
        if status == 200:
            ids = []
            if isinstance(last, list):
                ids = [x.get("id") for x in last]
            elif isinstance(last, dict):
                ids = [v.get("id") for v in (last.get("assets", {}).get("Ticket", {}) or {}).values()]
            if tid in ids:
                hit = ids
                break
        time.sleep(3)
    if hit is None:
        fail("Find by tag (search, as a retry does)", f"ticket {tid} not found in 120 s; last: {str(last)[:300]}")
    elif len(hit) != 1:
        warn("Find by tag (search, as a retry does)", f"found {len(hit)} tickets for one tag: {hit}")
    else:
        ok("Find by tag (search, as a retry does)", f"tags:\"{tags[0]}\" -> ticket {tid}")

    reply = {  # HttpZammadClient.reply
        "ticket_id": tid,
        "body": f"From: {customer_email}\n\nIt happens on every project.",
        "type": "web",
        "internal": False,
        "sender": "Customer",
        "content_type": "text/plain",
    }
    status, art = api("POST", "/api/v1/ticket_articles", AGENT_TOKEN, reply)
    if status in (200, 201) and isinstance(art, dict) and art.get("id"):
        ok("City reply (POST /api/v1/ticket_articles, sender Customer)",
           f"article {art['id']}, sender {art.get('sender')}")
    else:
        fail("City reply (POST /api/v1/ticket_articles, sender Customer)", f"{status} {art}")
        art = None
    return {"id": tid, "number": number, "tags": tags, "tenant": tenant,
            "reply_id": art.get("id") if art else None}


# 4 ----------------------------------------------------------------------------------------------
def setup_test_webhook(app_hook: dict) -> bool:
    try:
        status, health = call("GET", RECEIVER + "/health")
    except OSError as ex:
        fail("Webhook receiver", f"{RECEIVER}: {ex}")
        return False
    if status != 200 or not health.get("secret_set"):
        fail("Webhook receiver", f"{status} {health} (ZAMMAD_WEBHOOK_SECRET not passed?)")
        return False
    call("DELETE", RECEIVER + "/received")
    try:
        hook = upsert("webhooks", {
            "name": TEST_WEBHOOK_NAME,
            "endpoint": RECEIVER_IN_DOCKER,
            "signature_token": SECRET,
            "ssl_verify": False,
            "active": True,
            "customized_payload": True,
            "custom_payload": app_hook.get("custom_payload"),
            "note": "Local tests only (tests/test_zammad.py): a copy of the app's webhook",
        })
        for app_trigger in app_hook.get("_app_triggers") or []:
            if not app_trigger:
                continue
            # the app's trigger conditions, limited to the test tickets
            upsert("triggers", {
                "name": f"CMP local test: {app_trigger['name']}",
                "activator": app_trigger.get("activator", "action"),
                "execution_condition_mode": app_trigger.get("execution_condition_mode", "always"),
                "condition": {**app_trigger["condition"],
                              "ticket.title": {"operator": "contains", "value": MARKER}},
                "perform": {"notification.webhook": {"webhook_id": hook["id"]}},
                "active": True,
            })
    except RuntimeError as ex:
        fail("Test webhook and triggers (copies of the app's)", str(ex))
        return False
    ok("Test webhook and triggers (copies of the app's)", f"{TEST_WEBHOOK_NAME} -> {RECEIVER_IN_DOCKER}")
    return True


def test_webhook(ticket: dict) -> None:
    deadline = time.time() + 120
    calls: list = []
    while time.time() < deadline:
        _, received = call("GET", RECEIVER + "/received")
        calls = [c for c in received or []
                 if str(((c.get("json") or {}).get("ticket") or {}).get("id")) == str(ticket["id"])]
        with_reply = [c for c in calls if str(((c.get("json") or {}).get("article") or {}).get("id")) == str(ticket["reply_id"])]
        if calls and (with_reply or not ticket["reply_id"]):
            break
        time.sleep(3)
    if not calls:
        fail("Webhook called for the ticket", "nothing received in 120 s (see: docker compose logs zammad-scheduler)")
        return
    ok("Webhook called for the ticket", f"{len(calls)} call(s)")

    last = calls[-1]
    (ok if all(c["sha256_valid"] for c in calls) else fail)(
        "X-Hub-Signature-256 verifies (what ZammadEvent.verify checks)",
        f"headers: {sorted(k for k in last['headers'] if k.lower().startswith('x-hub'))}")

    payload = last.get("json")
    if not isinstance(payload, dict):
        fail("Payload is JSON", last.get("raw", "")[:300])
        return
    t, a = payload.get("ticket", {}), payload.get("article", {})
    problems = []
    if str(t.get("id")) != str(ticket["id"]):
        problems.append(f"ticket.id {t.get('id')}")
    if str(t.get("number")) != str(ticket["number"]):
        problems.append(f"ticket.number {t.get('number')}")
    if t.get("priority") != "S2":
        problems.append(f"ticket.priority {t.get('priority')!r} (severity would be 3)")
    if t.get("state") not in ("new", "open"):
        problems.append(f"ticket.state {t.get('state')!r}")
    (fail if problems else ok)("Payload: ticket id, number, state, priority",
                               "; ".join(problems) or f"{t.get('id')}, {t.get('number')}, {t.get('state')}, {t.get('priority')}")

    if "tags" in t:
        warn("Payload: no ticket.tags", f"{t.get('tags')!r}: not a Zammad template variable; drop it from the payload")
    # ZammadEvent.tenant(): the organization (one per agency, named by tenant id)
    org = t.get("organization")
    (ok if org == ticket["tenant"] else fail)(
        "Payload: the agency is the organization (ZammadEvent.tenant)",
        repr(org) if org == ticket["tenant"] else
        f"{org!r}: multi mode then depends on the support_bridge lookup by Zammad id")

    reply_calls = [c for c in calls if str(((c.get("json") or {}).get("article") or {}).get("id")) == str(ticket["reply_id"])]
    if ticket["reply_id"] and reply_calls:
        art = reply_calls[-1]["json"]["article"]
        ok_art = art.get("sender") == "Customer" and str(art.get("internal")).lower() == "false"
        (ok if ok_art else fail)("Payload article (reply)", f"sender {art.get('sender')!r}, internal {art.get('internal')!r}")
    elif ticket["reply_id"]:
        fail("Payload article (reply)", "no call carried the reply's article id")

    times = {k: t.get(k) for k in ("created_at", "first_response_escalation_at", "close_escalation_at")}
    bad = {k: v for k, v in times.items() if v and not readable_time(v)}
    if bad or not readable_time(times["created_at"]):
        fail("Payload times readable by ZammadEvent.time()", f"unreadable: {bad or times}")
    else:
        ok("Payload times readable by ZammadEvent.time()", json.dumps(times))


# 5 ----------------------------------------------------------------------------------------------
def test_app_endpoint() -> None:
    try:
        status, _ = call("GET", APP_URL + "/api/actuator/health")
    except OSError:
        skip("App webhook endpoint", f"app not running at {APP_URL}")
        return
    if status != 200:
        skip("App webhook endpoint", f"{APP_URL}/api/actuator/health -> {status}")
        return
    status, out = call("POST", APP_URL + "/api/v1/support/zammad/webhook", raw=b'{"ticket":{"id":1}}',
                       headers={"X-Hub-Signature-256": "sha256=" + "0" * 64})
    if status == 401:
        ok("App webhook endpoint rejects a bad signature", "401")
    elif status == 404:
        warn("App webhook endpoint", "404: the app has no ZAMMAD_WEBHOOK_SECRET set (webhook off)")
    else:
        fail("App webhook endpoint rejects a bad signature", f"{status} {out}")


def main() -> int:
    print(f"Zammad {URL}  receiver {RECEIVER}")
    if test_up_and_tokens():
        app_hook = test_configuration()
        hooked = bool(app_hook) and setup_test_webhook(app_hook)
        ticket = test_app_calls(next(iter(AGENCIES)))
        if hooked and ticket:
            test_webhook(ticket)
        elif not app_hook:
            skip("Webhook", "the app's webhook is not configured")
    test_app_endpoint()
    counts = {s: sum(1 for r in results if r[0] == s) for s in ("PASS", "WARN", "FAIL", "SKIP")}
    print("\nSummary: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
