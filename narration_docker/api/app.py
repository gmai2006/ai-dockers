"""A small service that writes the spoken walkthrough of a test case with a local model (Ollama, on the CPU).

  GET  /live      the process is up (the container health check)
  GET  /health    is Ollama reachable and is the model there?  {"ready": true, ...}
  POST /narrate   {"case_id": "TC-G3-1"}            the case is read from TEST_CASES_DIR/<id>.json
                  {"case": {title, status, precondition, steps, expectedResult, context}}   or send the case itself
                  {"review": true}                   also review the script (see /review) and return the reviewed text
                  -> {"id", "title", "status", "text", "ok", "attempts", "problems", "seconds", "model", "review"?}
  POST /rewrite   {"case": {...}, "segments": [{"for", "text", "max_words", "shows"}, ...]}
                  rewrites the segments of a narration that is timed to a recording (card, one per clip, close): one text per
                  segment, in the same order, each within its max_words, checked against the rules, retried with the problems named
                  -> {"segments": [text, ...], "ok", "problems", "attempts", "seconds", "model"}
  POST /review    {"case_id"|"case": ..., "text": "..."}   the review pass on a script that already exists:
                  a model fact-check of every statement against the test case (unsupported, contradicted, stronger than the
                  expected result, code read aloud), which corrects only those statements, plus cheap checks (numbers and
                  names the case never mentions) and the rules again
                  -> {"review": "ok"|"fixed"|"flagged", "issues": [...], "grounding": [...], "text": the script to use, ...}

The text is checked against the rules of the walkthroughs (rules.py); when it breaks one, the model is asked again with the
problems named, up to NARRATION_RETRIES times, and the best attempt is returned with "ok": false and its remaining problems if
none passes. One request at a time: the model is the bottleneck. From Python:
  requests.post("http://127.0.0.1:8190/narrate", json={"case_id": "TC-G3-1"}, timeout=1500).json()["text"]
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import rules

OLLAMA = os.environ.get("OLLAMA_URL", "http://narration-ollama:11434").rstrip("/")
MODEL = os.environ.get("NARRATION_MODEL", "mistral-small3.2:24b")
TIMEOUT = float(os.environ.get("NARRATION_TIMEOUT", "1200"))
RETRIES = int(os.environ.get("NARRATION_RETRIES", "2"))
CASES = Path(os.environ.get("TEST_CASES_DIR", "/data/test-cases"))
PERSONAS = {"test_admin": "an administrator", "test_supervisor": "a supervisor", "test_agent": "a 311 agent",
            "test_field": "a field worker", "test_reports": "a report viewer", "test_exec": "an executive",
            "test_kb": "a knowledge-base editor", "test_user": "a staff user"}

app = FastAPI(title="Narration generator", version="1.0")
lock = asyncio.Lock()


class NarrateRequest(BaseModel):
    case_id: str | None = None
    case: dict | None = None
    review: bool = False
    domain: str | None = None      # optional: what the application is (replaces the 311 description in the prompt)


class RewriteRequest(BaseModel):
    case: dict
    segments: list[dict]
    domain: str | None = None      # optional: what the application is (replaces the 311 description in the prompt)


class ReviewRequest(BaseModel):
    case_id: str | None = None
    case: dict | None = None
    text: str
    domain: str | None = None


def clean_precondition(text: str) -> str:
    """The precondition without the developer setup, usernames and routes."""
    t = re.sub(r"Dev stack running with the (?:U0\.3 )?demo (?:data|seed)[^.]*\.", "", text or "")
    t = re.sub(r"test accounts in development_login_cheatsheet\.md\.?", "", t)
    t = re.sub(r"The recorded Playwright specs use a mocked API\.?", "", t)
    t = re.sub(r"\bRoute:\s*\S+?(?=\.(?:\s|$)|\s|$)\.?", "", t)
    t = re.sub(r"(test_[a-z_]+)\s*\([a-z_ ]+\)", lambda m: PERSONAS.get(m.group(1), "a staff user"), t)
    t = re.sub(r"test_[a-z_]+", lambda m: PERSONAS.get(m.group(0), "a staff user"), t)
    t = t.replace("`", "")
    return re.sub(r"\s{2,}", " ", t).strip(" ;.") + ("." if t.strip() else "")


def load_case(case_id: str) -> dict:
    path = CASES / f"{case_id}.json"
    if not re.fullmatch(r"TC-[A-Za-z0-9-]+", case_id) or not path.is_file():
        raise HTTPException(404, f"no test case {case_id}")
    d = json.loads(path.read_text(encoding="utf-8"))
    notes = d.get("notes", [])
    status = next((n.split(" ")[1] for n in notes if n.startswith("Status: ")), "Auto")
    context = next((n[len("Context: "):] for n in notes if n.startswith("Context: ")), "")
    title = re.sub(r"^(?:Core journey \d+: |[GP]?\d+\.\d+ |G\d+\.\d+ )", "", d["title"])
    return {"id": d["id"], "title": title, "status": status, "precondition": clean_precondition(d.get("precondition", "")),
            "steps": d.get("steps", []), "expectedResult": d.get("expectedResult", ""), "context": context[:700].replace("`", "")}


async def ask(client: httpx.AsyncClient, messages: list[dict]) -> str:
    r = await client.post(f"{OLLAMA}/api/chat", json={
        "model": MODEL, "messages": messages, "stream": False, "keep_alive": -1,
        "options": {"temperature": 0.2, "top_p": 0.9, "num_ctx": 4096, "num_predict": 420}})
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def with_domain(prompt: str, domain: str | None) -> str:
    """The prompt for another application than the 311 one (the style and the rules stay the same)."""
    if not domain:
        return prompt
    return prompt.replace("a 311 resident-services application (City of Loveland)", domain).replace(
        "a 311 resident-services application", domain).replace(
        "People by role (a resident, a 311 agent, a supervisor, an administrator)", "People by role, as the test case names them").replace(
        "roles for people (a resident, a 311 agent, a supervisor, an administrator)", "roles for people as the test case names them")


def resolve_case(case_id: str | None, case: dict | None) -> dict:
    if case_id:
        return load_case(case_id)
    if case:
        return {**case, "precondition": clean_precondition(case.get("precondition", ""))}
    raise HTTPException(422, "send case_id or case")


async def review_text(client: httpx.AsyncClient, case: dict, text: str, domain: str | None = None) -> dict:
    """The review pass. Returns {"review": ok|fixed|flagged, "issues": [...], "grounding": [...], "text": the script to use}."""
    out = {"review": "ok", "issues": [], "grounding": [], "text": text}
    try:
        r = await client.post(f"{OLLAMA}/api/chat", json={
            "model": MODEL, "stream": False, "keep_alive": -1, "format": "json",
            "messages": [{"role": "system", "content": with_domain(rules.REVIEW_PROMPT, domain)},
                         {"role": "user", "content": rules.review_prompt(case, text)}],
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 600}})
        r.raise_for_status()
        verdict = json.loads(r.json()["message"]["content"])
    except (httpx.HTTPError, ValueError, KeyError) as e:        # the model did not give usable JSON: a human looks
        return {**out, "review": "flagged", "issues": [f"the review did not return a usable answer ({str(e)[:80]})"]}
    issues = [str(i) for i in (verdict.get("issues") or [])][:8]
    fixed = re.sub(r"\s*\n\s*", " ", str(verdict.get("script") or "")).strip().strip('"')
    if verdict.get("verdict") == "fixed" and issues and fixed:
        broken = rules.problems(fixed)
        if broken:                                              # the correction breaks the rules: keep the original, flag it
            return {**out, "review": "flagged", "issues": issues + [f"the correction breaks a rule: {broken[0]}"]}
        out.update(review="fixed", issues=issues, text=fixed)
    elif issues:
        out.update(review="flagged", issues=issues)
    out["grounding"] = rules.grounding(out["text"], case)
    if out["grounding"] and out["review"] == "ok":
        out["review"] = "flagged"
    return out


@app.get("/live")
def live():
    return {"status": "ok"}


@app.get("/health")
async def health():
    out = {"ready": False, "model": MODEL, "ollama": OLLAMA, "model_present": False}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            tags = (await client.get(f"{OLLAMA}/api/tags")).json()
        names = [m.get("name") for m in tags.get("models", [])]
        out["model_present"] = MODEL in names or f"{MODEL}:latest" in names
        out["models"] = names
        out["ready"] = out["model_present"]
    except Exception as e:                                   # Ollama not up yet
        out["error"] = str(e)[:200]
    return out


@app.post("/narrate")
async def narrate(req: NarrateRequest):
    case = resolve_case(req.case_id, req.case)
    messages = [{"role": "system", "content": with_domain(rules.SYSTEM_PROMPT, req.domain)}]
    for question, answer in rules.EXAMPLES:
        messages += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
    messages.append({"role": "user", "content": rules.user_prompt(case)})
    started = time.time()
    best, best_problems, attempts = "", ["no answer"], 0
    reviewed = {"review": "flagged", "issues": ["no script was written"], "grounding": []}
    async with lock:                                          # one script at a time
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                for attempt in range(RETRIES + 1):
                    attempts += 1
                    text = re.sub(r"\s*\n\s*", " ", await ask(client, messages)).strip().strip('"')
                    found = rules.problems(text)
                    if not best or len(found) < len(best_problems):
                        best, best_problems = text, found
                    if not found:
                        break
                    messages += [{"role": "assistant", "content": text},
                                 {"role": "user", "content": "Rewrite the script and fix these problems, keeping everything "
                                  "else that is accurate. Output only the script.\n- " + "\n- ".join(found[:8])}]
            if req.review and best:
                    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                        reviewed = await review_text(client, case, best, req.domain)
                    best = reviewed["text"]
        except httpx.HTTPError as e:
            raise HTTPException(503, f"the model did not answer: {e!r}"[:300])
    result = {"id": case.get("id"), "title": case.get("title"), "status": case.get("status"), "text": best,
              "ok": not best_problems, "attempts": attempts, "problems": best_problems,
              "seconds": round(time.time() - started, 1), "model": MODEL}
    if req.review:
        result.update(review=reviewed["review"], issues=reviewed["issues"], grounding=reviewed["grounding"])
    return result


@app.post("/review")
async def review(req: ReviewRequest):
    case = resolve_case(req.case_id, req.case)
    started = time.time()
    async with lock:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                result = await review_text(client, case, req.text.strip(), req.domain)
        except httpx.HTTPError as e:
            raise HTTPException(503, f"the model did not answer: {e!r}"[:300])
    return {"id": case.get("id"), **result, "seconds": round(time.time() - started, 1), "model": MODEL}


@app.post("/rewrite")
async def rewrite(req: RewriteRequest):
    """Rewrite the segments of a primitive narration; the segments stay separate so they stay timed to their pictures."""
    case = {**req.case, "precondition": clean_precondition(req.case.get("precondition", ""))}
    segs = req.segments
    if not segs or any(not {"for", "text", "max_words"} <= set(x) for x in segs):
        raise HTTPException(422, "each segment needs for, text and max_words")
    limits = [int(x["max_words"]) for x in segs]
    system = rules.REWRITE_PROMPT
    if req.domain:
        system = system.replace("a 311 resident-services application (City of Loveland)", req.domain).replace(
            "roles for people (a resident, a 311 agent, a supervisor, an administrator)", "roles for people as the test case names them")
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": rules.REWRITE_EXAMPLE_IN},
                {"role": "assistant", "content": rules.REWRITE_EXAMPLE_OUT},
                {"role": "user", "content": rules.rewrite_prompt(case, segs)}]
    started = time.time()
    best, best_problems, attempts = [x["text"] for x in segs], ["no answer"], 0
    async with lock:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                for _ in range(RETRIES + 1):
                    attempts += 1
                    r = await client.post(f"{OLLAMA}/api/chat", json={
                        "model": MODEL, "messages": messages, "stream": False, "keep_alive": -1, "format": "json",
                        "options": {"temperature": 0.2, "top_p": 0.9, "num_ctx": 4096, "num_predict": 700}})
                    r.raise_for_status()
                    raw = r.json()["message"]["content"]
                    try:
                        items = sorted(json.loads(raw)["segments"], key=lambda d: int(d["index"]))
                        texts = [re.sub(r"\s*\n\s*", " ", str(d["text"])).strip().strip('"') for d in items]
                    except (ValueError, KeyError, TypeError):
                        found, texts = ["the answer was not the JSON asked for: {\"segments\": [{\"index\": 0, \"text\": ...}]}"], None
                    else:
                        found = ([f"{len(texts)} segments given, {len(segs)} needed: one per input segment, in order"]
                                 if len(texts) != len(segs) else rules.segment_problems(texts, limits))
                    if texts is not None and len(texts) == len(segs) and (best_problems == ["no answer"] or len(found) < len(best_problems)):
                        best, best_problems = texts, found
                    if not found:
                        break
                    messages += [{"role": "assistant", "content": raw},
                                 {"role": "user", "content": "Fix these problems and answer again with the same JSON shape, "
                                  "keeping everything else:\n- " + "\n- ".join(found[:8])}]
        except httpx.HTTPError as e:
            raise HTTPException(503, f"the model did not answer: {e!r}"[:300])
    return {"segments": best, "ok": not best_problems, "problems": best_problems if best_problems != ["no answer"] else ["no usable answer"],
            "attempts": attempts, "seconds": round(time.time() - started, 1), "model": MODEL}
