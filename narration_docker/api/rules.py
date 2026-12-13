"""The rules of the spoken walkthroughs (ai_narration/), as a prompt and as a checker.

The checker is the same as python/check_ai_narration.py of the repository (kept here so the image has no dependency on the
repository): a script must not contain IDs, codes, paths, URLs, developer setup or an abbreviation used before it is spelled
out; it should be about 60 to 140 words with sentences of 8 to 20 words.
"""
from __future__ import annotations

import json
import re

SYSTEM_PROMPT = """You write the spoken walkthrough of one test case of a 311 resident-services application (City of Loveland). A narrator reads it aloud over a screen recording of that case.

STYLE
- Instructional second person, present tense, like a guide beside the viewer: "Open the queue. Select a case. Notice the timeline." Say who is signed in and where in one sentence first (from the precondition), then walk the steps in order, turning each step and each "Verify" item into an instruction plus what to look for, and end with one sentence stating the expected result.
- Short sentences of 8 to 20 words, one idea each (never more than 25). 60 to 140 words in all, one plain paragraph: no bullets, no headings, no markdown.
- People by role (a resident, a 311 agent, a supervisor, an administrator), never usernames. Present tense, active voice, plain words. No marketing words.

ACCURACY (the most important rule)
- Say only what the test case says. Do not invent a screen, button, number, name, feature or outcome. If the case gives little, write less. Where the source is truncated or only names code, stay general.
- The closing sentence must not be stronger than the expected result.
- If the status is Gap, the check is not complete: write what will be checked and end by saying plainly that this part is still open and not yet verified. If the status is Manual, write it as checks a person does by hand.
- If the precondition says what to do "On a phone", include that advice as one sentence.

NEVER put any of these in the spoken text
- IDs of any kind: case IDs (TC-...), task numbers (G3.2, 15.3), requirement codes (F4, U13, R8, T10, S10, A2), migration numbers (V6, V23), case numbers (SR-...).
- Paths, routes, URLs, HTTP verbs, file names, class names, code, backticks. Say what the thing is in plain words ("the staff queue"), never "/staff/queue".
- Developer setup: dev stack, demo data, mocked API, Playwright, docker, seed, test accounts.
- Technical words: JSON, SQL, CSS, SDK, DTO, CI, RFP, SSE, README. Describe them in plain words.
- An abbreviation before it is spelled out: write "service level agreement (SLA)", "geographic information system (GIS)", "text message" for SMS, "portable document format (PDF)", "frequently asked questions (FAQ)", "knowledge base" for KB, "Web Content Accessibility Guidelines (WCAG)", "artificial intelligence (AI)", "user acceptance testing" for UAT, "user interface" for UI. 311 and 911 may be written as numbers.

Developer-only cases (database, interface, code organization) have no screen: write plain "what is checked" sentences about what the City gets, without code names.

Output ONLY the script text."""

EXAMPLES = [
    ("""Title: Split-view queue
Status: Auto
Precondition: a 311 agent (agent), on the staff console.
Steps:
- Open /staff
- Verify: saved views | case list | case panel; several cases as tabs; bulk actions; shortcuts (j/k to move, a to assign, c to comment)
Expected result: The 3.4 tests pass on the new layout.""",
     "A 311 agent opens the staff console. Look at the split view: saved views, the case list, and the case panel. "
     "Open several cases and notice that they stay open as tabs. Select a few cases and try the bulk actions. Then try the "
     "keyboard shortcuts. Press J and K to move through the list, A to assign, and C to comment. The agent works the whole "
     "queue without leaving the page."),
    ("""Title: Sandbox runs
Status: Gap
Precondition: an administrator, on the administration area.
Steps:
(none: this case points to a testing task in the work list)
Expected result: Sandbox runs are done.""",
     "An administrator opens the administration area. This case has no steps of its own. It points to a testing task in the "
     "project's work list. The check is to confirm that the sandbox test runs are carried out. This part is still open and "
     "not yet verified."),
]

FORBIDDEN = [
    (re.compile(r"\bTC-[A-Z0-9-]+"), "a case ID"),
    (re.compile(r"\bSR-\d{4}-\d+"), "a case number"),
    (re.compile(r"\b[GP]\d{1,2}\.\d{1,2}\b"), "a task number"),
    (re.compile(r"\b[FURTSA]\d{1,2}\b"), "a requirement code"),
    (re.compile(r"\bV\d{1,3}\b"), "a migration number"),
    (re.compile(r"`"), "a backtick"),
    (re.compile(r"(?<![\w.])/[A-Za-z0-9_:\-]+(?:/[A-Za-z0-9_:\-.]+)*"), "a route or path"),
    (re.compile(r"https?://"), "a URL"),
    (re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/"), "an HTTP call"),
    (re.compile(r"\btest_[a-z_]+\b"), "a username"),
    (re.compile(r"\b(?:dev stack|mocked API|test account|demonstration data|demo data|dev profile)\b", re.I), "developer setup"),
    (re.compile(r"\b[\w-]+\.(?:java|jsx?|json|py|sql|md|yml|html)\b"), "a file name"),
]
FORBIDDEN_WORDS = ["JSON", "SQL", "CSS", "SDK", "DTO", "DTOs", "RFP", "SSE", "README", "Playwright", "Docker", "docker",
                   "Flyway", "PostgreSQL", "localhost"]
EXPAND = {
    "SLA": ["service level agreement"], "SLAs": ["service level agreement"], "GIS": ["geographic information system"],
    "SMS": ["text message"], "PDF": ["portable document format"], "KB": ["knowledge base"],
    "FAQ": ["frequently asked questions"], "WCAG": ["web content accessibility guidelines"],
    "PWA": ["progressive web app"], "ACR": ["accessibility conformance report"], "UAT": ["user acceptance test"],
    "AI": ["artificial intelligence"], "CSV": ["comma-separated values", "comma separated values"],
    "EXIF": ["photo metadata"], "GPS": ["satellite location", "global positioning system"],
    "API": ["application programming interface"], "UI": ["user interface"], "OTP": ["one-time code", "one-time passcode"],
}
WORDS_MIN, WORDS_MAX = 25, 200


def problems(text: str) -> list[str]:
    """What breaks the rules in `text` (empty: it passes)."""
    out: list[str] = []
    words = len(text.split())
    if words < WORDS_MIN:
        out.append(f"only {words} words: write at least {WORDS_MIN}")
    if words > WORDS_MAX:
        out.append(f"{words} words: shorten it to at most 140")
    if "\n-" in text or text.lstrip().startswith(("-", "*", "#")):
        out.append("use one plain paragraph, no bullets or headings")
    for rx, what in FORBIDDEN:
        for m in rx.finditer(text):
            out.append(f"contains {what}: '{m.group(0)}' (say it in plain words)")
    for w in FORBIDDEN_WORDS:
        if re.search(rf"\b{re.escape(w)}\b", text):
            out.append(f"contains the technical word '{w}' (describe it in plain words)")
    low = text.lower()
    for abbr, spelled in EXPAND.items():
        m = re.search(rf"\b{re.escape(abbr)}\b", text)
        if m and not any(s in low[: m.start()] for s in spelled):
            out.append(f"'{abbr}' is used before it is spelled out ('{spelled[0]}')")
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(s.split()) > 25:
            out.append(f"a sentence of {len(s.split())} words: split it ('{s[:50]}...')")
    return out


def user_prompt(case: dict) -> str:
    steps = "\n".join(f"- {s}" for s in case.get("steps", [])) or "(none)"
    context = (case.get("context") or "").strip()
    return (f"Title: {case.get('title', '')}\nStatus: {case.get('status', 'Auto')}\n"
            f"Precondition: {case.get('precondition', '')}\nSteps:\n{steps}\n"
            f"Expected result: {case.get('expectedResult', '')}"
            + (f"\nWhat was built (background, do not invent beyond it): {context}" if context else ""))


# ---------------------------------------------------------------------------
# The review pass: is every statement of the script supported by the test case?
# ---------------------------------------------------------------------------

REVIEW_PROMPT = """You are a strict fact-checker. You are given a test case of a 311 resident-services application and a spoken walkthrough script written from it. Check the script against the test case, statement by statement.

A statement is a PROBLEM when it:
1. says something the test case (title, precondition, steps, expected result, background) does not say: an invented screen, button, number, name, feature, outcome or detail;
2. contradicts the test case, or reverses who does what or what is allowed or refused;
3. is stronger than the expected result (claims it works, is verified or is complete when the case does not);
4. reads code or developer language aloud (a file, component, role key, field name, command), or leaves out a phone instruction that the precondition gives ("On a phone, ...");
5. for a case with status Gap, does not say plainly that the part is still open and not yet verified.

Do NOT flag wording, style or things the script leaves out (a shorter script is fine).

Answer with JSON only:
{"verdict": "ok" or "fixed", "issues": ["each problem, quoting the words of the script", ...], "script": "..."}
If there is no problem: verdict "ok", issues [], script "".
If there are problems: verdict "fixed", list them, and in "script" give the corrected script: the original with ONLY the problem statements removed or corrected, everything else unchanged, still one plain paragraph in the same style (second person, present tense, sentences of at most 20 words, no IDs, paths or code)."""

_STOP = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "it", "is", "are", "this", "that", "if", "then",
         "open", "look", "check", "notice", "select", "try", "find", "use", "press", "verify", "confirm", "see", "watch"}


def grounding(text: str, case: dict) -> list[str]:
    """Numbers and mid-sentence capitalized words of the script that the test case never mentions (cheap checks, no model)."""
    source = " ".join([case.get("title", ""), case.get("precondition", ""), " ".join(case.get("steps", [])),
                       case.get("expectedResult", ""), case.get("context", "")]).lower()
    flags = []
    for n in re.findall(r"\b\d+(?:\.\d+)?\b", text):
        if n not in source and n not in {"311", "911"}:
            flags.append(f"number '{n}' is not in the test case")
    for m in re.finditer(r"(?<=[a-z,;:] )([A-Z][a-zA-Z]{3,})\b", text):
        w = m.group(1)
        if w.lower() not in source and w.lower() not in _STOP:
            flags.append(f"'{w}' is not in the test case")
    return flags[:6]


def review_prompt(case: dict, text: str) -> str:
    return user_prompt(case) + "\n\nSCRIPT TO CHECK:\n" + text


# ---------------------------------------------------------------------------
# Rewriting the segments of a narration that is timed to a screen recording (POST /rewrite)
# ---------------------------------------------------------------------------

REWRITE_PROMPT = """You rewrite the segments of a narration for a screen recording of one test case of a 311 resident-services application (City of Loveland). The narration is a list of segments. Each segment is spoken while ONE thing is on screen: the title card (role "card"), one clip of the recording (role "clip", with what that clip shows), or the last frame (role "close"). The segments are timed to those pictures, so they must stay separate.

For each segment you get its role, the primitive text (a plain draft that mostly repeats the name of the test), what the clip shows, and MAX_WORDS, the most words that fit the time the picture is on screen.

Rewrite EVERY segment so it is natural, clear and instructional, in the style of the examples: speak to the viewer in the second person and present tense ("Open the queue. Notice the timeline."), turning a statement about what a person does into what the viewer does or sees. Do not just return the primitive text: a primitive that says "A resident searches for a problem." becomes "Search for a problem." or "Watch a resident search for a problem."; one that lists what a page offers becomes "Notice what the page offers: ...". Use short sentences of 8 to 20 words (never more than 25), plain words, roles for people (a resident, a 311 agent, a supervisor, an administrator).
- The segment for a clip says what the viewer sees and does in THAT clip, and nothing from another clip. Use the test case only to understand it; do not add things the clip does not show or the case does not say.
- The card segment is the INTRODUCTION: what this is, who does it and what it is for, in two short sentences, using only what the test case says (it may be richer than the primitive: it is the one place to give the viewer the context).
- The close segment is the RESULT: what the case proves, in one or two short sentences, with a short clause on what it means for the user when the test case says so; never stronger than the expected result.
- NEVER exceed MAX_WORDS of a segment. A short segment stays short. Keep each segment's meaning; do not move content between segments; do not add or drop segments.
- NEVER put IDs, task numbers, requirement codes, case numbers, paths, routes, URLs, code, file names or developer setup in the text. Spell out an abbreviation before using it (service level agreement (SLA), geographic information system (GIS), text message for SMS, user interface for UI, and so on; 311 and 911 are fine).

Answer with JSON only: {"segments": [{"index": 0, "text": "..."}, ...]} with one entry per input segment, in order."""

REWRITE_EXAMPLE_IN = """Test case: Split-view queue (a 311 agent, on the staff console). Expected result: the agent works a whole queue without leaving the page.
Segments:
0 role=card MAX_WORDS=26 primitive: "Split-view queue. Here we follow an agent."
1 role=clip MAX_WORDS=14 primitive: "The queue lists the cases that need action." shows: "the queue lists the cases that need action"
2 role=clip MAX_WORDS=16 primitive: "An agent opens a case from the queue." shows: "an agent opens a case from the queue"
3 role=close MAX_WORDS=24 primitive: "The result: an agent finds the cases that need action and opens one with a click." """
REWRITE_EXAMPLE_OUT = json.dumps({"segments": [
    {"index": 0, "text": "This is the split-view queue. Here, a 311 agent works through the cases that need action."},
    {"index": 1, "text": "Notice that the queue lists the cases that need action."},
    {"index": 2, "text": "Open a case from the queue."},
    {"index": 3, "text": "The result: an agent finds the cases that need action and opens one with a click."}]})


def segment_problems(texts: list[str], max_words: list[int]) -> list[str]:
    """What breaks the rules in a list of segment texts (segment numbers in the messages; empty: all pass)."""
    out: list[str] = []
    for i, (t, m) in enumerate(zip(texts, max_words)):
        n = len(t.split())
        if n < 3:
            out.append(f"segment {i}: only {n} words, write a real sentence")
        if n > m:
            out.append(f"segment {i}: {n} words but MAX_WORDS is {m}: shorten it")
        for rx, what in FORBIDDEN:
            for mt in rx.finditer(t):
                out.append(f"segment {i}: contains {what}: '{mt.group(0)}'")
        for w in FORBIDDEN_WORDS:
            if re.search(rf"\b{re.escape(w)}\b", t):
                out.append(f"segment {i}: contains the technical word '{w}'")
        for s in re.split(r"(?<=[.!?])\s+", t):
            if len(s.split()) > 25:
                out.append(f"segment {i}: a sentence of {len(s.split())} words: split it")
    joined = " ".join(texts)
    low = joined.lower()
    for abbr, spelled in EXPAND.items():
        m = re.search(rf"\b{re.escape(abbr)}\b", joined)
        if m and not any(s in low[: m.start()] for s in spelled):
            out.append(f"'{abbr}' is used before it is spelled out ('{spelled[0]}')")
    return out


def rewrite_prompt(case: dict, segments: list[dict]) -> str:
    lines = []
    for i, s in enumerate(segments):
        role = "card" if s["for"] == "card" else "close" if s["for"] == "close" else "clip"
        shows = f' shows: "{s.get("shows", "")}"' if role == "clip" and s.get("shows") else ""
        lines.append(f'{i} role={role} MAX_WORDS={s["max_words"]} primitive: "{s["text"]}"{shows}')
    return (f"Test case: {case.get('title', '')} ({case.get('precondition', '')}). Status: {case.get('status', 'Auto')}. "
            f"Expected result: {case.get('expectedResult', '')}\nSteps: " + "; ".join(case.get("steps", []))[:700]
            + "\nSegments:\n" + "\n".join(lines))
