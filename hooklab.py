#!/usr/bin/env python3
"""hook-lab: a transparent checklist for article hooks (title, teaser, cover, ending).

The checks come from a study of X Articles posted Nov 28 to Dec 12, 2026
(651 Article posts collected by a read-only scan, 42 studied closely, 41 covers
reviewed), plus a few house rules that are labelled as such. It is a checklist,
not a predictor: passing every check will not make a post go viral, and good
posts often skip checks on purpose.

Usage:
  python hooklab.py title "How I got 500K impressions on X in 5 weeks"
  python hooklab.py teaser examples/teaser.txt      (use - to read stdin)
  python hooklab.py cover "651 scanned. 42 studied. 7 habits." --title "..."
  python hooklab.py ending examples/ending.md
  python hooklab.py templates

Options for the four checks: --explain (show why each check exists),
--json (machine-readable output), --min N (exit 1 if fewer than N checks pass).

Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

__version__ = "1.0.0"

# --------------------------------------------------------------------------
# Data from the study (Nov 28 - Dec 12, 2026). Edit freely; nothing is hidden.
# --------------------------------------------------------------------------

STUDY = {
    "window": "Nov 28 - Dec 12, 2026",
    "articles_collected": 651,
    "studied_closely": 42,
    "covers_reviewed": 41,
    "metrics": "public post metrics read on Dec 12, 2026",
}

# The 12 reusable title templates. "pattern" is the regex hook-lab uses to say
# "your title already looks like this one". It runs on a lowercased title with
# curly quotes straightened.
TITLE_TEMPLATES = [
    {
        "id": 1,
        "template": "how i got [exact metric] in [N] weeks (with my real numbers)",
        "based_on": ["@TonyChanBuilds", "@miguelrodrov"],
        "pattern": r"\bhow i (?:got|went|grew|reached|hit|made|earned)\b.*\d",
    },
    {
        "id": 2,
        "template": "i started as [old role], now i'm [new role]. here's exactly what i did",
        "based_on": ["@antoniosarosi"],
        "pattern": r"\bi started (?:as|out as)\b.*\bnow\b",
    },
    {
        "id": 3,
        "template": "i read all [N] [posts/jobs/articles]. here's what the [winners] have in common",
        "based_on": ["@0x_meden"],
        "pattern": r"\bi (?:read|studied|analy[sz]ed|scanned|reviewed|measured|tested|pulled|counted)\b.*\d",
    },
    {
        "id": 4,
        "template": "i gave claude code [N] [tickets/tasks]. it shipped [X] and refused [Y]",
        "based_on": ["@0xarcos"],
        "pattern": r"\bi gave\b.*\d",
    },
    {
        "id": 5,
        "template": "[famous thing] ate the world. now [twist]",
        "based_on": ["@awilkinson"],
        "pattern": r"\bate the world\b",
    },
    {
        "id": 6,
        "template": "the [old era] of [field] is ending",
        "based_on": ["@rauchg"],
        "pattern": r"\bera\b.*\b(?:is )?(?:ending|over|ended|dead)\b",
    },
    {
        "id": 7,
        "template": "anatomy of a [system] (the one we actually run at [company])",
        "based_on": ["@akshay_pachaar"],
        "pattern": r"^anatomy of\b",
    },
    {
        "id": 8,
        "template": "[N] [tools/repos] in install order (full setup)",
        "based_on": ["@kuroqnt", "@dromarr"],
        "pattern": r"\d.*\b(?:install order|full setup)\b",
    },
    {
        "id": 9,
        "template": "one [brain/folder/setup] for every ai: [tool], [tool] and [tool] share [thing]",
        "based_on": ["@dromarr", "@timourxyz"],
        "pattern": r"\bone\b[\w\s-]*\bfor every\b|\bevery\b.*\bone (?:shared )?(?:brain|folder|setup|workspace)\b",
    },
    {
        "id": 10,
        "template": "why are [company], [company] and [company] all building [same thing]?",
        "based_on": ["@dvdhsu"],
        "pattern": r"^why (?:are|is|do|does)\b.*\b(?:all|same)\b.*\?$",
    },
    {
        "id": 11,
        "template": "don't become a \"[coined term]\" for your agent",
        "based_on": ["@twistartups"],
        "pattern": r"\bdon'?t (?:become|be)\b",
    },
    {
        "id": 12,
        "template": "how to turn [cheap input] into [expensive output] (steal the prompt)",
        "based_on": ["@titouangillet"],
        "pattern": r"\bhow to turn\b.*\binto\b",
    },
]

# The multi-line teaser template (the post that carries the Article link).
TEASER_TEMPLATE = [
    {"line": 1, "job": "the result in first person, with a number"},
    {"line": 2, "job": "the surprising detail or the tension"},
    {"line": 3, "job": "what's inside (\"i broke it down step by step, with my real numbers\")"},
    {"line": 4, "job": "\U0001F447 + article link"},
]

# When a title matches no template, suggest ones that fit its words.
TEMPLATE_HINTS = [
    ({"claude", "codex", "gemini", "agent", "agents", "cursor", "chatgpt", "ai"}, [4, 9, 8]),
    ({"job", "jobs", "career", "hired", "hiring", "role", "engineer", "developer", "dev"}, [2, 3]),
    ({"followers", "impressions", "payout", "mrr", "revenue", "views", "subscribers", "growth"}, [1]),
    ({"prompt", "image", "images", "video", "photo", "shoot", "design"}, [12]),
    ({"era", "future", "end", "dead", "death", "over"}, [6, 5]),
    ({"company", "companies", "startup", "startups", "founders"}, [10, 7]),
]
DEFAULT_HINTS = [1, 3, 2]

# House rule (not from the study): words that read as filler or hype.
HYPE_WORDS = [
    "revolutionary", "game-changing", "game changer", "game-changer", "unleash",
    "supercharge", "delve", "mind-blowing", "mind blowing", "jaw-dropping",
    "insane", "you won't believe", "ultimate", "groundbreaking", "next-level",
]

NUMBER_WORDS = {
    "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "twenty", "thirty", "forty", "fifty", "hundred",
    "thousand", "million", "billion", "dozen",
}

TIME_UNITS = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|yrs?)"
TIME_COUNT = r"(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|few)"
TIMEFRAME_RE = re.compile(rf"\b{TIME_COUNT}[\s-]*{TIME_UNITS}\b|\bsince (?:19|20)\d\d\b", re.I)
NUMBER_RE = re.compile(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?([kmb])?(?!\w)", re.I)
FIRST_PERSON_RE = re.compile(r"\b(?:i|i'm|i've|i'd|i'll|me|my|mine|we|we're|we've|our|ours)\b", re.I)
URL_RE = re.compile(r"https?://\S+|\b[\w-]+(?:\.[\w-]+)+/\S*|\[link\]", re.I)
BRACKET_RE = re.compile(r"[\(\[]([^\)\]]+)[\)\]]")
DELIVERABLE_WORDS = {
    "full", "guide", "setup", "set-up", "prompt", "prompts", "template", "templates",
    "steal", "links", "code", "repo", "repos", "checklist", "steps", "files", "local",
    "free", "edition", "playbook", "examples", "receipts", "numbers", "data", "cheat",
}
TENSION_WORDS = [
    "but", "only", "not", "no", "never", "refused", "instead", "yet", "without",
    "nobody", "didn't", "wasn't", "isn't", "don't", "surprising", "turns out",
    "actually", "still", "even", "vs", "versus", "while", "except",
]
INSIDE_PHRASES = [
    "broke it down", "break it down", "breakdown", "step by step", "step-by-step",
    "here's", "here is", "inside", "below", "every", "full", "exactly", "what i did",
    "playbook", "guide", "the whole", "all of it", "in order",
]
POINTERS = ["\U0001F447", "↓", "below", "[link]"]
GENERIC_QUESTIONS = {
    "thoughts?", "any thoughts?", "what do you think?", "what are your thoughts?",
    "agree?", "do you agree?", "right?", "any questions?", "make sense?",
}

TITLE_MAX_CHARS = 70        # house rule
COVER_MIN_WORDS = 3         # study checklist: one promise in 3-9 big words
COVER_MAX_WORDS = 9
COVER_MAX_CHIPS = 3         # house rule; the study only says small chips get lost
QUESTION_MAX_WORDS = 25     # house rule: an easy question is a short one
QUOTABLE_MAX_WORDS = 15     # house rule
ENDING_WINDOW = 6           # how many final paragraphs the ending check reads


# --------------------------------------------------------------------------
# Small text helpers
# --------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Lowercase and straighten curly quotes so patterns stay simple."""
    table = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
    return text.translate(table).lower().strip()


def words(text: str) -> list[str]:
    """Words a reader would count: tokens that start with a letter, digit, $ or %."""
    return re.findall(r"[A-Za-z0-9$%][\w$%,.'’+-]*", text)


def numbers_in(text: str) -> list[str]:
    found = [m.group(0) for m in NUMBER_RE.finditer(text)]
    found += [w for w in re.findall(r"[a-z]+", normalize(text)) if w in NUMBER_WORDS]
    return found


def is_exact(token: str) -> bool:
    """True if a number looks measured rather than rounded.

    Exact: has decimals (1,614.68), is under 10 (5 weeks), or has two or more
    significant digits (586, 4,094, 13K). Round: 10, 100, 500K, 1,000.
    Spelled-out numbers count as exact (they are usually small counts).
    """
    m = NUMBER_RE.fullmatch(token.strip())
    if not m:
        return True
    integer, decimals = m.group(1).replace(",", ""), m.group(2)
    if decimals:
        return True
    if int(integer) < 10 and not m.group(3):
        return True
    significant = integer.lstrip("0").rstrip("0")
    return len(significant) >= 2


def hype_found(text: str) -> list[str]:
    t = normalize(text)
    return [w for w in HYPE_WORDS if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", t)]


def strip_markdown(line: str) -> str:
    line = re.sub(r"^\s*(?:#{1,6}\s+|>\s*|[-*+]\s+|\d+\.\s+)", "", line)
    line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)            # images
    line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)         # links -> text
    return line.replace("**", "").replace("__", "").strip().strip("*_").strip()


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

@dataclass
class Check:
    key: str
    label: str
    status: str            # "pass", "fail", "skip" or "info" (info is not scored)
    detail: str
    why: str
    fix: str = ""


@dataclass
class Report:
    kind: str
    text: str
    checks: list[Check]
    try_templates: list[dict] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c.status == "pass")

    @property
    def scored(self) -> int:
        return sum(1 for c in self.checks if c.status in ("pass", "fail"))

    def suggestions(self) -> list[str]:
        return [c.fix for c in self.checks if c.status == "fail" and c.fix]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "text": self.text,
            "score": {"passed": self.passed, "scored": self.scored},
            "checks": [asdict(c) for c in self.checks],
            "suggestions": self.suggestions(),
            "try_templates": self.try_templates,
        }


def _ok(flag: bool) -> str:
    return "pass" if flag else "fail"


def matching_templates(title: str) -> list[int]:
    t = normalize(title)
    return [tpl["id"] for tpl in TITLE_TEMPLATES if re.search(tpl["pattern"], t)]


def suggest_templates(title: str, exclude: list[int], limit: int = 3) -> list[dict]:
    vocab = set(re.findall(r"[a-z]+", normalize(title)))
    ids: list[int] = []
    for keys, hint_ids in TEMPLATE_HINTS:
        if vocab & keys:
            ids += hint_ids
    ids += DEFAULT_HINTS
    picked: list[int] = []
    for i in ids:
        if i not in picked and i not in exclude:
            picked.append(i)
    by_id = {tpl["id"]: tpl for tpl in TITLE_TEMPLATES}
    return [{"id": i, "template": by_id[i]["template"], "based_on": by_id[i]["based_on"]}
            for i in picked[:limit]]


def check_title(title: str) -> Report:
    title = " ".join(title.split())
    t = normalize(title)
    nums = numbers_in(title)
    exact = [n for n in nums if is_exact(n)]
    brackets = [b for b in BRACKET_RE.findall(t)
                if set(re.findall(r"[a-z-]+", b)) & DELIVERABLE_WORDS]
    matched = matching_templates(title)
    hype = hype_found(title)
    n_chars = len(title)

    checks = [
        Check("length", "Length", _ok(n_chars <= TITLE_MAX_CHARS),
              f"{n_chars} chars (aim for {TITLE_MAX_CHARS} or fewer)",
              "House rule: short enough to read at a glance. Put the specifics in the subtitle or teaser.",
              f"Cut it to {TITLE_MAX_CHARS} characters or fewer; move names and details into the subtitle."),
        Check("number", "Has a number", _ok(bool(nums)),
              ", ".join(nums) if nums else "no number",
              "Study: the formulas that worked carried a number (500K in 5 weeks, 586 jobs, $1,614.68).",
              "Add one real number you can screenshot: a count, a result or a timeframe."),
        Check("exact", "Exact number",
              "skip" if not nums else _ok(bool(exact)),
              ("no number to judge" if not nums else
               (f"{exact[0]} reads as measured" if exact else "only round numbers")),
              "Study: exact, odd numbers ($1,614.68, 4,094) read as receipts; round ones look estimated.",
              "If the real figure is 4,094 or $1,614.68, use it instead of a round number."),
        Check("first_person", "First person", _ok(bool(FIRST_PERSON_RE.search(t))),
              "yes" if FIRST_PERSON_RE.search(t) else "no I / my / we",
              "Study: most title formulas that worked were first person (How I got..., I started as..., I read all...).",
              "Try a first-person frame: 'How I ...', 'I read all [N] ...', 'I started as ...'."),
        Check("timeframe", "Timeframe", _ok(bool(TIMEFRAME_RE.search(t))),
              TIMEFRAME_RE.search(t).group(0) if TIMEFRAME_RE.search(t) else "none",
              "Study: growth playbooks paired the result with a short timeframe (in 5 weeks, in 3 weeks).",
              "If time is part of the story, say it: 'in 3 weeks', 'in 30 mins', 'since 2024'."),
        Check("deliverable", "Deliverable", _ok(bool(brackets)),
              f"({brackets[0]})" if brackets else "no bracketed deliverable",
              "Study: a bracket like (Full Setup), (full prompts) or (Steal the prompt) tells readers what they get.",
              "If you hand the reader something, name it in brackets: (Full Guide), (full prompts), (with the code)."),
        Check("template", "Study template", _ok(bool(matched)),
              ("looks like #" + ", #".join(str(i) for i in matched)) if matched else "matches none of the 12",
              "Study: 12 reusable title templates, each based on an Article that did well.",
              "Borrow a template below and fill it only with numbers you can prove."),
        Check("hype", "No hype words", _ok(not hype),
              ("found: " + ", ".join(hype)) if hype else "none found",
              "House rule: hype words read as filler and promise more than the post shows.",
              "Swap the hype word for the concrete result it stands for."),
    ]
    if title.endswith("?"):
        checks.append(Check("question", "Question title", "info", "title is a question",
                            "Study: question titles worked when they named famous companies or things.",
                            ""))
    report = Report("title", title, checks)
    if not matched:
        report.try_templates = suggest_templates(title, matched)
    return report


def check_teaser(text: str) -> Report:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("the teaser is empty")
    no_links = URL_RE.sub(" ", text)
    prose_words = words(no_links)
    first = URL_RE.sub(" ", lines[0])
    second = normalize(URL_RE.sub(" ", lines[1])) if len(lines) > 1 else ""
    rest = " ".join(normalize(URL_RE.sub(" ", ln)) for ln in lines[1:])
    last = lines[-1]
    tension = [w for w in TENSION_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", second)]
    second_has_number = bool(second and numbers_in(second))
    inside = [p for p in INSIDE_PHRASES if p in rest]
    pointer = bool(URL_RE.search(last)) or any(p in normalize(last) for p in POINTERS)
    hype = hype_found(text)

    checks = [
        Check("not_link_only", "Not link-only", _ok(len(prose_words) >= 3),
              f"{len(prose_words)} words besides the link",
              "Study: link-only teasers had a median of 4.9 bookmarks per 1K impressions, "
              "multi-line hooks 9.8 (small sample; big accounts got away with bare links).",
              "Write the hook. A bare link works mostly for accounts that are already big."),
        Check("multi_line", "Multi-line", _ok(len(lines) >= 3),
              f"{len(lines)} non-empty lines (aim for 3 or more)",
              "Study: multi-line hooks (result, tension, what's inside, link) saved best.",
              "Use the 4-line teaser template: result, tension, what's inside, link."),
        Check("line1_number", "Line 1 number", _ok(bool(numbers_in(first))),
              ", ".join(numbers_in(first)) or "no number in line 1",
              "Teaser template, line 1: the result, with a number.",
              "Open with the result and its number: '651 X Articles, 2 weeks, 7 habits.'"),
        Check("line1_first_person", "Line 1 first person", _ok(bool(FIRST_PERSON_RE.search(normalize(first)))),
              "yes" if FIRST_PERSON_RE.search(normalize(first)) else "no I / my / we in line 1",
              "Teaser template, line 1: the result in first person.",
              "Say it as yourself: 'I ...' or 'my ...'."),
        Check("tension", "Line 2 tension",
              _ok(bool(tension) or second_has_number) if len(lines) > 1 else "fail",
              ("twist word: " + ", ".join(tension)) if tension else
              ("second number" if second_has_number else "no twist word or second number in line 2"),
              "Teaser template, line 2: the surprising detail or the tension.",
              "Give line 2 a twist: the surprising number, or 'but', 'only', 'refused', 'without'."),
        Check("inside", "Says what's inside", _ok(bool(inside)),
              ("found: " + ", ".join(inside[:3])) if inside else "no 'what's inside' line",
              "Teaser template, line 3: what the reader gets ('I broke it down step by step').",
              "Add a line that names the payoff: 'I broke it down step by step, with my real numbers.'"),
        Check("pointer", "Ends with a pointer", _ok(pointer),
              "yes" if pointer else "last line has no link, \U0001F447 or 'below'",
              "Teaser template, line 4: point at the Article card.",
              "End with \U0001F447 and the Article link on the last line."),
        Check("hype", "No hype words", _ok(not hype),
              ("found: " + ", ".join(hype)) if hype else "none found",
              "House rule: hype words read as filler.",
              "Swap the hype word for the number it stands for."),
    ]
    return Report("teaser", text.strip(), checks)


def check_cover(text: str, title: str | None = None, chips: int = 0, face: bool = False) -> Report:
    big = words(text)
    nums = numbers_in(text)
    hype = hype_found(text)

    if title:
        cover_set = set(re.findall(r"[a-z0-9]+", normalize(text)))
        title_set = set(re.findall(r"[a-z0-9]+", normalize(title)))
        overlap = len(cover_set & title_set) / len(cover_set) if cover_set else 1.0
        adds = overlap < 0.8
        adds_check = Check("adds_to_title", "Adds to the title", _ok(adds),
                           f"{round(overlap * 100)}% of cover words are in the title",
                           "Study: the best covers add what the title doesn't (the opinion, the number, "
                           "the receipt); 17 of 41 covers just repeated the title.",
                           "Put something on the cover the title doesn't say: the number, the opinion or the proof.")
    else:
        adds_check = Check("adds_to_title", "Adds to the title", "skip", "pass --title to check",
                           "Study: the best covers add what the title doesn't.", "")

    checks = [
        Check("big_words", "3-9 big words", _ok(COVER_MIN_WORDS <= len(big) <= COVER_MAX_WORDS),
              f"{len(big)} words",
              "Study: one promise in 3-9 big words stays readable at feed size; "
              "text covers had a median of 6 headline words.",
              ("Cut the big text to 9 words or fewer; move the rest into the Article."
               if len(big) > COVER_MAX_WORDS else "Say the promise in at least 3 big words.")),
        Check("number", "Has a number", _ok(bool(nums)),
              ", ".join(nums) if nums else "no number",
              "Study: 22 of 41 covers showed at least one number; bold numbers survive feed size.",
              "Show one real number you can prove (a count, a result, a timeframe)."),
        adds_check,
        Check("chips", "Few small labels", _ok(chips <= COVER_MAX_CHIPS),
              f"{chips} small labels (house limit {COVER_MAX_CHIPS})",
              "Study: small chips and labels are lost at feed size. The limit of 3 is a house rule.",
              "Drop small chips and labels; they only help after the click."),
        Check("face_number", "Face + number",
              ("pass" if nums else "fail") if face else "skip",
              ("face with a number" if nums else "face without a number") if face else "no face (--face to check)",
              "Study checklist: if you use your face, pair it with the number.",
              "A face alone promises nothing. Put the number next to it."),
        Check("hype", "No hype words", _ok(not hype),
              ("found: " + ", ".join(hype)) if hype else "none found",
              "House rule: hype words read as filler.",
              "Swap the hype word for the number it stands for."),
    ]
    return Report("cover", " ".join(text.split()), checks)


def check_ending(text: str) -> Report:
    paragraphs = [strip_markdown(p) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p and not re.fullmatch(r"[-*_\s]{3,}", p)]
    tail = paragraphs[-ENDING_WINDOW:]
    questions = [s for p in tail for s in sentences(p) if s.endswith("?")]
    question = questions[-1] if questions else ""
    q_words = len(words(question))
    generic = normalize(question) in GENERIC_QUESTIONS
    flat = [s for p in tail for s in sentences(p)]
    upto = max((i for i, s in enumerate(flat) if s == question), default=len(flat)) if question else len(flat)
    prior = [s for s in flat[:upto] if not s.endswith("?")]
    closing = prior[-1] if prior else ""
    closing_words = len(words(closing))

    checks = [
        Check("question", "Asks a question", _ok(bool(question)),
              f'"{question}"' if question else f"no question in the last {ENDING_WINDOW} paragraphs",
              "Study: playbooks that ended with a specific, easy question pulled the most replies.",
              "End with one specific question readers can answer in a line."),
        Check("specific", "Specific question",
              "skip" if not question else _ok(q_words <= QUESTION_MAX_WORDS and not generic),
              ("no question" if not question else
               ("generic question" if generic else f"{q_words} words (house limit {QUESTION_MAX_WORDS})")),
              "House rule: 'Thoughts?' gets silence; 'Which would you hand your keys to first?' gets answers.",
              "Ask about one concrete choice or number, in under 25 words."),
        Check("quotable", "Quotable line", _ok(3 <= closing_words <= QUOTABLE_MAX_WORDS),
              (f'"{closing}" ({closing_words} words)' if closing else "no closing line before the question"),
              "Study: essays that pulled the most bookmarks ended on a line worth quoting.",
              f"Before the question, land one line of {QUOTABLE_MAX_WORDS} words or fewer that sums up the post."),
    ]
    return Report("ending", "\n\n".join(tail), checks)


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

MARKS = {"pass": "[+]", "fail": "[-]", "skip": "[ ]", "info": "[i]"}


def render(report: Report, explain: bool = False) -> str:
    out = [f"hook-lab {report.kind}"]
    shown = report.text if len(report.text) <= 300 else report.text[:297] + "..."
    out += ["  " + ln for ln in shown.splitlines() if ln.strip()] or ["  (empty)"]
    out.append("")
    width = max(len(c.label) for c in report.checks)
    for c in report.checks:
        out.append(f"  {MARKS[c.status]} {c.label:<{width}}  {c.detail}")
        if explain:
            out.append(f"      why: {c.why}")
    out.append("")
    out.append(f"Score: {report.passed}/{report.scored} checks passed. A checklist, not a predictor.")
    tips = report.suggestions()
    if tips:
        out.append("")
        out.append("Suggestions:")
        out += [f"  - {tip}" for tip in tips]
    if report.try_templates:
        out.append("")
        out.append("Try a template:")
        out += [f"  #{t['id']:<2} {t['template']}" for t in report.try_templates]
    return "\n".join(out)


def render_templates() -> str:
    out = ["Title templates (fill the brackets only with numbers you can screenshot):", ""]
    for t in TITLE_TEMPLATES:
        out.append(f"  #{t['id']:<2} {t['template']}")
        out.append(f"      based on {', '.join(t['based_on'])}")
    out += ["", "Teaser template (multi-line):", ""]
    out += [f"  line {t['line']}: {t['job']}" for t in TEASER_TEMPLATE]
    out += ["", f"Source: a study of X Articles, {STUDY['window']} "
                f"({STUDY['articles_collected']} collected, {STUDY['studied_closely']} studied closely)."]
    return "\n".join(out)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def read_source(source: str) -> str:
    if source == "-":
        return sys.stdin.read()
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"file not found: {source} (use - to read from stdin)")
    return path.read_text(encoding="utf-8-sig")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hooklab",
        description="Check a title, teaser, cover or ending against patterns from a study of "
                    "viral X Articles. A checklist, not a predictor.")
    parser.add_argument("--version", action="version", version=f"hook-lab {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--explain", action="store_true", help="show why each check exists")
        p.add_argument("--json", action="store_true", help="print JSON instead of a scorecard")
        p.add_argument("--min", type=int, default=0, metavar="N",
                       help="exit with status 1 if fewer than N checks pass")

    p = sub.add_parser("title", help="check a title")
    p.add_argument("text", help="the title, in quotes")
    common(p)

    p = sub.add_parser("teaser", help="check a teaser post read from a file (- for stdin)")
    p.add_argument("source", help="path to a text file, or - for stdin")
    common(p)

    p = sub.add_parser("cover", help="check the big words planned for a cover")
    p.add_argument("text", help="the big words on the cover, in quotes")
    p.add_argument("--title", help="the post title, to check the cover adds something new")
    p.add_argument("--chips", type=int, default=0, metavar="N", help="number of small labels/chips planned")
    p.add_argument("--face", action="store_true", help="the cover shows a face")
    common(p)

    p = sub.add_parser("ending", help="check the last paragraphs of a post read from a file (- for stdin)")
    p.add_argument("source", help="path to a Markdown or text file, or - for stdin")
    common(p)

    p = sub.add_parser("templates", help="print the 12 title templates and the teaser template")
    p.add_argument("--json", action="store_true", help="print JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)

    if args.command == "templates":
        if args.json:
            print(json.dumps({"study": STUDY, "title_templates": TITLE_TEMPLATES,
                              "teaser_template": TEASER_TEMPLATE}, indent=2, ensure_ascii=False))
        else:
            print(render_templates())
        return 0

    try:
        if args.command == "title":
            if not args.text.strip():
                raise ValueError("the title is empty")
            report = check_title(args.text)
        elif args.command == "teaser":
            report = check_teaser(read_source(args.source))
        elif args.command == "cover":
            if not args.text.strip():
                raise ValueError("the cover text is empty")
            report = check_cover(args.text, title=args.title, chips=args.chips, face=args.face)
        else:
            report = check_ending(read_source(args.source))
    except (ValueError, FileNotFoundError) as err:
        print(f"hooklab: error: {err}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(render(report, explain=args.explain))
    return 1 if report.passed < args.min else 0


if __name__ == "__main__":
    sys.exit(main())
