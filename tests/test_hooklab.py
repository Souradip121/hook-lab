"""Tests for hooklab.py. Run from the repo root: python -m unittest discover -s tests -v"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import hooklab as h  # noqa: E402


def status(report, key):
    return next(c.status for c in report.checks if c.key == key)


def run_cli(*argv, stdin_text=None):
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = h.main(list(argv))
    finally:
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


class TemplateDataTests(unittest.TestCase):
    def test_twelve_templates_with_unique_ids(self):
        ids = [t["id"] for t in h.TITLE_TEMPLATES]
        self.assertEqual(ids, list(range(1, 13)))

    def test_every_template_credits_someone(self):
        for t in h.TITLE_TEMPLATES:
            self.assertTrue(t["based_on"], t)
            self.assertTrue(all(name.startswith("@") for name in t["based_on"]))

    def test_teaser_template_has_four_lines(self):
        self.assertEqual([t["line"] for t in h.TEASER_TEMPLATE], [1, 2, 3, 4])

    def test_each_template_matches_the_title_it_came_from(self):
        examples = {
            1: "How I got 500K verified impressions on X in 5 weeks using Grok Bot",
            2: 'I started as a Fullstack PHP dev, now I am a Rust "Compiler Engineer"',
            3: "I read all 586 open robot jobs. Here's what it takes to get hired",
            4: "I gave Claude Code 48 tickets and one prompt",
            5: "Software Ate the World. Now It’s Starving to Death.",
            6: "The mainframe era of AI is ending",
            7: "Anatomy of an AI Software Factory",
            8: "Claude Code From Zero: 10 Free Skills, Plugins and MCPs in Install Order (Full Guide)",
            9: "One Second Brain for Every AI: Give Claude, ChatGPT and Cursor the Same Memory",
            10: "Why are Ramp, Stripe, Sierra, Shopify all building the same product?",
            11: "Don’t become a “meat proxy” for some coding agent",
            12: "How to turn an iPhone take into a $20k founder shoot (Steal the prompt)",
        }
        for template_id, title in examples.items():
            self.assertIn(template_id, h.matching_templates(title), title)

    def test_plain_title_matches_no_template(self):
        self.assertEqual(h.matching_templates("Some thoughts on writing"), [])


class NumberTests(unittest.TestCase):
    def test_finds_digits_and_number_words(self):
        self.assertEqual(h.numbers_in("586 jobs in two weeks"), ["586", "two"])

    def test_one_is_not_counted(self):
        self.assertEqual(h.numbers_in("One Second Brain for Every AI"), [])

    def test_exact_versus_round(self):
        for token in ["586", "4,094", "$1,614.68", "13K", "5", "4.2M", "2026"]:
            self.assertTrue(h.is_exact(token), token)
        for token in ["100", "500K", "1,000", "10", "$20k"]:
            self.assertFalse(h.is_exact(token), token)


class TitleTests(unittest.TestCase):
    def test_strong_growth_title_passes_most_checks(self):
        r = h.check_title("How I got 500K verified impressions on X in 5 weeks using Grok Bot")
        self.assertEqual(status(r, "number"), "pass")
        self.assertEqual(status(r, "first_person"), "pass")
        self.assertEqual(status(r, "timeframe"), "pass")
        self.assertEqual(status(r, "template"), "pass")
        self.assertGreaterEqual(r.passed, 7)

    def test_long_title_fails_length_with_a_fix(self):
        r = h.check_title("A " + "very " * 20 + "long title")
        self.assertEqual(status(r, "length"), "fail")
        self.assertTrue(any("70 characters" in tip for tip in r.suggestions()))

    def test_only_round_numbers_fail_exact(self):
        r = h.check_title("100 GitHub repos that will teach you more than 100 hours of YouTube")
        self.assertEqual(status(r, "exact"), "fail")

    def test_no_number_skips_exact(self):
        r = h.check_title("Anatomy of an AI Software Factory")
        self.assertEqual(status(r, "exact"), "skip")
        self.assertEqual(status(r, "number"), "fail")

    def test_ai_is_not_first_person(self):
        r = h.check_title("Anatomy of an AI Software Factory")
        self.assertEqual(status(r, "first_person"), "fail")

    def test_bracketed_deliverable(self):
        r = h.check_title("One folder for every agent (Full Setup)")
        self.assertEqual(status(r, "deliverable"), "pass")
        r = h.check_title("One folder for every agent (sort of)")
        self.assertEqual(status(r, "deliverable"), "fail")

    def test_hype_words_are_flagged(self):
        r = h.check_title("The Ultimate, Game-Changing Guide to Hooks")
        self.assertEqual(status(r, "hype"), "fail")

    def test_price_per_month_is_not_a_timeframe(self):
        r = h.check_title("Agentic Harness Guide: 7 Layers for $20 a Month")
        self.assertEqual(status(r, "timeframe"), "fail")

    def test_unmatched_title_gets_template_suggestions(self):
        r = h.check_title("Notes on writing better hooks")
        self.assertEqual(status(r, "template"), "fail")
        self.assertEqual([t["id"] for t in r.try_templates], [1, 3, 2])

    def test_suggestions_follow_the_words(self):
        r = h.check_title("Notes on Claude Code agents")
        self.assertEqual(r.try_templates[0]["id"], 4)

    def test_question_title_is_info_only(self):
        r = h.check_title("Why are Ramp, Stripe, Sierra, Shopify all building the same product?")
        self.assertEqual(status(r, "question"), "info")
        self.assertEqual(r.scored, len([c for c in r.checks if c.status in ("pass", "fail")]))


class TeaserTests(unittest.TestCase):
    GOOD = (
        "I scanned 651 X Articles from two weeks. The biggest had 4,238,001 impressions.\n\n"
        "It had no cover image.\n\n"
        "I broke it down step by step, with every number.\n\n"
        "\U0001F447 https://example.com/post\n"
    )

    def test_good_teaser_passes_everything(self):
        r = h.check_teaser(self.GOOD)
        self.assertEqual(r.passed, r.scored, h.render(r))

    def test_link_only_teaser(self):
        r = h.check_teaser("https://example.com/post")
        self.assertEqual(status(r, "not_link_only"), "fail")
        self.assertEqual(status(r, "multi_line"), "fail")

    def test_first_line_needs_number_and_first_person(self):
        r = h.check_teaser("Some thoughts on hooks\n\nbut it is hard\n\nfull guide inside\n\n\U0001F447 [link]")
        self.assertEqual(status(r, "line1_number"), "fail")
        self.assertEqual(status(r, "line1_first_person"), "fail")
        self.assertEqual(status(r, "tension"), "pass")
        self.assertEqual(status(r, "pointer"), "pass")

    def test_url_letters_are_not_first_person(self):
        r = h.check_teaser("Read x.com/i/article now https://x.com/i/article/123")
        self.assertEqual(status(r, "line1_first_person"), "fail")

    def test_empty_teaser_is_an_error(self):
        with self.assertRaises(ValueError):
            h.check_teaser("  \n\n ")


class CoverTests(unittest.TestCase):
    def test_good_cover(self):
        r = h.check_cover("651 scanned. 42 studied. 7 habits.",
                          title="The Viral X Articles Shared 7 Habits. Here Are the Receipts.")
        self.assertEqual(status(r, "big_words"), "pass")
        self.assertEqual(status(r, "number"), "pass")
        self.assertEqual(status(r, "adds_to_title"), "pass")

    def test_too_many_words(self):
        r = h.check_cover("Token, Skill and Autopilot Engineering: How to Build Agent That Gets Cheaper")
        self.assertEqual(status(r, "big_words"), "fail")

    def test_cover_that_repeats_the_title(self):
        title = "How to build a software factory that self-improves"
        r = h.check_cover(title, title=title)
        self.assertEqual(status(r, "adds_to_title"), "fail")

    def test_without_title_the_check_is_skipped(self):
        r = h.check_cover("Build your own factory")
        self.assertEqual(status(r, "adds_to_title"), "skip")

    def test_face_needs_a_number(self):
        self.assertEqual(status(h.check_cover("The full playbook", face=True), "face_number"), "fail")
        self.assertEqual(status(h.check_cover("100→80K, the full playbook", face=True), "face_number"), "pass")

    def test_too_many_chips(self):
        self.assertEqual(status(h.check_cover("One second brain", chips=5), "chips"), "fail")


class EndingTests(unittest.TestCase):
    def test_good_ending(self):
        r = h.check_ending((ROOT / "examples" / "ending.md").read_text(encoding="utf-8"))
        self.assertEqual(r.passed, r.scored, h.render(r))

    def test_generic_question_fails(self):
        r = h.check_ending("Long post body here.\n\nThat is the job now.\n\nThoughts?")
        self.assertEqual(status(r, "question"), "pass")
        self.assertEqual(status(r, "specific"), "fail")

    def test_no_question(self):
        r = h.check_ending("Body.\n\nThe end of the post.\n\nFollow me for more.")
        self.assertEqual(status(r, "question"), "fail")
        self.assertEqual(status(r, "specific"), "skip")

    def test_long_closing_line_is_not_quotable(self):
        long_line = " ".join(["word"] * 30) + "."
        r = h.check_ending(f"Body.\n\n{long_line}\n\nWhich title will you test first?")
        self.assertEqual(status(r, "quotable"), "fail")

    def test_footer_after_rule_is_ignored_for_closing_line(self):
        text = ("The receipts are the hook.\n\nWhich title will you test first?\n\n---\n\n"
                "*Credits and illustrations line.*")
        r = h.check_ending(text)
        self.assertEqual(status(r, "quotable"), "pass")


class CliTests(unittest.TestCase):
    def test_title_scorecard(self):
        code, out, _ = run_cli("title", "I read all 586 open robot jobs. Here's what it takes to get hired")
        self.assertEqual(code, 0)
        self.assertIn("Score:", out)
        self.assertIn("A checklist, not a predictor.", out)
        self.assertIn("[+] Study template", out)

    def test_title_json(self):
        code, out, _ = run_cli("title", "Anatomy of an AI Software Factory", "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["kind"], "title")
        self.assertIn("suggestions", data)

    def test_explain_shows_why(self):
        _, out, _ = run_cli("title", "Anatomy of an AI Software Factory", "--explain")
        self.assertIn("why:", out)

    def test_min_sets_exit_code(self):
        code, _, _ = run_cli("title", "Anatomy of an AI Software Factory", "--min", "8")
        self.assertEqual(code, 1)

    def test_teaser_from_file(self):
        code, out, _ = run_cli("teaser", str(ROOT / "examples" / "teaser.txt"))
        self.assertEqual(code, 0)
        self.assertIn("hook-lab teaser", out)

    def test_teaser_from_stdin(self):
        code, out, _ = run_cli("teaser", "-", stdin_text=TeaserTests.GOOD)
        self.assertEqual(code, 0)
        self.assertIn("8/8", out)

    def test_teaser_with_bom_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.txt"
            path.write_text(TeaserTests.GOOD, encoding="utf-8-sig")
            code, out, _ = run_cli("teaser", str(path))
        self.assertEqual(code, 0)
        self.assertIn("8/8", out)

    def test_missing_file(self):
        code, _, err = run_cli("teaser", "does-not-exist.txt")
        self.assertEqual(code, 2)
        self.assertIn("file not found", err)

    def test_cover_with_title(self):
        code, out, _ = run_cli("cover", "651 scanned. 42 studied. 7 habits.",
                               "--title", "The Viral X Articles Shared 7 Habits. Here Are the Receipts.")
        self.assertEqual(code, 0)
        self.assertIn("[+] Adds to the title", out)

    def test_ending_from_file(self):
        code, out, _ = run_cli("ending", str(ROOT / "examples" / "ending.md"))
        self.assertEqual(code, 0)
        self.assertIn("3/3", out)

    def test_templates_text_and_json(self):
        code, out, _ = run_cli("templates")
        self.assertEqual(code, 0)
        self.assertIn("#12", out)
        self.assertIn("line 4", out)
        code, out, _ = run_cli("templates", "--json")
        data = json.loads(out)
        self.assertEqual(len(data["title_templates"]), 12)
        self.assertEqual(data["study"]["articles_collected"], 651)

    def test_empty_title_is_an_error(self):
        code, _, err = run_cli("title", "   ")
        self.assertEqual(code, 2)
        self.assertIn("empty", err)


if __name__ == "__main__":
    unittest.main()
