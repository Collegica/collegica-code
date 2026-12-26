# A Practical Guide to AI Coding Assistants

Checked 24 December 2026 for #330. Source draft SHA-256
`6ed6677bea84f9497a0ac7ad9ee3c1e3d79cff128cf51beefb947f2ebcaa5a05`.
Reworked 25 December 2026 so that the article teaches: a named audience, an "In short" summary, learning goals, a glossary, a practice page, seven units with an exercise each, and the history after the lessons.

The article retains eight milestones, both comparisons, every URL of the first draft, and the 13 January and 12 December lessons. All 25 prompts and checks are word for word those of the first draft (article blob `aaf68fabb21fce3629d39c8c72d0b0873ee6619e`). The lessons are regrouped by skill. Each keeps its month and item number, and an index lists them in thread order. The first draft's "Collegica practice" notes on the milestones are replaced by links to the units. The report export, sample sizes, budgets and performance targets in the prompts are illustrative. No benchmark results are claimed, and the 25 prompts were not run against an assistant.

## Practice page and its check

`practice-page.html` is the exercise embedded in the article: twelve made-up reports and three exports. Export A ignores the filter and Export B leaves commas and line breaks unquoted, both on purpose. Export C is correct. `check-export.mjs` presses each button in a simulated browser and compares the file with the table. Run on 25 December 2026 with Node.js 22.24.0 and jsdom 31.3.0, against this file and against the article source:

```text
Filter: Open
Export A  FAIL  12 rows in the file, 3 on screen
Export B  FAIL  R-02 has 4 columns, expected 3
Export C  PASS  3 rows match the screen
Export C, every filter: 4 of 4 pass
```

To repeat it, run `npm install jsdom@31.3.0` in an empty folder, then `node <path>/check-export.mjs` from that folder. Add a path to check another copy of the page. The exit status is 0 only when A and B fail and C passes. jsdom does not draw the page or save a file to disk, so the download itself still needs a look in a real browser. When `practice-page.html` changes, copy it into the article again.

## Source checks

All 17 original URLs returned HTTP 200, including three X pages that showed JavaScript notices. We rechecked those posts and three newly pinned posts using GET requests to `https://publish.x.com/oembed` with each status URL as the `url` parameter. All six returned author, date and opening text. Full threads, copy completeness and actual product behaviour remain unverified against the originals. Dates use UTC. The comparison tables interpret the accounts below. They do not establish release dates, current availability or a causal effect on productivity.

On 25 December both Thread Reader copies and the archive were read again through a page-reading tool that returns summaries and short quotes. The one-sentence account in each lesson was checked against them. December item 1 says Claude comes to Cherny "when it needs help", which replaces the first draft's "bringing decisions back". Item 9 says that Claude does most code reviews and pull request approvals at Anthropic. The article reports that and recommends keeping a named person responsible. January item 13 says a feedback loop will "2-3x the quality of the final result", reported as his untested estimate.

| Source | Date and attribution | Evidence and disposition |
|---|---|---|
| [Mastering Claude Code in 30 minutes](https://www.youtube.com/watch?v=6eBSHbLKuN0) | 22 May 2025, Anthropic | Verified title and upload date. Description does not name the presenter. |
| [Aliantom transcript](https://github.com/Aliantom/Research/blob/main/mastering-claude-code-talk/transcript.md) | Reproduction of May talk | Identifies Boris Cherny. Covers repository context, shared configuration, parallel checkouts and Puppeteer tests. Speaker and details unverified against primary recording. Changed “demonstrated” to an attribution. |
| [A conversation on Claude Code](https://www.youtube.com/watch?v=Yf_1w00qIKc) | 4 June 2025, Anthropic | Description identifies Boris Cherny and Alex Albert, internal origins and extended thinking at 16:37. |
| [13:30](https://www.youtube.com/watch?v=Yf_1w00qIKc&t=810s) | Same conversation | Verified workflows chapter. |
| [15:38](https://www.youtube.com/watch?v=Yf_1w00qIKc&t=938s) | Same conversation | Verified planning chapter. |
| [17:35](https://www.youtube.com/watch?v=Yf_1w00qIKc&t=1055s) | Same conversation | Verified Claude.md chapter. |
| [The Secrets of Claude Code From the Engineers Who Built It](https://www.youtube.com/watch?v=IDSAMqip6ms) | 29 October 2025, Every | Corrected video label to distinguish the upload title from the transcript headline. |
| [How to Use Claude Code Like the People Who Built It](https://every.to/podcast/transcript-how-to-use-claude-code-like-the-people-who-built-it) | 29 October 2025, Dan Shipper with Cat Wu and Boris Cherny | Publisher transcript confirms internal adoption, reusable feature planning, planner and review agents, and further agents filtering false positives. |
| [15:49](https://www.youtube.com/watch?v=IDSAMqip6ms&t=949s) | Same interview | Verified feature planning chapter. |
| [21:53](https://www.youtube.com/watch?v=IDSAMqip6ms&t=1313s) | Same interview | Verified subagents chapter. |
| [January original](https://x.com/bcherny/status/2007179832300581177) | 2 January 2026, @bcherny | Opening confirms authorship of Claude Code and a personal setup account. Session counts come from the copy. The timeline heading summarizes the post. |
| [January copy](https://threadreaderapp.com/thread/2007179832300581177.html) | 2 January, @bcherny | Items 1–3 give five terminal sessions plus 5–10 web sessions, phone handoffs and Opus 4.5 with thinking for all work. Corrected the narrower model description. The 10–15 total excludes phones. Items 4–8 cover shared CLAUDE.md, review updates, planning, commands and specialists. Items 9–13 cover formatting, permissions, Slack MCP, BigQuery CLI, Sentry, sandboxed long jobs and verification. |
| [Opus 4.7](https://x.com/bcherny/status/2044847848035156457) | 16 April 2026, @bcherny | Opening verifies model name and tips. The classifier description comes from the archive. |
| [Claude Tag](https://x.com/bcherny/status/2069474681749754272) | 23 June 2026, @bcherny | Opening confirms launch, Slack, proactive collaboration and memory. |
| [Steps of AI Adoption](https://x.com/bcherny/status/2077929379661844559) | 17 July 2026 UTC, @bcherny | Opening names the framework and four steps. July 16 in Toronto. Bottlenecks and guardrails come from the archive. |
| [Cherny archive](https://threadreaderapp.com/user/bcherny) | 16 April, 23 June, 17 July 2026, @bcherny | April excerpt pairs Opus 4.7 long jobs with classifier-based auto mode. June describes Claude Tag in Slack with memory and proactive collaboration. July names Steps of AI Adoption and describes four stages, bottlenecks and guardrails. These excerpts supplement the openings above. |
| [Tag announcement](https://x.com/claudeai/status/2069468693017268244) | 23 June 2026, @claudeai | Opening confirms the Claude Tag introduction, Slack delegation and team choice of channels and tools. |
| [December original](https://x.com/bcherny/status/2135821781680509089) | 23 December 2026, @bcherny | Opening confirms a change in his workflow over the past year. The percentages come from the copy. |
| [December copy](https://threadreaderapp.com/thread/2135821781680509089.html) | 23 December, @bcherny | All 12 numbered entries readable. Items 1–4 report 95% Projects, 5% Tag, subagents and escalation, cloud work with local exceptions, auto mode and end-to-end verification skills. Items 5–9 cover routines, outcomes, MCP, product and design principles, threat models and review automation. Items 10–12 cover optimization, explanations and difficult tasks. Updated the access caveat. |
| [我现在是怎么用 Claude Code 的](https://www.xiaoyuzhoufm.com/episode/6b2cb839281b42920b2b6904) | 声转 Read Aloud, translation of Cherny | Secondary episode notes give 23 December at 19:36 UTC, 24 December in Shanghai. Both dates fit. No independent confirmation from audio. |

## Artwork and release checklist

Original Collegica illustration for this article. Three terminal windows converge on a checked CSV. No third-party artwork, likenesses or external generation. The repository mark supplies the upper-left geometry. On macOS with Arial Bold, run `uv run --with pillow python docs/research/2026-12-24-ai-coding-guide/make_hero.py` from the repository root. CPU drawing at 3548 × 1774, downsampled without cropping to 1774 × 887 and 900 × 450 JPEGs.

- [x] First draft only: Quarto 1.9.38 editorial render with execution disabled. Article Git blob `aaf68fabb21fce3629d39c8c72d0b0873ee6619e`. Orca browser at 390 and 1280 CSS pixels showed 336 × 168 and 1135 × 568 banners with descriptive alt text, two tables, 25 lesson headings and 25 blockquotes. No page overflow. Draft absent from editorial AI listing and search.
- [x] First draft only: targeted default-profile render with execution disabled produced empty article HTML and no hero files in its directory. Draft image metadata commented and research excluded per #325 commit `4c8de97d`.
- [x] Reworked draft: pandoc render inside the published site template, inspected at 390 and 1280 pixels with a print renderer (WeasyPrint). 25 lesson prompts, nine callouts, four tables, no broken in-page links. This is not a browser check.
- [ ] Reworked draft: open the preview in a real browser at phone and desktop widths. Press the three export buttons, download a file, and open the collapsed answers.
- [x] An independent AI review of the release revision checked the account in each lesson, the exercise answers, the links and the check. Its corrections are included.
- [ ] After publication, confirm that the link to this folder in `Collegica/collegica-code` works. It has no target until the export has run.
- [x] Release edits made on 25 December 2026 after the author approved publication: draft status removed, image metadata enabled, and only the #330 export exclusion removed.
- [ ] Check the public export. Inspect the newly listed AI card and article at phone and desktop sizes for lettering, logo, crop and alt text.
- [ ] Follow normal release gates.
