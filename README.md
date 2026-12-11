![Momo the red panda feeds a title into a small lab machine that prints a receipt-shaped scorecard](docs/images/hero.jpg)

# hook-lab

**Check your title, teaser, cover and ending against what the viral X Articles had in common. A checklist, not a predictor.**

hook-lab is one Python file with zero dependencies. You give it a title, a teaser post, the big words you plan to put on a cover, or the end of your draft. It prints a scorecard, tells you which checks failed and why, and suggests a concrete fix or a title template to borrow.

The patterns come from a study of X Articles posted between **Nov 28 and Dec 12, 2026**: a read-only scan collected 651 Article posts, 42 of them were studied closely (text, numbers, teaser, structure) and 41 covers were reviewed. A few extra rules are labelled **house rule**: they are my own taste, not something the data showed.

It accompanies the Medium post *"The Viral X Articles Shared 7 Habits. Here Are the Receipts."* by Souradip Pal.

## Quick start

You need Python 3.10 or newer. Nothing to install.

```bash
git clone https://github.com/Souradip121/hook-lab
cd hook-lab
python hooklab.py title "The Viral X Articles Shared 7 Habits. Here Are the Receipts."
```

```text
hook-lab title
  The Viral X Articles Shared 7 Habits. Here Are the Receipts.

  [+] Length          60 chars (aim for 70 or fewer)
  [+] Has a number    7
  [+] Exact number    7 reads as measured
  [-] First person    no I / my / we
  [-] Timeframe       none
  [-] Deliverable     no bracketed deliverable
  [-] Study template  matches none of the 12
  [+] No hype words   none found

Score: 4/8 checks passed. A checklist, not a predictor.

Suggestions:
  - Try a first-person frame: 'How I ...', 'I read all [N] ...', 'I started as ...'.
  - If time is part of the story, say it: 'in 3 weeks', 'in 30 mins', 'since 2024'.
  - If you hand the reader something, name it in brackets: (Full Guide), (full prompts), (with the code).
  - Borrow a template below and fill it only with numbers you can prove.

Try a template:
  #1  how i got [exact metric] in [N] weeks (with my real numbers)
  #3  i read all [N] [posts/jobs/articles]. here's what the [winners] have in common
  #2  i started as [old role], now i'm [new role]. here's exactly what i did
```

That's my own post's title. It scores 4 of 8, and I kept it: the first-person template would have meant claiming I read all 651 Articles, and I didn't. That's how to use this tool. Read the failures, then decide.

The other commands:

```bash
python hooklab.py teaser examples/teaser.txt          # a teaser post, from a file
python hooklab.py teaser -                            # ...or paste it on stdin
python hooklab.py cover "651 scanned. 42 studied. 7 habits." --title "The Viral X Articles Shared 7 Habits. Here Are the Receipts."
python hooklab.py ending examples/ending.md           # the last paragraphs of a draft
python hooklab.py templates                           # the 12 title templates + teaser template
```

On Windows, use `python` or `py` in PowerShell or Git Bash. The scorecard marks are plain ASCII (`[+]`, `[-]`), so they show up in any terminal.

### Options

| Option | Works with | What it does |
| --- | --- | --- |
| `--explain` | title, teaser, cover, ending | prints the reason (and source) under each check |
| `--json` | all commands | machine-readable output |
| `--min N` | title, teaser, cover, ending | exit with status 1 if fewer than N checks pass (for scripts and CI) |
| `--title "..."` | cover | checks that the cover adds something the title doesn't say |
| `--chips N` | cover | how many small labels/chips you plan to add |
| `--face` | cover | the cover shows a face |

Exit codes: `0` ok, `1` below `--min`, `2` bad input (empty text, missing file).

## Every check, in plain words

Marks: `[+]` pass, `[-]` fail, `[ ]` skipped (not enough input to judge), `[i]` info only (not scored).

### `title`

| Check | Passes when | Why |
| --- | --- | --- |
| Length | 70 characters or fewer | House rule. Short enough to read at a glance; specifics go in the subtitle or teaser. |
| Has a number | a digit, or a number word from two upward ("one" is ignored, it's too common) | Study: the title formulas that worked carried a number (500K in 5 weeks, 586 jobs, $1,614.68). |
| Exact number | at least one number looks measured: decimals, under 10, or two or more significant digits (586, 4,094, 13K). 100, 500K and 1,000 count as round. Skipped if there is no number. | Study: exact, odd numbers read as receipts. |
| First person | I, I'm, me, my, we, our... | Study: most formulas that worked were first person (How I got..., I started as..., I read all...). |
| Timeframe | a count plus a time unit (5 weeks, 30 mins, two days) or "since 2024" | Study: growth playbooks paired the result with a short timeframe. |
| Deliverable | a bracket that names something you hand over: (Full Setup), (full prompts), (Steal the prompt) | Study: bracketed deliverables tell readers exactly what they get. |
| Study template | the title matches one of the 12 templates' patterns | Study: each template is based on an Article that did well. |
| No hype words | none of: revolutionary, game-changing, unleash, supercharge, delve, ultimate, insane... | House rule. |
| Question title | (info) the title ends with "?" | Study: question titles worked when they named famous companies. |

If no template matches, hook-lab suggests up to three, picked from words in your title (agents and AI tools, careers, growth metrics, prompts and images, eras, companies) or #1, #3, #2 by default.

### `teaser`

The teaser is the post that carries the Article link. The template from the study:

```text
line 1: the result in first person, with a number
line 2: the surprising detail or the tension
line 3: what's inside ("i broke it down step by step, with my real numbers")
line 4: 👇 + article link
```

| Check | Passes when |
| --- | --- |
| Not link-only | at least 3 words besides the link |
| Multi-line | 3 or more non-empty lines |
| Line 1 number | the first line has a number |
| Line 1 first person | the first line has I / my / we |
| Line 2 tension | line 2 has a twist word (but, only, not, no, refused, without, instead...) or a number |
| Says what's inside | a later line names the payoff (broke it down, step by step, here's, inside, every, full, playbook...) |
| Ends with a pointer | the last line has a link, `[link]`, 👇, ↓ or "below" |
| No hype words | house rule |

Why: among the organic Articles studied, multi-line hook teasers had a median of 9.8 bookmarks per 1,000 impressions, against 4.9 for link-only posts. Median impressions were *not* higher (30,787 vs 40,583), and link-only posts that went big came from large accounts. Small sample, so treat it as a hint.

### `cover`

Give it the big words you plan to put on the cover, not the small print.

| Check | Passes when | Why |
| --- | --- | --- |
| 3-9 big words | 3 to 9 words | Study: one promise in 3 to 9 big words stays readable at feed size; text covers had a median of 6. |
| Has a number | at least one number | Study: 22 of 41 covers showed a number. |
| Adds to the title | under 80% of the cover's words also appear in `--title` (skipped without `--title`) | Study: the best covers add the opinion, the number or the receipt; 17 of 41 just repeated the title. |
| Few small labels | `--chips` is 3 or fewer | Study: small chips get lost at feed size. The limit of 3 is a house rule. |
| Face + number | with `--face`, the cover also has a number (skipped otherwise) | Study checklist: if you use your face, pair it with the number. |
| No hype words | house rule | |

### `ending`

Reads the last 6 paragraphs of a Markdown or text file (horizontal rules and image lines are ignored).

| Check | Passes when | Why |
| --- | --- | --- |
| Asks a question | one of those paragraphs has a question | Study: the playbooks with the most replies ended with a specific, easy question. |
| Specific question | the last question is 25 words or fewer and isn't "Thoughts?" or "What do you think?" | House rule. |
| Quotable line | the sentence right before that question has 3 to 15 words | Study: the essays with the most bookmarks ended on a line worth quoting. |

## The 12 title templates

Fill the brackets only with numbers you can screenshot. Run `python hooklab.py templates --json` to get them as data.

1. how i got [exact metric] in [N] weeks (with my real numbers). Based on @TonyChanBuilds, @miguelrodrov
2. i started as [old role], now i'm [new role]. here's exactly what i did. Based on @antoniosarosi
3. i read all [N] [posts/jobs/articles]. here's what the [winners] have in common. Based on @0x_meden
4. i gave claude code [N] [tickets/tasks]. it shipped [X] and refused [Y]. Based on @0xarcos
5. [famous thing] ate the world. now [twist]. Based on @awilkinson
6. the [old era] of [field] is ending. Based on @rauchg
7. anatomy of a [system] (the one we actually run at [company]). Based on @akshay_pachaar
8. [N] [tools/repos] in install order (full setup). Based on @kuroqnt, @dromarr
9. one [brain/folder/setup] for every ai: [tool], [tool] and [tool] share [thing]. Based on @dromarr, @timourxyz
10. why are [company], [company] and [company] all building [same thing]? Based on @dvdhsu
11. don't become a "[coined term]" for your agent. Based on @twistartups
12. how to turn [cheap input] into [expensive output] (steal the prompt). Based on @titouangillet

All of the data (templates, word lists, limits) sits at the top of `hooklab.py`. Change it to fit your own taste.

## What it does and doesn't do

It does:

- run fast, offline, on Windows, macOS and Linux, with the Python standard library only;
- explain every check, so you can disagree with it;
- point you at a fix or a template.

It doesn't:

- predict reach. The biggest Article in the study (4,238,001 impressions) scores 3 of 7 on the title check. Big accounts and big essays break these rules on purpose;
- read the whole post, judge the writing, or look at images;
- call X, Medium or any API;
- know your audience. These patterns come from two weeks of AI, Claude Code, founder and growth Articles on X.

## Where the numbers come from (and their limits)

- **Sample.** A read-only scan of X searched for posts that carry an X Article in two-day windows from Nov 28 to Dec 12, 2026, and collected 651 unique Article posts (650 inside the window). Search returns at most 25 posts per call and has no engagement filter, so this is a sample, not a complete ranking. Big Articles the queries missed aren't in it.
- **Depth.** 42 English Articles in or next to the AI / developer / founder niche were studied closely. 41 had a cover that could be reviewed (the biggest one has no cover at all).
- **Metrics.** Public post metrics (impressions, likes, bookmarks, reposts, replies) read on Dec 12, 2026. Newer posts were still growing. X doesn't expose Article read-through.
- **Outliers.** Posts with engagement under 0.1% of impressions were flagged as possibly promoted and not used as benchmarks.
- **Interpretation.** "Why it works" is a reading of titles, text and numbers. It is not proof of cause.

## Run the tests

```bash
python -m unittest discover -s tests -v
```

## Credits

The title templates are built on these X Articles. Go read them; they're better than any template.

- @TonyChanBuilds, How I got 500K verified impressions on X in 5 weeks using Grok Bot: https://x.com/TonyChanBuilds/status/2128264581541720419
- @miguelrodrov, How I got into Original Content Rewards on X in 3 weeks using Grok Bot: https://x.com/miguelrodrov/status/2130396410709160195
- @antoniosarosi, I started as a Fullstack PHP dev, now I am a Rust "Compiler Engineer": https://x.com/antoniosarosi/status/2130750449934283006
- @0x_meden, I read all 586 open robot jobs. Here's what it takes to get hired: https://x.com/0x_meden/status/2128442076589113608
- @0xarcos, Queue Engineering: https://x.com/0xarcos/status/2129643026964246672
- @awilkinson, Software Ate the World. Now It's Starving to Death.: https://x.com/awilkinson/status/2127434438682542350
- @rauchg, The mainframe era of AI is ending: https://x.com/rauchg/status/2127907745345229302
- @akshay_pachaar, Anatomy of an AI Software Factory: https://x.com/akshay_pachaar/status/2129640314420052121
- @kuroqnt, Claude Code From Zero: https://x.com/kuroqnt/status/2129226942947705106
- @dromarr, One Second Brain for Every AI: https://x.com/dromarr/status/2129242989276832099
- @timourxyz, How to Run Every Frontier AI Off One Shared Brain: https://x.com/timourxyz/status/2130449347229921725
- @dvdhsu, Why are Ramp, Stripe, Sierra, Shopify all building the same product?: https://x.com/dvdhsu/status/2129289040914780379
- @twistartups, Don't become a "meat proxy" for some coding agent: https://x.com/twistartups/status/2127902079679336607
- @titouangillet, How to turn an iPhone take into a $20k founder shoot (Steal the prompt): https://x.com/titouangillet/status/2130282140067660173

Read the story on Medium: https://medium.com/@souradip1000

Made by Souradip Pal ([@Souradip3000](https://x.com/Souradip3000)).

## License

MIT. See [LICENSE](LICENSE).
