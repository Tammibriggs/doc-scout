# DocScout plan

DocScout finds open-source projects that **(a)** serve an API, **(b)** have documentation gaps you can fix, and **(c)** are likely to accept your pull request. Once installed, it runs every day without being started by hand and gives you a short ranked list. Each item lists the exact gaps, links to start from, and warnings about anything that could get the PR rejected. It starts with REST APIs, and other API types plug in as modules.

**Deadline: Monday 19 October 2026**, one week from 12 October. **Target: finish by Thu 15 October** (Fri 16 as a buffer), since M0, M1 and M3 finished early.

**Submission:** the [DEV Hacktoberfest Open Source AI Challenge, Week 2 "Side Hustle"](https://dev.to/devteam/join-the-hacktoberfest-open-source-ai-challenge-side-hustle-2550-in-prizes-across-18-winners-55ba): "Build something with open-weight models or open-source AI that someone would actually pay for", where "the open pieces should be what makes your project work". Due **18 Oct, 11:59 PM PDT (Mon 19 Oct, 07:59 WAT)**. It needs a DEV post (writing quality is weighted most), a demo video or deployed link, and the code. A first user is a bonus. It fits the Gemma category, since DocScout runs Gemma 4 locally. That's why M2 makes Gemma required, not optional.

## 1. Status and timeline

**Build stages (milestones).** Each stage is usable on its own. M3 (daily runs) comes **before** M2 (LLM), so the unattended test can run while M2 is built. Each stage lists what must ship by the deadline and what ships only if there's time.

| Stage | Must ship | If time allows | Dates |
|---|---|---|---|
| **M0. Prove discovery** | ✅ Done (13 Oct). Accuracy check passed, and the local LLM works (section 2) | — | Mon 12 – Tue 13 Oct (morning) |
| **M1. Useful manual report** | ✅ Done on branch `m1-report` (Mon 12 Oct, ahead of schedule): OpenAPI spec gap scorer; endpoint completeness in prose docs; "docs elsewhere / generated, check manually" flag; generated-spec warning; scoring with your languages ranked higher; SQLite (seen, ignored, done); safe Markdown report; `run`, `ignore`, `done`, `score`. ✅ Exit check passed (16 Oct): in the blind grading of comparison round 2, you'd act on 3 of DocScout's 4 picks | ✅ Also done: claim check (open docs PRs, "I'll take this"); CLA, DCO and AI-policy notes; local-setup note | Mon 12 – Tue 13 Oct |
| **M3. Daily runs on Linux** | ✅ Built on branch `m3-daily` (Tue 13 Oct, three days early): `run --if-due`, file lock, offline check and resume, a cursor through the search slices, token, settings and repeated-failure alerts, `schedule install/uninstall/status` for systemd, `status`; **notifications when the day's run starts** ("your computer may be slower for about N minutes", estimated from earlier runs) **and when it finishes** (with the report path), each turned off with `docscout set`. Also: GitHub lists fetched through GraphQL, so a run downloads far less (section 5). ✅ Exit check passed: the unattended test. **Removed 13 Dec 2026** (section 14): DocScout runs when you start it | ✅ Also done: quiet-day rules; "pool running dry" notification | Tue 13 Oct |
| **M2. Gemma required** (branch `m2-llm`, built in a separate worktree) | ✅ First, fewer noisy items (section 9). Then ✅: **Gemma reviews every repo that passes the health checks** (up to `reviews_per_run` a day, most promising first): it decides whether the project really has an API worth documenting, with the 0.8 cap, and writes why it matters plus up to 3 first steps. **Only reviewed repos are reported.** Unreviewed ones are held, not dropped, and reviewed later. A memory check runs before loading the model. `docscout draft owner/repo` writes a first message to the maintainers for a project you've chosen. **Measured on the 58 labels**, with and without Gemma, and with thinking off and on. **Compared with an AI agent given a skill** (section 2), which led to the fixes of 16 Oct. ✅ Merged into `main` on 16 Oct. ⏳ Still to check: you rate at least 7 of 10 of Gemma's first steps as useful (section 18) | | Wed 14 – Fri 16 Oct |
| Unattended test | ✅ Passed. **2 days** from `docscout schedule install`: no manual starts, survives a reboot and going offline. Result: 5 scheduled runs (13–16 Oct), 2 restarts and 1 lost connection, all recovered without manual starts. M2 was built in a separate worktree, so the daily runs kept using the M3 code | | Tue 13 – Thu 15 Oct |
| Polish and wrap-up | ✅ `m1-report`, `m3-daily` and `m2-llm` merged into `main` on 16 Oct (a fast-forward: each branch builds on the one before). From then on, the daily runs use the Gemma version. README, demo report | | Thu 15 Oct (Fri 16 buffer) |
| **Hosted version** (branch `hosted`) | ✅ Built (16 Oct), section 20: a website that shows the picks from the last 7 days, the top 3 free and the rest for $2 a month (Stripe Checkout, test mode); a daily Render cron job running DocScout with Gemma 4 31B on Google's API; MongoDB Atlas for DocScout's memory, the picks and the subscriptions. ✅ Gemma 4 31B measured on the 58 labels: 85% / 90%, against 81% / 81% for `e2b` (section 2). ✅ Deployed (16–17 Oct): the code is public on GitHub, and the daily job runs on Render (on schedule since 17 Oct, 04:15 UTC). ⏳ A test payment on the live site | | Fri 16 – Sat 17 Oct |
| Challenge submission | Demo video; a real docs contribution made with a DocScout pick (the "first user"); the DEV post, written in your own voice | | Fri 16 – Sun 18 Oct |
| **Deadline** | | | **Mon 19 Oct** |
| **M4. Read external docs** | | **After the deadline** | |
| **M5. macOS and Windows support** | The file lock on both, CI on 3 operating systems, `pipx` packaging, a fresh-install test on real machines. The launchd and Task Scheduler setup and notifications were dropped on 13 Dec 2026, with the daily schedule (section 14) | **After the deadline** | |
| **M6. Open picks stay listed, and stay true** | Planned 6 Nov (section 21), after the website's list fell to 9: open picks listed with no age limit; a look for changes at every listed pick every 6 hours (one request per 30 picks; 60 until 15 Nov); the gap measured again when its docs change, health every 7 days; claims per gap, with open PRs measured instead of judged; Gemma checks that each help request asks for the measured work; bounty programs filtered. ✅ Steps 6a–6d built and passed (6–7 Nov), deployed 6 Nov. 6e: ✅ README, public skill and plan (7 Nov); ⏳ 3 days of runs; ⏳ the next 10 new help requests labeled | | After the deadline: steps 6a–6e |
| **M7. A contribution skill and an open API** | Planned and built 16 Nov (section 22): a free, read-only JSON API with every open pick (`/api`), and a skill that helps a writer choose a pick, gather evidence of what the gap costs, and draft an issue proposing the work. ✅ Tried on real picks (16–19 Nov), up to the writer's choice: recommendations made before the evidence step kept falling apart, so on 19 Nov the skill was changed to check the evidence for every candidate before recommending, and to check prospects, the kind of work and each project's own rules (section 22). ✅ Deployed 16 Nov. ✅ Most of the misreads it listed fixed by M8 step 8b (deployed 19 Nov). ✅ Merged with the public skill on 14 Dec into one skill, `find-api-docs-to-contribute`: DocScout's picks first, and a search of GitHub offered when none fits (section 22). ⏳ Try the draft step; evidence in DocScout itself (M8) | | After the deadline |
| **M8. Evidence first** | Planned 19 Nov (section 23), after the skill's trial showed that what makes a pick worth taking is evidence that the current docs cost users something, which the measured gap doesn't predict: DocScout finds the issues that show it, Gemma reads them and code checks them; picks with strong evidence rank first, unless their project has slowed; the card and the API show the evidence, and each real use of the contribution skill is compared with it. Checked on the 310 live picks: 3 searches a pick find all 6 of the trial's evidence issues. ✅ Step 8b built on branch `m8-evidence` and merged into `main` to deploy (19 Nov): projects that have slowed rank lower, the kind of work is a filter, and the trial's misreads are fixed, each checked on its repo. ✅ Step 8c built (19 Nov, branch `m8-evidence`): every listed pick's candidate threads are found and stored at each re-check, not shown yet; the trial's 6 known issues are all kept. ✅ 8b deployed 19 Nov. ✅ Step 8d's agent built as a command, `docscout evidence`, with traces in Sentry (14 Dec, branch `m8-evidence`; section 23). ✅ The fixes the trial's run after called for, and another run (16 Dec, 8d): none of the 20 others got "strong" (2 in the run after, 14 of 19 in the run before), and Ampache got "some", which it's expected to since 17 Dec: the trial's part of the exit check passes. ✅ 8c and the fix to 8b's rule for copied-in specs merged into `main` to deploy (18 Dec). ⏳ Every Gemma call traced in Sentry, and the other calls sped up on their test sets (decision 18); 8d in the look runs, with Sentry on Render; the second test set (8a); then 8e–8f | | After the deadline |

**If the schedule slips:** the "if time allows" items go first, then M2 shrinks to first steps only. M1's must-ship items stay, because without them the tool can't tell you what to fix.

**macOS and Windows are planned, not dropped.** Everything built so far is already plain cross-platform Python:
- user folders come from `platformdirs`;
- the secrets file is created private on Unix, and the permission call is skipped on Windows.

Since 13 Dec 2026 there's no scheduling to port: DocScout runs when you start it (section 14).

**How work is saved:** `main` holds finished work. Each stage gets its own branch (`m1-report`, `m2-llm`, …), merged into `main` when its exit check passes. Since 8 Nov, changes are left uncommitted for you to inspect locally, and committed only when you ask (until then, Claude committed at each key stage); always with tests passing, and never with secrets or local samples.

## 2. M0 results (13 October)

**Accuracy on 58 hand-labeled repos.** The labels are in `tests/fixtures/labeled_repos.csv`, and `docscout eval tests/fixtures/labeled_repos.csv --reclassify` repeats this check whenever the classifier changes, with the repo data cached after the first run.

| | Precision | Recall |
|---|---|---|
| When sampled | 71% | 71% |
| After the fixes below | **76%** | **90%** |

| Source | Precision now |
|---|---|
| awesome_selfhosted | 68% |
| help_requested | 77% |
| repo_search | 100% |

All three sources are above 50%, so all stay on.

**What changed:**
- **The spam rule** (more than 15 topics counted as spam only on new repos; spam re-checked after fetching full details). This recovered 7 real API apps that had been labeled spam.
- **"specification" is no longer a tool word.**
- **A repo counts as an API project from 0.6 confidence, not 0.5.** At 0.5 it was 69% precision and 94% recall.
- **Rejected: requiring explicit API evidence.** It reached 72% precision but only 68% recall, because real API apps like 2FAuth and Squidex never mention their API in their description or README.

**Remaining false positives** are apps without an API that look like apps with one (memories, sish, django-wiki, Zero-K). Telling them apart needs the README read, which is the LLM's second-opinion job in M2. Until M2, repos between 0.4 and 0.6 aren't reported.

**LLM benchmark** (`gemma4:e2b`, other apps closed):
- 44.8 s per review on average; the first took 51.2 s because it includes loading the model;
- all 3 sample answers correct, each with 3 first steps;
- lowest free memory 1.2 GB.

**Decision:**
- **Use the local model.** About 13 reviews fit in the 10-minute daily budget (600 s ÷ 44.8 s).
- **Add a memory check before loading the model**, because a daily run on a laptop with other apps open (1.6 GB free on 12 Oct) would otherwise swap. That check is part of M2.

**M2 label check (14 Oct)**: `gemma4:e2b` reviewed the 50 labeled repos with code confidence of at least 0.4. In this check Gemma saw only the README excerpt, description, topics and issue titles.

| | Precision | Recall | Reported | Time per review |
|---|---|---|---|---|
| Code only | 76% | 90% | 37 | |
| Gemma, first rule, thinking off | 80% | **52%** | 20 | 51.1 s |
| Gemma, first rule, thinking for borderline repos | 76% | 52% | 21 | 133.3 s |
| **Gemma, new rule (same cached reviews)** | **81%** | **81%** | 31 | 51.1 s |
| Gemma, prompt v3 + new rule (re-measured) | 74% | 81% | 34 | 61.5 s |
| **Gemma 4 31B on Google's API, prompt v2 + new rule (16 Oct)** | **85%** | **90%** | 33 | 85.6 s, including waits for a busy free tier |

**Gemma 4 31B (16 Oct), the hosted version's model:**
- **Fewer mistakes:** about 8, against 12 for code alone and for `e2b`. It keeps code's recall (90%) and raises precision to 85%. For comparison, Claude Opus with the skill made 5.
- **What it got right:** it rejected stackrender, django-wiki, Zero-K, anythingmcp, mycelium and the stoatchat deployment repo, and confirmed flagr.
- **What it got wrong:** it accepted modxcms/revolution and the up-banking spec repo, and rejected the f3-nation monorepo.
- **Errors:** 3 of the 50 reviews (flipt, cdnjs/api-server, trae-workbuddy-switch) failed even after retries, with 500 or 503. They kept the code's prediction.
- **It runs on Google's servers,** so the laptop's memory didn't matter (1.3 GB free at the lowest, from other apps).

- **The first rule threw out 12 real API apps.** Seven were answers like `serves_api` with style `none` (an app with an API, but "no API style"). flipt was rejected for being gRPC, though it serves REST too. The rule counted any answer other than "serves_api + rest" as disagreement and cut confidence from 1.00 to 0.20.
- **The new rule:** an app that serves an API agrees whatever style the model names, and only a clear verdict (confidence ≥ `llm_veto_confidence`, 0.7) that it's a tool, library, spam or something else lowers confidence. On the cached reviews it makes 12 mistakes, the same number as code alone: precision up from 76% to 81%, recall down from 90% to 81%. Picked over alternatives on the same 58 labels, so the gain is small and uncertain.
- **Thinking:** no more accurate and 2.6 times slower, so it stays off.
- **Memory:** Gemma used 5.5–5.9 GB (6.2 GB free before and 0.7 GB at the lowest; 7.0 and 1.1 in the second run) on a 7.8 GB laptop. `min_free_memory_gb` is 6, so reviews wait until most memory is free. On this laptop that's typically right after login, when the daily run starts.
- **Prompt v3 was worse, so it was reverted.** It defined `serves_api` more precisely, offered style `unknown`, and passed Gemma the code's measured facts (owned spec, endpoints in the README). Gemma then copied the code instead of judging: its evidence quotes became "DocScout's checks: owns an OpenAPI/Swagger spec…", and it agreed with the code's false positives. Back to prompt v2 with the new rule: 12 mistakes, like code alone, but 3 fewer wrong picks (6 instead of 9) and 3 more missed apps. For a contributor, a wrong pick wastes time; a missed one costs little.
- **Memory got worse:** during the v3 run free memory reached 0.0 GB (6.7 GB free before), so the laptop swapped. Running 11 reviews a day unattended on 7.8 GB is heavy. ⏳ Decide: fewer daily reviews, or a hosted open-weight model. (13 Dec 2026: runs are no longer unattended, since the daily schedule was removed, but a run still reviews up to 11, so this stays open.)

**Compared with an AI agent given a skill (14–15 Oct)** ([method](comparison/METHOD.md), [results](comparison/RESULTS.md)). The agent was Claude Opus with a skill that holds everything DocScout learned.
- **Labels:** the agent reached 88% precision and 97% recall, against DocScout's 81% / 81%.
- **One search:** the agent found 10 picks, 4 of which you'd act on, and 79 of its 81 claims were right. DocScout found 2 picks, 1 of which you'd act on, and 10 of its 20 claims were right.
- **Cost:** the agent took 2 hours and 376k tokens; DocScout took 7.5 minutes and no tokens.
- **What you want:** projects whose docs are published as pages (a docs site, or at least the README), not an API reference that appears only after installing the app. All 6 projects you'd act on have a docs site; so do 3 of the 7 you wouldn't.
- **DocScout's misses are mostly code checks:**
  - specs found only by file name, which missed 4;
  - an AI-agent skill file counted as docs;
  - bug and feature issues counted as docs requests;
  - a docs site treated as a reason not to report.

  ✅ All four fixed on 16 Oct (sections 8 and 9). On the 13 graded projects, DocScout now finds the spec of all 10 it reports, and none falls back to "check manually".
- **Round 2 (16 Oct, after the fixes; new projects, fully blind):**
  - DocScout: 4 picks, 3 of which you'd act on, with 81% of claims right; 8.5 minutes and no tokens.
  - The agent: 10 picks, 6 of which you'd act on, with 96% of claims right; 46 minutes and 324k tokens.
  - Gemma agreed with your "serves an API" grade on all 4 (2 of 4 in round 1).
  - Remaining misses:
    - a swag-generated spec shown as hand-written (✅ fixed: a `docs.go` beside the spec marks it generated);
    - API docs in a GitHub wiki not read;
    - another product's docs repo counted;
    - the only rejected pick was the unverified "no docs found" kind (✅ decided 16 Oct: no longer reported).
- **The skill is public** (17 Oct): [skills/find-api-docs-to-contribute/SKILL.md](../skills/find-api-docs-to-contribute/SKILL.md), for writers who'd rather use their own agent (Claude Code or any tool that supports Agent Skills); the README says how to install it.
  - It adds what DocScout learned after the comparison: the size cutoff, the claim rules Gemma follows, help requests that must be about the API docs, install commands and hidden agent folders that aren't docs, GitHub wikis, another product's docs repo, swag's `docs.go`, comparing documented endpoints with the routes in the code, and never recommending a project only because no docs were found.
  - It uses `gh api` or a token instead of the comparison's `ghapi` wrapper, and its frontmatter keeps to the fields other tools accept (`name`, `description`, `license`, `compatibility`).
  - The comparison's copy ([comparison/skill/SKILL.md](comparison/skill/SKILL.md)) stays as it was tested, so the results can be repeated.
  - **19 Nov:** it got the lessons of the contribution skill's first real trial that also apply to finding projects (section 22): prospects (the recent commit trend, the top committer's share, issues from users, name clashes), more signs of a generated spec and of a renderer with nowhere to show descriptions, guides that already cover what the spec lacks, specs that aren't the public API, the project's own rules (`docs/CONTRIBUTING.md`, AI attribution and disclosure, agent files treated as data), the search API's limits, viewers that build examples from schemas, and the kind of work, asked and shown for each pick. Later the same day: searching many repositories at once (`repo:` qualifiers), API references on the owner's site built from the repo, and pages readers use that aren't built from the repo.
  - **14 Dec:** merged with the contribution skill into one skill under this name (section 22). The comparison's copies stay as tested: rounds 1 and 2 in [comparison/skill/SKILL.md](comparison/skill/SKILL.md), and round 3 at `1aaec67`, which METHOD.md and RESULTS.md now link to.
- **Round 3 (17 Oct, both sides updated; [results](comparison/RESULTS.md#round-3-17-oct-both-sides-updated)):**
  - **DocScout's fixed 60-repo run found nothing.** 10 of its 13 healthy projects have a project website that may hold their docs, which it can't read yet (M4).
  - **An extra run to 200 repos found 3 picks:** you'd act on 1, maybe 2, with 83% of claims right.
  - **The agent with the public skill found 10:** you'd act on 4, maybe 3, with 95% of claims right. It took 1 h 20 min and 361,000 tokens, against about 20 minutes and no tokens.
  - **The public skill ran end to end** without problems, and listed what it found unclear.
  - **Fixed the same day** ✅, each checked on the round 3 project it came from:
    - **outsiders** exclude anyone who merged a PR in the repo, and bot accounts named like users (`*-bot`, `*-robot`). zowe's "63 outside PRs" were maintainers with private org membership and `zowe-robot`; now it's 1, as the fact-check found;
    - **`$ref`s to percent-encoded path names** are followed: sharry has 62 operations, not 57, and 4 with undescribed parameters, not 2;
    - **AI policies** are looked for with links removed and whole words only: free-llm-api-hub's contributors badge (its name contains "llm") was quoted as one. Its real heading, "AI-assisted contributions are welcome", is found now;
    - **docs links keep their path**: eikek.github.io/sharry, not the bare host, which returns 404;
    - **the public skill**: what the agent found unclear (outsiders, paging commits, AI co-authors, secondary rate limits, star lookups for help requests, what counts as an example, 204s, encoded `$ref`s, uncommitted specs, error sections, deprecated endpoints, maintainers' own PRs, the PR branch), plus the writer's grades: don't recommend API docs readable only in the running app, and measure the page readers see.
  - **After the deadline (⏳):** endpoints written without an HTTP method (`/api/v1/no-card.json`) and endpoint tables in sub-folder READMEs aren't found; local setup should read CONTRIBUTING's commands; check that the published API page is built from the spec that's measured (sharry's isn't).

## 3. Success criteria

| Metric | Target | Checked in |
|---|---|---|
| Reported items that really serve an API **and** have a real docs gap | ≥ 70% | M0 (classifier), M1 (gaps) |
| Items per weekly report you'd actually act on | ≥ 5 | M1 |
| Run time without the LLM, on your laptop | ≤ 10 min. Measured 13 Oct: 10 repos took 11 min and 6.6 MB before the GraphQL change, then **2 min 45 s and 1.1 MB**, so about 10–12 min for 60 on this connection | M1, M3 |
| Manual starts needed | Dropped 13 Dec 2026 with the daily schedule: you start each run (section 14). Until then: 0, including after reboots, sleep and offline days | M3 (Linux) |
| Silent failures | 0. A run says when the token is missing or rejected, and why it stopped early (until 13 Dec 2026, scheduled runs sent a notification instead) | M3 |
| Setup | At most 3 questions; usually 1–2 | ✅ M0 |
| Fresh install on macOS or Windows | `pipx install`, `init` and `run` work first time | M5 |

## 4. Decisions made

- **Platform and output:**
  - GitHub only; Hacktoberfest isn't part of the scoring.
  - Output is a Markdown report, with a new dated file per run. A run with nothing new writes no file. (Desktop notifications went with the daily schedule on 13 Dec 2026.)
  - Cross-platform: Linux by the deadline, macOS and Windows after it.
- **You start each run** (decided 13 Dec 2026; section 14). The daily schedule was removed: when you want to contribute, you find a project and propose the work the same day, so a run that waits for its daily slot doesn't help. The website's job (section 20) is unchanged.
- **Independent of language and framework.**
  - Checks follow open standards (OpenAPI now; GraphQL, `.proto` and AsyncAPI later) or plain-text signals.
  - Where checking code would need rules for each language (library/SDK docs), DocScout relies on **maintainers asking for help** instead.
- **API types are modules.** REST is the first; GraphQL, gRPC, event APIs and library/SDK docs come later. Each new type passes its own accuracy check before it's switched on.
- **The LLM is always on**, with local Ollama (`gemma4:e2b`) as the default. A hosted OpenAI-compatible API is one setting away.
  - The LLM decides judgment calls, but only on repos that pass the code-only health and spam checks first.
  - It can raise a repo's confidence to at most 0.8.
- **Setup:**
  - `init` asks at most 3 questions.
  - Everything else has a default; `docscout set` changes it.
  - `daily_repo_budget` is configurable (default 60). Since 13 Dec 2026 it's what one run checks; the name is from the daily schedule.
- **Languages:** REST *prefers* your languages (ranked higher); library/SDK docs will *require* them. A profile can force either.
- **GitHub lists come from GraphQL when there's a token** (pull requests, commits, issue search, an owner's repos), asking only for the fields DocScout reads. REST stays as the fallback without a token.
- **Process:** changes left uncommitted for you to inspect, and committed when you ask (since 8 Nov; commits at key stages before that); a branch per stage; [CLAUDE.md](../CLAUDE.md) keeps this plan updated with every important change.

## 5. What real data showed (checked live, 11–13 October)

| Source or query | Result | What this means |
|---|---|---|
| `topic:openapi`, active, 10–5,000★ | 735 matches; **about 5 of 25** serve an API | Mostly code generators, validators and SDKs. A weak source |
| `topic:rest-api`, same filters | 888 matches; about as low, plus spam | A weak source |
| `topic:self-hosted "rest api" in:readme` | 624 matches; **about 10 of 15** are real apps | A good source |
| [awesome-selfhosted-data](https://github.com/awesome-selfhosted/awesome-selfhosted-data) | 1,353 hand-picked apps | **The best seed.** Downloaded as one archive, because GitHub's folder listing stops at 1,000 entries |
| Issue search for docs labels plus "api" | Mostly tiny repos where owners track their own plans, bounty farms and bot dashboards | Help requests must pass the health gate |
| Help-requested route, live sample of 18 | **16 failed the gate**, 14 of them for having fewer than 20 stars | Asking for help is a strong signal, but not enough on its own |
| `label:a,b` vs `label:a OR label:b` | The comma form works; the `OR` form returns 0 | Use the comma form |
| `(openapi OR swagger) … in:title` | 73,752 junk results | One query per keyword |
| `language:python language:go` | 205 = 112 + 93 repos; the same "any of" behaviour on issues | One search covers all your languages |
| Code search for `filename:openapi.yaml` | Needs a token; 10 requests a minute; 1,000-result cap. Rechecked 10 Nov: each of the 16 queries (4 file names × 4 size bands) has 6,000–42,000 results; the first pages gave 1,436 repos new to DocScout, of which 191 pass the cheap checks (672 have under 20 stars, 352 no licence, 215 no push in 60 days) | On the website since 10 Nov. Results carry no stars, so each page's repos are looked up together in one GraphQL request. No search can be paged past 1,000 results (page 11: "Cannot access beyond the first 1000 results"), there's no cursor, and GraphQL can't search code, so bands with more than 1,000 are split by file size, to the byte (`size:1000..1100`: 942 `openapi.yaml` files) |
| Ollama `keep_alive: 0` | Unloads the model after every request | Keep it loaded for the batch, then unload once |
| macOS `StartInterval` | Skips runs missed during sleep | Use `StartCalendarInterval` (M5). Not needed since 13 Dec 2026: no schedule |
| Windows Task Scheduler | Won't start on battery by default | Set the battery flags explicitly (M5). Not needed since 13 Dec 2026: no schedule |
| `pythonw` / gui-scripts | `sys.stderr` is None; child processes flash a console window | `main_bg` logs to a file; subprocesses use `CREATE_NO_WINDOW` (M5). Not needed since 13 Dec 2026: `docscout-bg` went with the schedule |
| REST closed-PR list, per repo (13 Oct) | **1.5–1.9 MB**, 35–65 s on this connection: about 19 KB of JSON per pull request | Ask GraphQL for only the fields used: about 30 KB per repo |
| GraphQL, 100 PRs at once vs 50 | 12–28 s vs usually 1–5 s | Pages of 50; a second page only when the first doesn't reach back 180 days |
| REST issue search, 100 results | 230–630 KB per search (each issue's full text); 8 searches took 440 of the 646 s of a 10-repo run | GraphQL search, 50 results, fields used only. Checked: the same matches and the same first 50 |
| GitHub search on this connection | 9–17 s per issue search either way | Search time is GitHub's, not bandwidth; fewer bytes still help on a slow link |
| systemd user session | Has the desktop bus address; a notification sent from a systemd unit appeared on screen | Notifications work from scheduled runs |
| First real Gemma review (babybuddy, 13 Oct) | Right verdict, quoting the spec; 3 first steps taken from the measured gaps; 1 min 20 s with the GitHub checks | Works. But "why it matters" restated the classification, so the prompt now defines that field |
| First real `draft` | Vague, offered to fix everything, and ended with "Issue link: [Link to new issue]" | The prompt asks for the numbers, one small first PR, and no links or placeholders. The second draft quoted "97 out of 103 operations" and proposed one endpoint group |
| Claim check on babybuddy | "chore(deps): bump mkdocs-material … in /docs" by Dependabot counted as someone writing docs | PRs by bots and dependency updates no longer count (a bug since M1) |

## 6. How it fits together

```
 PROFILE (init / set)                 SOURCES                          ANALYZE (≤ daily_repo_budget)          OUTPUT
 api types · languages ──┐   ┌─────────────────────────────┐   ┌───────────────────────────────────┐   ┌────────────────────┐
 sizes · LLM             ├──▶│ awesome-selfhosted seed     │──▶│ health gate (code only)           │──▶│ rank + reasons     │
                         │   │ repo search slices          │   │ language check                    │   │ claim/requirement  │
 API TYPE MODULES        │   │ help_requested issues       │   │ classifier (per API type)         │   │ LLM first steps    │
 rest (graphql, grpc,…)──┘   │ code search (optional)      │   │ gap scoring: spec · prose · else  │   │ report             │
                             └─────────────────────────────┘   └───────────────────────────────────┘   └────────────────────┘
                                         everything saved in SQLite as it finishes, so every step can resume
```

**Principles:**
- Code makes every decision that can be checked or tested; the LLM handles judgment within code-set limits.
- Every score comes with its reasons.
- Every link in the report is built by code from verified GitHub URLs.

## 7. Setup and profile ✅

`docscout init` asks **at most 3 questions**:

| Question | When it's asked |
|---|---|
| What do you want to document? | Only when more than one API type exists, so it's skipped today. A type that needs your language (library/SDK docs) adds a "which languages?" follow-up |
| Which model reviews projects: local (Ollama, Gemma) or hosted (an open-weight model through an OpenAI-compatible API) | Unless `--llm` is given. Choosing hosted adds a model name and an API key. There's no "none" since M2 |
| GitHub token | Only if none is set. It's tested with GitHub and not saved if rejected |

**Changing settings without questions:**
- `docscout set` changes any other setting: `--languages`, `--only-these-languages`, `--sizes`, `--llm`, `--model`, `--base-url`.
- `discover` (and later `run`) takes the same flags for a single run.
- Any setting given as a flag skips its question in `init`.

**Where settings live:**
- `docscout profile` shows the settings in plain sentences.
- Settings are saved to `[profile]` and `[llm]` in the user's `config.toml`; secrets go to `secrets.env`, readable only by the user.
- All other tuning lives in [default_config.toml](../docscout/settings/default_config.toml) as "advanced".

**What the profile controls:**
- `api_types` decides which API types are enabled.
- Project sizes become the search star bands and the star ranges the gate accepts:

| Size | Stars | Default |
|---|---|---|
| small | 20–200 | on |
| medium | 200–1,000 | on |
| large | 1,000–5,000 | on |
| huge | 5,000 and up | off; switch on with `--sizes` |

- Languages accept short names (`py`, `ts`, `golang`, `c#`). Repos in your languages are marked in the sample CSV now, and rank higher from M1.
- When your languages are required:
  - the searches themselves are narrowed;
  - a repo also matches when at least 25% of its code is in one of your languages, which costs one extra API call only when its main language doesn't match.

## 8. Discovery ✅

**Sources:**
1. **The curated seed:** awesome-selfhosted, refreshed weekly. It's read in memory and never extracted, and these repos start with a higher "serves an API" score.
2. **Repo search slices:** each enabled API type's queries × your star bands (plus language filters when required), always active, not archived and not forks. M1 adds a cursor that works through a few slices each day.
3. **Help requested:** open, unassigned issues with no linked PR.
   - One query per label family (`documentation,docs` or `"help wanted","good first issue"`) × keyword (`api` plus each API type's own keywords).
   - An issue counts only if it has an outreach label or was opened by someone outside the project. Bots, dependency dashboards, bounty labels and (since 6 Nov) bounty programs such as Stellar Wave, whose issues collect applications for points, are ignored.
   - ✅ (16 Oct) It must also be about docs: a docs label, or a docs word in the title ("document", "docs", "examples", "reference"…). The comparison showed "help wanted" plus "api" finding a feature request (traceroot #2579) and a bug (mycelium #279). Docs labels are matched as words, so "docker" isn't one.
   - When a maintainer has labeled an issue "help wanted" or "good first issue", the activity check is looser (1 committer, no merged outside PRs needed).
4. **Code search for definition files** (needs a token; on the website since 10 Nov): each API type's `definition_filenames`, sliced by file size, so 16 queries for REST. **Every result is reached** (10 Nov): no search can be paged past its first 1,000 results, and each of the 16 had 6,000–42,000 (about 380,000 in all), so a band with more than 1,000 is split in two by file size, and again, until each can be read to its end (`openapi.yaml` under 5 KB took 7 splits, down to 0–39 bytes with 371 results). Each split costs one search request. The bands are a queue kept in DocScout's memory (`state`), the largest files first: runs work through it in order, `code_search_per_run` (8) bands a run, a band being read stays at the front until it's finished, and a finished band goes to the back, so after the last one the search starts over; each band continues from the page it reached. Results shifting between pages (new files, deleted ones) cost at most a repeat, which is skipped for free, or a miss until the band's next turn. Changing the file names or size bands in the settings starts the queue again. Code search returns only a few repo fields, without stars, and most repos it finds are small or unlicensed, so each page's repos are looked up together, 50 to a GraphQL request (stars, licence, archived, fork, last push), and those failing the cheap checks are turned away without fetching each repo or counting toward `daily_repo_budget`. When GitHub can't answer a look-up, those repos are fetched one by one, as before.

**Health gate (code only):**
- Not archived, not a fork, has a license, within your star ranges, and pushed in the last 60 days.
- At least 2 human committers in the last 90 days.
- At least 1 merged pull request from an outside contributor in the last 180 days. Outside means not OWNER, MEMBER or COLLABORATOR, and (since 17 Oct) not anyone who merged a PR in the repo, nor a bot account named like a user.

Checks run cheapest first, so rejected repos cost few API calls.

**Classifier (text and file names only):**
- **Role evidence:** app words count for the repo, tool and library words against it; Docker or compose files count for it; spam is dropped.
- **Each enabled API type adds its own evidence.** For REST: a REST mention in the description, an owned OpenAPI spec, endpoints in the README, and help-request issues about OpenAPI, Swagger or endpoints.
- **Output:** the best type, its confidence, and the confidence for each type.

## 9. Analysis and scoring (M1)

**Health score** (shown in the report):
```
health = 0.35·min(1, outsider_merged_180d/5) + 0.20·outsider_merge_rate + 0.15·ttm_score
       + 0.20·min(1, human_committers_90d/5) + 0.10·has_contributing
```

**Gap score, 0–100 (higher = worse docs):**
- **A. Spec with gaps.** It uses the worst *owned* spec, meaning not vendored, a test or an example, and with at least 3 operations. Each check below scores the share failing it (of the operations it applies to, or of the fields), multiplied by its weight. Since 6 Nov (M6 step 6c, section 21):

  | Check | Weight |
  |---|---|
  | No summary or description | 20 |
  | Parameters without descriptions | 10 (15 until 6 Nov) |
  | Fields without descriptions: every field a reader sends or gets back, each once | 10 (new) |
  | No request example, of the operations that take a request body | 7 |
  | No example of a successful response, of the operations that return something | 8 (with the line above: "no examples", 15, until 6 Nov) |
  | No 2xx schema | 10 |
  | Error responses not described: none, or none that says what its body holds | 10 |
  | `info.description` under 50 characters | 10 |
  | Security schemes undescribed | 5 (10 until 6 Nov) |
  | Tags undescribed | 5 |
  | No servers | 5 |

  - Examples count only where they show the call: on a request body, or on a successful response. One example on a shared error response had made 217 of OxiCloud's 235 operations look documented.
  - Each finding carries a stable key (`response_example`, `fields`, …) that claims are matched on.
  - `$ref` is resolved only within the file.
  - **Finding the spec** ✅ (16 Oct): files named `openapi*`/`swagger*` first, then any YAML or JSON in an `openapi`/`swagger` folder, then files named like `api.yaml` or `public-api.yaml`, at most 4 fetched. The parser drops files that aren't specs. Matching by name alone missed 4 specs in the comparison (dagu, jupyter_server, traceroot, ChurchCRM). The classifier's "owns a spec" evidence still uses names only, so the measured label numbers stay valid.
  - **Specs of a generated API client come last** ✅ (9 Nov): a spec inside the code openapi-generator wrote (a folder below the root that holds `.openapi-generator/`), or at the top of the package it wrote into, is measured only when the repo has no other spec; `openapitools.json`, the generator's settings, is no longer fetched as a candidate. At boxlite, DocScout had measured `apps/libs/analytics-api-client/swagger.json`, the input of a client for an analytics service outside the repo (8 operations), and before that a Go client's copy of the cloud API (`apps/libs/api-client-go/api/openapi.yaml`), not boxlite's own `openapi/box.openapi.yaml` (54 operations). On the 93 listed picks of 9 Nov the rule changes only boxlite, the one with a `.openapi-generator/` folder. ⏳ It still doesn't reach box.openapi.yaml: the worst spec among those fetched is measured, which is now the runner's internal API (swag-generated, 11 operations); whether to measure a repo's main spec instead is open. Checked 9 Nov: 28 of the 93 picks have 2 or more specs among the 4 fetched, and in 13 the worst isn't the biggest. "Biggest" isn't a safe rule either: openfoodnetwork's newer v1 has 7 operations against v0's 49, and pydio's v2 has 24 against v1's 120; several others are copies of one spec (fastcrw, daikoku).
  - **Generated specs** (a `DO NOT EDIT` header, or CI that regenerates the file) keep their score, but the suggestion becomes "edit the code annotations".
- **C. Docs only in prose.** Each endpoint in the README or docs is checked for: a description (25), a request example (20), a response example (25), status or error codes (15) and auth (15). If the docs are at least 80% complete, the gap is set to 35 and the suggestion becomes "turn them into an OpenAPI spec".
- **D. No docs found.** ✅ **No longer reported** (decided 16 Oct). It rested only on not finding docs, never on reading them. In the comparison, the one such pick (VoucherVault) had its API docs in a GitHub wiki, and the author wouldn't act on it. Before that it scored 60, and only with type confidence of at least 0.8.
- **Docs elsewhere or generated at runtime.** Detected from:
  - the homepage;
  - a docs link in the README, which only counts if its address mentions the project or its owner (so `laravel.com/docs` doesn't), one entry per site;
  - a sibling `*docs*` or `*website*` repo;
  - a Swagger UI, ReDoc or `openapi.json` mention, or `/docs` on a local address (`localhost:8000/docs`).

  Prose gaps with these signs are capped at 50 and marked "check manually" until M4. With no endpoints in the repo at all, the gap is **40** ("docs probably elsewhere").

  **These items are reported only when maintainers asked for help** ✅ (13 Oct). In the first daily report, 4 of the 10 items were "docs probably elsewhere" guesses, while projects like docassemble and kuzzle have documentation websites. A help request says the docs need work wherever they live.
- **Signals must belong to this project** ✅ (13 Oct, after wrong signals in the first daily report):
  - a docs link counts only if its address contains the full repo or owner name (django-crm had counted Django's own docs);
  - a named docs repo must name the project (`mylar3-website`), and a generic one (`docs`, `website`) counts only when the owner is one product (`kuzzleio/documentation`) or has at most 10 repos (OFBiz had got `apache/tvm-site` and `apache/airflow-site`);
  - Markdown files under decision-record, audit, proposal, design or internal folders aren't read as API docs (kuzzle's `docs/adr-001/step-15-audit/A3-api.md`);
  - ✅ (16 Oct) neither are files in hidden folders (`.agents/`, `.claude/`, `.cursor/`), which hold instructions for AI coding agents (ChurchCRM's `.agents/skills/churchcrm/api-development.md`).
- **Docs published as pages** ✅ (16 Oct): any of:
  - a docs-site config in the repo (MkDocs, Read the Docs, Sphinx, Docusaurus, mdBook, Mintlify, Antora, VitePress);
  - a docs host as the homepage (`docs.*`, `*.readthedocs.io`);
  - a README docs link whose host carries the project's or owner's name (badges and package registries don't count);
  - a separate docs repo;
  - Markdown API docs on GitHub.

  These add `[scoring] published_docs_bonus` (10) and a "Docs published" line, because the writer prefers projects whose docs can be read without installing them (comparison grading, 16 Oct). It's a bonus, not a filter: 5 of the 7 graded "no"s have published docs too.
- **Generated-spec limitation:** detection reads the file's header and folder names, and, since 16 Oct, the files beside it: swag's `docs.go` next to `swagger.json` marks the spec generated (autentico). Since 19 Nov (M8, section 23), also a script that writes the spec (named like `export_openapi.py` in or below the spec's folder, or elsewhere when its text names the spec) and a framework's default title ("FastAPI"). Specs exported by a framework without any marker (drf-spectacular at modoboa, ASP.NET's OpenAPI package at mail-archiver) still show as hand-written.
- **Specs that aren't the project's own API are skipped** ✅ (19 Nov, M8): files in hidden folders (dittofeed's `.tmp/`), a feature's design contract (`specs/<feature>/…/contracts/`, as spec-kit writes them, at OpenELIS), and another project's specs in a folder with a `SOURCES.md` or `UPSTREAM` note (vibemon's copy of E2B's). A pick whose measured spec is skipped leaves the list unless what's left passes every check on its own. Contracts in Markdown and guides for contributors (`contributing/` folders) aren't read as API docs either.

**Install commands aren't endpoints** ✅ (17 Oct): `curl` lines that pipe into a shell (`| sh`, `| bash`) or fetch from a download host (raw.githubusercontent.com, github.com, get.docker.com) are skipped. mycart's only "endpoint" was its install line, which invented a "1/1 endpoints have no description" gap and made it the day's top pick (76). Prose docs remain the weakest measurement: only endpoints written in the docs are counted, so a README that documents 3 of 40 endpoints looks small; and a section is checked for the presence of a description or example, not its quality.

**Live findings from 12 Oct, already fixed:**
- **"specification" is no longer a tool word,** since it misclassified zot, an OCI registry with a Swagger spec.
- **Many topics count as spam only on new repos.**
- **Spam is re-checked once full repo details are fetched.**
- **Curated repos outside your star range are dropped without an API call.**
- **The daily budget counts repos that actually used the GitHub API.**

```
score = gap × (0.5 + 0.5·health) × type_confidence + issue_bonus (help wanted +10, good first issue +5, docs label +5; max +15)
        + language bonus when the repo is in one of your preferred languages (M1)
        + published-docs bonus (10) when the docs are published as pages (16 Oct)
```

**Effort** is counted in operations or endpoints needing work: up to 10 is S, up to 40 is M, more is L.

**Gaps too small to report** ✅ (17 Oct): fewer than `[report] min_effort_units` (5) operations or endpoints needing work. The repo isn't reported, Gemma doesn't review it, and it's checked again after `recheck_after_days`. Gaps of unknown size ("check manually") are kept. Why: Render's first picks included "1/1 endpoints have no description" (mycart), an 85%-complete page with 1 endpoint (ergo) and 3 of 17 endpoints (shkeeper.io). The smallest projects you'd act on in the comparison grading had 11 and 12 (local-settle-backend, ChurchCRM). The website applies the same rule when it publishes, so picks reported before the rule drop out too.

## 10. Before you contribute (M1; top 10 only, about 3 API calls each)

- **Already claimed? Per gap** ✅ (6 Nov, M6 step 6c; Gemma decided per project from 17 Oct, word matching before that).
  - **Open PRs that change the measured docs file are measured** ([analyze/pr_measure.py](../docscout/analyze/pr_measure.py)): the file in the PR against the version it started from (the merge base), with the same scorer. A PR claims what needs work before it and not after: per gap key, the operations it fixes and the fields it describes. Operations it adds or removes don't count. A PR is measured again only when its head commit changes. About 3 GitHub requests for each PR that changes the file; none for one whose file list settles that it doesn't.
  - **A PR that doesn't change the measured file claims nothing,** unless the spec is generated: then Gemma judges it, one gap at a time, from its title, description and changed files.
  - **Comments are Gemma's call, one gap at a time,** and only on help requests that ask for this work (section 21, 6b); bots' comments aren't read. An offer counts for 30 days from the person's last comment on the issue; once they open a PR for the issue (one whose title or text names or links it), the PR is measured instead. Until 8 Nov any open PR of theirs ended the offer: at docling-pipelines, two PRs for other issues had ended an offer on #296. An older offer is shown as one to ask about, not as a claim.
  - **The work left** is what needs work on the main branch, less what open PRs fix and the gaps live offers take. A pick goes below the rest only when the work left is under the size cutoff (5); otherwise it shows "Partly claimed", one line per claim ("Open PR #9 adds descriptions to 4 operations") and the work left.
  - **Why:** on 6 Nov, none of the 15 claims Gemma had made holds up. 7 of the 14 flagged PRs were closed, and the 7 open ones, measured, fix no gap; the comment "claims" were offers on issues about something else.
  - **When Gemma can't answer:** retries (5, 20, 60 s), then the other Gemma model (`fallback_model`). If both fail, the pick shows "not checked yet", never a guess, and the next run asks again. Not asked again while a project's open PRs and comments are unchanged.
- **Checked again every day** ✅ (17 Oct): once a day for `[checks] recheck_claims_days` (7) after a project is reported, so a pick can be claimed after it's shown, including by another DocScout user. A claim that has gone (the PR was closed) is cleared. M6 step 6d replaces the 7 days with checks for as long as a pick is listed (section 21).
  - The laptop report's "Still open from earlier" lines show ⚠️ with what was found.
  - About 3–5 GitHub requests per project; Gemma is asked only when its comments changed.
- **Requirements, shown only when found.** They never change a repo's score, and each quotes the sentence it matched. Since 19 Nov (M8): a sentence saying there's no CLA or sign-off isn't a requirement, unless what follows the negation is about signing or a condition ("we do not merge PRs unless you sign the CLA"); and an AI tool's name counts as a policy only in CONTRIBUTING or the PR template, next to policy words or to pull requests and a verb for using it, while the README counts only phrases such as "AI-generated" or "AI-assisted":
  - a **CLA** to sign;
  - a **DCO sign-off** on every commit;
  - an **AI-contribution policy**, matched only on whole-word phrases near contribution words.
- **Local setup**, for information only: easy (Docker, compose or a devcontainer) / documented / unclear.

## 11. The LLM (M2)

**Gemma is required** (decided 13 Oct, for the challenge's "the open pieces should be what makes your project work"):
- ✅ **It reviews every repo that passes the health checks** with confidence of at least 0.4, up to `[llm] reviews_per_run` a run (11: about 10 minutes at the measured 51 s each). Most promising first: before its review, a finding is ranked by the score it would get if the model agrees.
- ✅ **Only reviewed repos are reported.** If Gemma can't run (Ollama not running, memory low), findings are held, not dropped. A later run reviews them once memory is free (`run --limit 0` does only that). Held findings wait up to 14 days.
- ✅ **`init` no longer offers "none":** the choice is local Gemma or a hosted open-weight model. `run --no-llm` is gone, and `score owner/repo` includes the model's review.

**Jobs:**
1. **Judge** whether the project really has an API worth documenting (the code classifier is 76% precise: apps that only mention "API" get through, and borderline repos are dropped unseen). Gemma's verdict, API style and a quoted piece of evidence adjust confidence within the limits below.
2. **Guide:** why its docs matter, and up to 3 first steps based on the gaps code found.
3. ✅ **`docscout draft owner/repo`** (on demand, after you pick a project): a short first message asking the maintainers whether a docs PR is welcome, using the current issue and PR state. DocScout never posts anything itself. It replies on an open "help wanted" or docs issue when there is one, otherwise it drafts a new issue. The claim check runs again first and warns if someone has started, and CLA or AI-policy notes are shown. The draft is printed with control characters removed.
4. ✅ **Claims** (17 Oct; per gap since 6 Nov): whether someone is already working on the gap, from the issue comments and, on a generated spec, the PRs that don't change it; other PRs are measured, not judged (section 10). On the laptop this uses the local model: one question per new pick and per earlier pick whose PRs or comments changed, with an 8,192-token context (bike4mind's question was about 3,100 tokens, too close to the 4,096 used for reviews).
5. ✅ **Help requests** (6 Nov, M6 step 6b): whether each maintainer's request asks for the work DocScout found (section 21). Asked in the review, once the project itself is accepted, and once for projects reported earlier; again only when an issue's text changes. Only a request for this work earns the bonus, the looser activity check and the "Maintainers asked for help" line; claims are read only from its comments.

**Thinking:** Gemma 4 supports it (on by default in the model; DocScout turns it off). ✅ Measured (section 2): no more accurate, 2.6 times slower, so `think = "off"`. The setting stays for faster machines and hosted models.

**Not built** (to keep the scope small, decided 13 Oct): a weekly report and a `picks` command. Reports stay one per run, and `latest.md` is the newest.

**Review schema:** `{project_type, api_style, confidence, evidence, why, first_steps}`.
- The API type decides whether the LLM agrees with it. For example, a REST check plus an LLM answer of "GraphQL" counts as disagreement.
- Disagreement lowers confidence in proportion to the LLM's certainty.
- Agreement can raise confidence to at most 0.8.
- The LLM never sees repos that failed the gate.

**Backends:** both done ✅.
- Ollama: JSON schema output, `think: false`, the model kept loaded during the batch, then unloaded.
- Any OpenAI-compatible API, falling back to JSON mode if a provider doesn't support schemas.
- ✅ **A second model** (17 Oct): `[llm] fallback_model` is asked when the first can't answer after its retries (busy, down, unknown, or a malformed answer), for reviews, drafts and claims; the report records the model that answered. Off by default; on Render it's `gemma-4-26b-a4b-it` (schema mode works; a review took 4.7 s).

- ✅ **Memory check:** a local model loads only when `[llm] min_free_memory_gb` (6, measured: Gemma used 5.5–5.9 GB) is free. A run started on a busy laptop holds its findings, and the next 15-minute check reviews them without a new run until memory is free. The value is set from the label check's memory measurement.
- ✅ **What the report shows:** Gemma's verdict with its evidence quote and the confidence change (e.g. 0.50 → 0.80), why the docs matter, and numbered first steps. Everything the model writes is escaped like other untrusted text. A project the model can't give a valid answer for in 2 runs is dropped.

**M2 tuning:** `bench-llm` recommends `reviews_per_run` (about 13 on this laptop, at 44.8 s per review). ✅ Built: `docscout eval tests/fixtures/labeled_repos.csv --llm [--think off|borderline|on]` reviews the 50 labeled repos with code confidence of at least 0.4 (about 37 minutes at 45 s each), using the repo data `--reclassify` cached, so it makes no GitHub calls. Reviews are cached per repo, model and thinking setting, so a thinking comparison only reviews the borderline repos again. It reports precision and recall with and without the model, seconds per review, and the memory used, with a suggested `min_free_memory_gb`. In this check the model doesn't see the docs gaps, which a daily run gives it. ⏳ To run with other apps closed. **The label check is required, not optional:** precision and recall on the 58 labeled repos, with and without Gemma, become the evidence in the DEV post. If Gemma doesn't help, the prompt is tuned first.

## 12. Security

- **Network:** until M4, the tool only contacts the GitHub API, plus your LLM.
- **M4's safe fetcher:**
  - is a client separate from the GitHub one, so the token can't leak;
  - only fetches http(s) on ports 80 and 443;
  - rejects any non-public IP, checking again after every redirect;
  - has a total deadline and caps on bytes.
- **Parsing:**
  - YAML aliases are rejected, which blocks memory-bomb files ✅;
  - specs are capped at 2 MB;
  - archives are read in memory, never extracted ✅;
  - `$ref` resolution stays within the file.
- **The report:**
  - all untrusted text is escaped;
  - HTML, bidirectional-text and ANSI control characters are stripped;
  - links come only from validated `https://github.com/` URLs;
  - README text reaches the LLM inside delimiters ✅.
- **Notifications** use fixed text, with values passed as arguments, never inserted into scripts.
- **Lock:** an OS file lock, released automatically if the process crashes.
- **Secrets:**
  - a fine-grained, public read-only token;
  - stored in `secrets.env` with mode 600 ✅;
  - environment variables take precedence;
  - never logged.

## 13. The report (M1)

`reports/2026-10-14.md`. A second run that day writes `…_2.md`, and `latest.md` is a copy of the newest.

```markdown
# DocScout · 14 Oct 2026 · 6 new · 2 still open
### 1. example-org/uptime-api · score 78 · effort M
★ 412 · Go (yours) · pushed 2 days ago · outside PRs: 9 merged / 83% merge rate / median 4 days to merge
**Spec with gaps:** [`api/openapi.yaml` @ a1b2c3d](permalink) (OpenAPI 3.1, 38 operations, hand-written)
- 21/38 operations have no description (e.g. `POST /checks`, `GET /checks/{id}/results`, +19)
- No request/response examples · No 4xx responses
**Maintainers asked for help:** [#214 Document webhook payloads](…) (help wanted, unassigned, not claimed)
**Before you start:** ✅ not claimed · ⚠️ CLA required ("All contributors must sign…") · local setup: easy (docker-compose)
**First steps (LLM):** …
Score: gap 72 × health 0.90 × type 0.95 + bonus 10
```

**Quiet days ✅:**
- Nothing new: no file is written; the run says so, and `docscout status` lists the recent runs.
- Earlier items still open appear under "Still open from earlier" in the next report. Re-checking them for changes (someone else fixed the docs, a PR was merged) is in section 19.
- Findings that didn't fit in a report (`max_items`), or whose run was cut off before writing it, go into the next report for up to 14 days.

**Problems:** a run says when there's no token, when GitHub rejects it, when the settings are broken and why it stopped early. (Until 13 Dec 2026, scheduled runs sent these as notifications, section 14.)

## 14. Running unattended (removed 13 Dec 2026)

**Decided 13 Dec 2026: DocScout runs when you start it.** The daily schedule (M3) is gone: the systemd timer that started `run --if-due` every 15 minutes, the start and finish notifications, the problem alerts and `docscout-bg`, and with them M5's launchd and Task Scheduler setup. Why: when you want to contribute, you find a project and propose the work the same day, so a run that waits for its daily slot doesn't help. The timer wasn't installed on the development laptop, and the website's runs never used it: Render starts them (section 20).

What stays, for runs you start:

| Situation | Behavior |
|---|---|
| Connection lost mid-run | The run stops as "partial" and reports what it found, without marking the remaining repos as checked; the next run checks them ✅ |
| Shut down or killed mid-run | Progress and findings are saved as they happen, and the OS releases the lock. The next `docscout run` marks that run "partial" ("stopped before finishing") and reports its findings ✅. Only on the laptop: the website's runs are on separate machines, so its job goes by a run's age instead (section 20). SIGTERM (a shutdown, or Render stopping the job) ends a run like Ctrl+C |
| Rate limited | Waits for the reset; if that's more than 15 minutes away, the run stops and says how long until GitHub's limit resets ✅ |
| Another run in progress | The file lock stops the new one, which says so ✅ |
| Projects waiting for the model | Held for up to 14 days; a later run reviews them, and `run --limit 0` only reviews ✅ |

`docscout status` shows a run in progress, the projects waiting for the model and the recent runs (until 13 Dec it also showed the day's progress and the schedule).

**For one release, then removed:** `docscout schedule uninstall [--dry-run]` removes an earlier version's timer, `docscout status` warns while one is still installed, and `run --if-due`, which that timer starts, does nothing. The schedule passed its unattended test in October (section 1). Its design, with the settings worked out for macOS and Windows, is in this section's git history.

## 15. Data model (SQLite, versioned with `PRAGMA user_version`; version 3 since M2)

As built ✅:
- `repos(key PK, full_name, source, stars, language, api_type, type_conf, health, rejected, status[new|reported|ignored|done], status_reason, first_seen, last_checked, last_reported)`
- `findings(id, run_id, repo_key, api_type, kind, gap, score, effort, details JSON, created, review[NULL waiting|accepted|rejected|error])`: the PR stats, issues, before-you-start checks and the model's review live in `details`
- `runs(id, started, finished, status[running|ok|empty|partial|failed], analyzed, new_items, api_calls, report_path, error, run_limit, started_by[you|look|schedule, the last only before 13 Dec 2026], resume_after)`: `analyzed` is saved as the run goes; `reviewed` (M2) counts the day's reviews
- `sweep(slice_key PK, page, cycle, last_used)`: the repo-search cursor
- `state(key PK, value, updated)`: small facts, such as code search's queue and, on the website, the day of the last main run (until 13 Dec 2026 also the schedule's: the last check, alerts sent, failures in a row, days without anything new)

The model's reviews are stored in `findings.details`, so no separate `llm_reviews` table was needed.

## 16. Code layout

✅ = exists today. Grouped by stage on 16 Oct (28 loose modules had made the package hard to explore); the code didn't change, only where it lives.
```
hacktoberfest/
  pyproject.toml ✅  LICENSE ✅  README.md ✅  CLAUDE.md ✅  render.yaml ✅  deploy/render.toml ✅  .github/workflows/ci.yml (M5)
  docs/ PLAN.md ✅  comparison/ METHOD.md ✅ RESULTS.md ✅ skill/SKILL.md ✅ (as tested; frozen)
  skills/find-api-docs-to-contribute/SKILL.md ✅   # the skill (M7, section 22): DocScout's picks first or a search of GitHub, then the evidence and the issue
  docscout/
    cli.py ✅  __main__.py ✅  errors.py ✅      # init set profile run status draft done ignore score evidence discover eval bench-llm · schedule uninstall (until the next release)
    tracing.py ✅                                # traces of `docscout evidence` in Sentry, optional (M8 8d)
    settings/ config.py ✅ profile.py ✅ languages.py ✅ setup_wizard.py ✅ default_config.toml ✅
    find/     discover.py ✅ github.py ✅ health.py ✅ classify.py ✅ evidence.py ✅ prospects.py ✅ (M8: name clashes)
              sources/ awesome_selfhosted ✅ repo_search ✅ help_requested ✅ code_search ✅
    analyze/  tree.py ✅ gaps.py ✅ elsewhere.py ✅ checks.py ✅ scoring.py ✅ safe_yaml.py ✅ pr_measure.py ✅ (M6) user_evidence.py ✅ (M8)
              evidence_inputs.py ✅ spec_search.py ✅ evidence_verdict.py ✅ (M8 8d: what the agent reads, its searches, code's checks and verdict)
              apitypes/ base.py ✅ rest.py ✅ openapi.py ✅ rest_prose.py ✅     # graphql.py, grpc.py, … (later)
    llm/      base.py ✅ ollama.py ✅ openai_compat.py ✅ memory.py ✅ review.py ✅ draft.py ✅ claims.py ✅ help_requests.py ✅ (M6) evidence_agent.py ✅ pacing.py ✅ (M8 8d: the agent, and its share of the provider's tokens a minute)
    run/      pipeline.py ✅ db.py ✅ lock.py ✅ report.py ✅ sanitize.py ✅ status.py ✅ watch.py ✅ keep_open.py ✅ (M6) evidence.py ✅ (M8 8d: `docscout evidence`)
              old_timer.py ✅ (removes an earlier version's daily timer, until the next release)
    measure/  evaluate.py ✅ reclassify.py ✅ llm_eval.py ✅ bench.py ✅ claims_eval.py ✅ (M6: `docscout eval-claims`)
    hosted/   picks.py ✅ atlas.py ✅ atlas_store.py ✅ billing.py ✅ web.py ✅ search.py ✅ job.py ✅ templates/index.html ✅ (section 20)
    (M4: find/safe_fetch.py)
  tests/ ✅ 380 tests (331 and 14 skipped without the `hosted` extras and mongomock) · test_store_contract.py runs every store behavior against SQLite and Atlas · test_skills.py checks the skill's frontmatter and the API's link to it ✅ · fixtures/specs, fixtures/readmes, fixtures/labeled_repos.csv ✅ · fixtures/m6/ (M6's test set) ✅ · fixtures/m8/evidence.json (the trial's verdicts) ✅ · test_evidence_agent.py (M8 8d: the agent with a stand-in model, code's checks, the trace's shape) ✅ · test_pacing.py (M8 8d: Google's 429, and the pacer against a stand-in that counts as Google does) ✅
```

## 17. Risks

| Risk | Mitigation |
|---|---|
| **Deadline (one week; target Thu 15)** | M3 before M2; "if time allows" items cut first; M4 and M5 after the deadline |
| Discovery accuracy is low (**confirmed** for topic search) | Curated seed, per-source accuracy check in M0, classifier, health gate |
| Noisy help requests (**confirmed**) | Outreach-label or outside-author rule, deny lists, health gate |
| The local LLM is too slow on 7.6 GB of RAM (1.6 GB free on 12 Oct; the model is 4.6 GB) | `bench-llm` with apps closed; hosted or `none` as fallback; every LLM setup problem is reported with its fix, and the report works without the LLM ✅ |
| A temporary GitHub error ends a long run (**seen** on 12 Oct: one 404 crashed `discover`) | One retry on short-lived 404s; a failing repo is skipped and recorded; Ctrl+C keeps partial results ✅ |
| A PR edits a generated spec | Generated-spec check redirects the suggestion to code annotations |
| Wasted effort (already claimed, CLA, AI policy) | Claim check and requirement badges on the top 10 |
| The small local model isn't a better judge than the code (**measured** 14 Oct) | Agreement rule fixed (52% → 81% recall); measured facts in the prompt; Gemma's clearest value is writing why the docs matter, first steps and drafts. A larger hosted open-weight model is one setting away |
| Prompt injection pushes a repo up the ranking | Confidence raise capped at 0.8; code-only gates; sanitized output |
| A malicious repo targets your machine | Alias-free YAML, in-memory archives, sanitized report, safe fetcher (M4) |
| The token expires and runs fail silently | Resolved 13 Dec 2026: nothing runs by itself, and a run you start says when the token is missing or rejected ✅ |
| A slow connection makes a run long (**seen** 13 Oct) | GraphQL lists with only the fields used ✅. Until 13 Dec 2026, scheduled runs also had low CPU and disk priority, and the start notification gave the expected time |
| Code changes while the daily runs use this folder (editable install) | M2 was built in a separate git worktree. Resolved 13 Dec 2026: nothing runs from this folder by itself |
| macOS/Windows scheduler quirks (**confirmed**) | Resolved 13 Dec 2026: the daily schedule was removed, so there's no scheduler to set up |

## 18. Verification per stage

- **M0:**
  - `discover --sample 60`, you label, then `eval` shows at least 70% overall and the accuracy per source;
  - `bench-llm` reports seconds per review and peak memory.
  - ✅ 81 tests pass.
- **M1:**
  - `docscout score` on fixtures: a bare spec scores high with reasons, a vendored spec is skipped, a `DO NOT EDIT` spec suggests editing annotations;
  - `run --no-llm --limit 10` shows a score breakdown, permalink and badges for every item, with no one-person repos, API tools or bounty farms;
  - you'd act on at least 3 of the top 10.
- **M2:**
  - an injected README ends at no more than 0.8 confidence;
  - a repo that fails the gate never reaches the LLM;
  - a "code generator" verdict drops the repo;
  - `provider = "none"` still gives a full report;
  - you rate at least 7 of 10 first steps as useful.
- **M3:**
  - ✅ offline: logs it, then runs once you reconnect; a connection lost mid-run pauses it without skipping repos;
  - ✅ a cut-off run is continued and its findings reported; `kill -9` doesn't leave runs blocked (tested with a real killed process);
  - ✅ a rejected or missing token sends one alert a day; 3 failures in a row send one;
  - ✅ a quiet day writes no file; 7 quiet days send one hint;
  - ✅ the units and a test notification work through this laptop's systemd user session;
  - ✅ the unattended test: 2 days from `schedule install` with no manual starts, including a reboot and an offline period (passed 13–16 Oct, section 1).
  - The schedule was removed on 13 Dec 2026 (section 14). What still applies to runs you start stays tested: a lost connection, a cut-off run and the lock.
- **M5:** a fresh `pipx` install on a Mac and a Windows machine works (`init`, `run`, the lock); CI is green on 3 operating systems.

## 19. Later (after M5)

**Gemma for the two judgments code still makes from words** (decided 17 Oct, after the deadline):
- **Is the help request about the API docs?** Moved to M6 (section 21) on 6 Nov: of the 23 listed picks with a help request, only 5 ask for the work DocScout found.
- **Static JSON datasets** (found 6 Nov): free-llm-api-hub publishes about 30 static JSON files (no server, no parameters, no auth) and passed Gemma's review as a REST API, though most of DocScout's REST checks don't apply to it. Decide whether such projects should be listed; M6 already drops this one, since its only help request (#180, copy buttons on the API page) doesn't count.
- **Which prose lines are real endpoints?** Today patterns find them (`GET /path`, `curl` lines). Gemma would confirm which of the found lines are the project's own API endpoints, catching what the install-command rule doesn't. Prompt v3 showed Gemma copying measured facts instead of judging, so the question would be narrow (one line at a time, or a list to accept or reject), and measured before it's switched on.

Both add Gemma requests and time to every run.

Re-checking still-open items for changes (docs fixed by someone else, a PR merged); pre-contribution message drafts; learning from merged or rejected PRs; new API types (GraphQL, gRPC, AsyncAPI, OpenRPC, library/SDK docs via help requests); Up For Grabs as a seed; GitLab and Codeberg; a dashboard; Spectral lint; standalone executables.

## 20. Hosted version (16 Oct)

For writers who'd rather not run anything: no terminal, and no 6 GB of free memory, which Gemma pushed this laptop to its limit for in every comparison run. It also serves the challenge's "something someone would actually pay for".

**Built on branch `hosted`:**
- **The job** (`docscout.hosted.job`, a Render cron job; every 6 hours since M6 step 6d): the first run of the day that finds the day's main run not done runs `docscout run` with [deploy/render.toml](../deploy/render.toml), whose memory is in Atlas collections (`[storage] backend = "atlas"`); the other runs run `docscout look` (section 21). Each publishes the open picks, also after a failed run. `DOCSCOUT_ATLAS_DATABASE` points the job, the commands it starts and the website at another database, for a dry run on a copy.
- **Model:** Gemma 4 31B (`gemma-4-31b-it`) through Google's OpenAI-compatible Gemini API endpoint, on the free tier. Google lists `gemma-4-31b-it` and `gemma-4-26b-a4b-it` for the key. Under load it answered 500 or 503 to about half the requests (16 Oct), so busy answers (429, 5xx) are retried after 5, 20 and 60 s, or after the provider's `Retry-After`, and then Gemma 4 26B is asked instead (17 Oct, `fallback_model`). Only schema mode returned clean JSON; JSON mode on the 26B returned its "thoughts".
- **MongoDB Atlas** (free tier):
  - **DocScout's memory, in collections** ✅ (17 Oct; until then a SQLite file in GridFS, copied in and out around each run). Render cron jobs start on an empty machine, so everything DocScout remembers lives in Atlas:
    - `repos` (one document per repo checked), `findings` (each gap, with its details as an embedded document, so they can be queried), `runs`, `run_state`, `sweep` (the search cursor) and `counters` (run and finding numbers);
    - "the latest finding of each repo" is an aggregation pipeline (`$sort`, `$group`, `$lookup`);
    - `AtlasStore` ([hosted/atlas_store.py](../docscout/hosted/atlas_store.py)) has the same methods as the SQLite `Store`, and contract tests run every behavior against both (mongomock stands in for Atlas). The command-line tool keeps its local SQLite file;
    - why: the switch makes Atlas the store DocScout works in, not a place to park a file (for the "Best Use of MongoDB Atlas" category);
    - the first run with empty collections moves the GridFS file in (the file stays as a backup). Checked on the real Atlas in a temporary database: 695 repos, 43 findings and 4 runs in 5.5 s, and every query gave the same answers as SQLite, including the website's 25 picks;
    - a save writes only the parts of a finding's details that changed since the store read them (10 Nov). A look changes only its notes on most picks: 391 bytes of a pick's 7.4 KB, measured on the 109 listed picks, so it no longer rewrites every listed pick whole 4 times a day. The SQLite store still writes the whole JSON, and the contract tests check that both save the same details;
  - **the picks, each in two parts** ✅ (10 Nov; until then one document, `picks.current`, rewritten after each run):
    - `pick_content`: everything a card shows except what's below, stored once under a key made from the content itself (part of its SHA-256), and shared by every version of the list until it changes;
    - `open_picks`: for each version of the list, one small document per pick (about 280 bytes): its rank, its place best first (`position`) and newest first (`newest_position`, worked out when publishing), when it was last checked, its free and New labels, the fields the filters use (the job's size, whether maintainers asked for help) and the key of its content, with an index for each order;
    - each publish writes every small part and only the content that changed, then switches `picks.published` (the version shown, when, how many) to the new version in one write, so a visitor never sees two versions mixed. The version it replaced stays until the next publish, for pages being read at that moment, and older ones are deleted. Content no version uses is marked, and deleted at a later publish if it's still unused and still marked; a publish that uses it again unmarks it first (and stores it again if a clean-up deleted it at that moment), so two publishes at once can't lose each other's content. Nothing outside these two collections is ever deleted;
    - the website asks only for what a page shows: the free 3, a page of 10, a count, or the four fields the search reads (about 350 bytes a pick), joined to their content inside Atlas (`$lookup`);
    - why: every page view loaded the whole list (216 KB at 93 picks; MongoDB's 16 MB limit would come at about 7,000). The first version of the switch (10 Nov) wrote every pick whole for each version, 2.7 KB a pick 4 times a day; but a pick's rank and "checked" time change at every run while its content rarely does, so writing only what changed stays cheap as the list grows. Atlas's free tier allows 512 MB of storage, 10 GB in and 10 GB out per rolling 7 days, and 100 operations a second (checked 10 Nov). Built while the list and the number of visitors are small (decided 10 Nov);
    - measured 10 Nov on the 93 live picks: a typical publish (every pick checked again, one new pick, three measured again) writes 37 KB, against 251 KB for whole picks (6.8 times less). With the look's saves (above), a typical run writes about 80 KB instead of about 1 MB;
    - the old document is kept as it was: the first page view after deploying publishes it (as does any page view while it's newer than the published version, as after a rollback), so the site shows the same list until the job's next run;
    - checked 10 Nov: on the 93 live picks, all 52 pages tried (visitor and subscriber, search, filters, sorting, pages) came out byte for byte the same as before, rendered in memory and on real Atlas in a scratch database (dropped afterwards); the live database was only read, and its collections were the same before and after;
  - subscriptions: no names or email addresses kept.
- **Website** (`docscout.hosted.web`, Starlette and Jinja2, a Render web service). Redesigned on 16 Oct after "a wall of text": a short welcome, 3 how-it-works steps, cards with labels (language, stars, effort, docs published, help requested, not claimed, outside PRs merged), "What needs doing" and Gemma's note up front, the details folded away (`<details>`, no JavaScript):
  - every open pick, checked every 6 hours, best score first (since M6 was deployed on 6 Nov, section 21). Until then, the picks from the last 7 days: each stayed for 7 daily runs and wasn't checked again, which is how the list fell to 9 once the pool ran dry;
  - the top 3 free (5 until 17 Oct; since M6, the best 3 found in the last 7 days, topped up with older picks), the rest after a Stripe Checkout subscription;
  - subscribers can switch to newest first (17 Oct): the day it was found, then best score. Every card says when it was found, and a "New" label marks the last 24 hours;
  - subscribers can filter the list (8 Nov): by the size of the job (small, medium or big, the card's effort label) and to picks whose maintainers asked for help. They sit behind a filter icon that opens a small panel (a `<details>` element, so no JavaScript), and the active ones show under the heading as chips that remove them, with the match count; the first version, a row of controls, looked cluttered. Sorting and pages keep the filters. Visitors get no filters, since a filter would show them picks beyond the free 3. On the 93 open picks of 8 Nov: 14 small jobs, and 2 big jobs with a help request. Since 19 Nov (M8, section 23) also by the kind of work: descriptions, examples, in the code (a generated spec) or a docs page;
  - each card says what could slow a writer down (19 Nov, M8): a project that's slowing down (an amber chip, and the numbers under "Before you start"), one person making nearly every commit, a much bigger project with the same name, and a help request that's assigned or waits on other issues;
  - anyone can search by what a project is about (8 Nov; [hosted/search.py](../docscout/hosted/search.py)): a plain form under the heading, so still no JavaScript. Subscribers get the matching picks, with sorting, filters and pages kept; visitors get how many match and the free picks among them ("25 of 92 match, 1 of them free"), a nudge to subscribe that gives nothing away. A search that finds nothing suggests the kinds of project with the most picks. The rules:
    - it looks through each pick's name, description, GitHub topics (published with each pick since 8 Nov, so they're searchable after the first run with this code) and language; not Gemma's note, which is about the docs;
    - every word must match; plurals match simply; a word of 5 letters or more also matches longer words that start with it ("photo" finds "photography"; "java" doesn't find "javascript"); words every pick shares ("api", "rest") are ignored;
    - a word naming a kind of project expands to the words its projects use: "ai" also finds `llm`, `rag` and `machine-learning`; 19 kinds, from AI and blockchain to healthcare. Words a project uses rather than is about stay out of the lists, tried on the 92 picks of 8 Nov: "docker", database engines, "dashboard", "raspberry pi", bare "streaming" (an AI gateway's streamed answers matched "media") and "orchestration" (AI agents matched "devops"). On those picks: AI 25, media 13, storage 10, DevOps 9, monitoring 9, blockchain 1;
    - in memory, not Atlas Search (decided 8 Nov, kept 10 Nov when the picks were split in two): a search reads the four searched fields of every pick (about 350 bytes each, joined inside Atlas), then asks for the page's picks by name. Atlas Search would add typo tolerance and relevance ranking the list doesn't need yet, and tests that mongomock can't run. Worth revisiting once the list is in the thousands, when a search would read about 3.5 MB at 10,000 picks; only `search()` and the website's search branch would change. An Atlas Search index updates a moment after each write, so where the searched fields live is decided then;
  - the paywall is enforced on the server, so the page holds only what the visitor may see;
  - the API (16 Nov, section 22): every open pick as JSON, free and without a key for now, so it bypasses the paywall while payments are in Stripe's test mode. It takes the website's filters, `work` among them since 19 Nov, and each summary has the kind of work and why a project looks slowed;
  - subscribers page through the list, 10 picks a page (server-side pages: infinite scrolling would need JavaScript);
  - picks someone may already be on go below the rest (17 Oct), because every pick is checked for claims again each day (section 10). Since M6, only when the unclaimed work is under 5 operations or endpoints; otherwise the card says "Partly claimed" with the work left;
  - each card's "What needs doing" names the biggest gap (17 Oct; it was the first one, so statewave showed "2/19 endpoints have no description" instead of "19/19 endpoints have no response example");
  - the page states Gemma's role plainly: it reviews every candidate and turns away the ones that aren't real apps with an API, which raised precision from 76% to 85%.
  - no JavaScript, and a Content-Security-Policy that allows no scripts;
  - text escaped, and links only to GitHub URLs DocScout trusts. They open in a new tab (5 Nov), so the list stays where the reader left it.
- **Subscriber pass:** an HMAC-signed, HttpOnly cookie for 31 days, issued only after Stripe confirms the session is complete and paid.

**Decisions:**
- **Render, not DigitalOcean.** The $50 Hacktoberfest credit covers it. DigitalOcean's cheapest fit was about $48 a month, and signing up asked for more than the plan. On Render:
  - the cron job is the agent's runtime ("your project's AI runtime");
  - the website is "an agent's front end".
- **Google AI Studio for Gemma.** It's free with no card, and it's Google serving Gemma. DigitalOcean's Inference also serves Gemma 4 ($0.18 / $0.50 per million input / output tokens), but the account wanted a charge. OpenRouter (`google/gemma-4-31b-it:free`) is the fallback: one setting.
- **Price: $2 a month, not weekly** (17 Oct; it was $3). Card fees (about $0.30 plus 2.9% per charge) leave about $1.64 of $2, and weekly billing would pay the fixed fee four times.
- **3 free picks** (17 Oct; it was 5). Render's first runs found 3 picks per 60 repos, so with a list of 10–20, 5 free would have given away a quarter to half of it. A writer needs only one project at a time. The free 3 are the top scores at that moment, so they change when better picks arrive.
- **Bigger runs on Render** (17 Oct): up to 200 repos, 30 reviews and 30 new picks a run ([deploy/render.toml](../deploy/render.toml)). The defaults (60, 11, 10) were set for a laptop's memory and time. They're caps: Gemma only reviews the projects that pass the code checks, and the new-picks cap equals the review cap, so every accepted project is published the same day.

**Cost:**
- Render: a cron job (billed per second, $1 minimum a month) plus the web service. Use the paid plan during judging so visitors don't wait about a minute for a sleeping free service; switch to free after.
- Gemma and Atlas: $0 on the free tiers.

**Prize categories it genuinely uses:** Render, Gemma and MongoDB Atlas. The .tech domain category was dropped: the promo code was no longer available (16 Oct).

**Rehearsal (16 Oct), on this laptop against the real Atlas and Stripe test mode:** 42 picks published; 5 shown free; Checkout opened and the test card paid; the return link unlocked all 42. Atlas recorded the subscription with Stripe's IDs only (no email).

**First runs on Render** (60 repos each, before the bigger runs):

| Run | Checked | Reviewed by Gemma, all accepted | Time | GitHub requests |
|---|---|---|---|---|
| 16 Oct, 23:08 UTC (started by hand) | 60 | 3 | 6 min | 197 |
| 17 Oct, 04:15 UTC (scheduled) | 60 | 3 | 7 min | 216 |

In the first run, 16 of the 60 passed the health checks. Render started with an empty memory. The rehearsal had published picks from a database on this laptop without saving that database to Atlas, so Render's first run replaced the 42 rehearsal picks with its own 3.

**The candidate pool ran dry by 24 Oct** (found 5 Nov). The runs of 17–23 Oct checked the full 200 repos and published 5–15 picks each, and the 7-day list grew to about 70. By 24 Oct DocScout had checked about 3,000 repos: every awesome-selfhosted app in the star range (1,115) and every page of the 24 repo-search slices, each gone through 2–4 times. A checked repo isn't checked again for 90 days (`recheck_after_days`), so since 25 Oct a run finds only the repos new to its sources: 9–152 (about 50 on average) instead of 200, and 0–3 new picks. The older picks left the 7-day list, which fell to 9 on 5 Nov. Nothing was deleted: the picks are still in Atlas. Decided 6 Nov: open picks stay listed and are kept true (M6, section 21); more sources come after it.

**Code search added** (10 Nov, after only 3 picks were added on 9 Nov; section 8, source 4). Of the 3,520 repos checked by then, awesome-selfhosted gave 1,116 (44 of the 93 listed picks), repo search 1,910 (39) and help requests 494 (10). Checked live and read-only on 10 Nov: the first pages of the 16 queries gave 1,436 repos new to DocScout, and 191 passed the cheap checks, which now cost nothing. Of a random 40 of those 191, run through the full checks without Gemma: 18 have fewer than 2 committers in 90 days, 2 no merged outside PR, 4 no reportable gap, and 16 a spec with gaps, 11 of them scoring at least 25 (`min_score`). So a main run, with about 150 of its 200 repos from code search, should reach Gemma's 30-review cap; how many Gemma accepts is open, since code search also finds libraries, SDKs and clients (flask-security, an iOS app). Each full check took 5–8 s, so the main run grows by about 20 minutes. Deeper in the results fewer pass the cheap checks: 4–5% of new repos with an `openapi.yaml` under 1 KB, 8% at 2 KB and at 20 KB (200 each, 10 Nov), so the queue starts with the largest files, and a run reads about 25–35 pages, up to 4 minutes of waiting for code search's 10 requests a minute. With the splitting, all of the about 380,000 results can be reached, enough for months at about 150 full checks a run. Big projects (405 turned away for their size) stay off for now. Live from 11 Nov: the five main runs to 15 Nov checked 131–177 repos each, Gemma reviewed 28–30 (its cap is 30) and 21–27 new picks were added each day, so the website listed 216 picks on 15 Nov, up from 93. A main run now takes 1½–2¼ hours, not the 20 extra minutes estimated.

**⏳ Still to do:**
- ✅ Gemma 4 31B on the 58 labels: 85% precision, 90% recall (section 2);
- ✅ deployed: the public GitHub repo, the Render Blueprint, Atlas access for Render;
- a real end-to-end test payment on the live site, in test mode;
- before real payments (after the deadline): subscribers are recognized only by a signed cookie in their browser, so they lose access on another device or after clearing cookies; renewal doesn't extend the 31-day pass, and cancelling doesn't end it early. A "restore access" step through Stripe's customer portal, and passes that follow the Stripe subscription's status, fix all three;
- after the deadline: check published projects again, so one that still has the gap and isn't claimed stays or comes back: now M6 (section 21).

## 21. M6: open picks stay listed, and stay true (planned 6 Nov)

The website's list fell from about 70 picks to 9 (section 20), because a pick leaves after 7 days and a listed project is never checked again. Listing every open pick fixes the count, but only if every card stays true. Checking all 120 listed picks on 5–6 Nov found four ways a card goes wrong.

### What the checks found

| The card says | What was true (5–6 Nov) | How it was checked |
|---|---|---|
| ⚠ Someone may be on it (15 picks) | **None holds up.** 7 of the 14 flagged PRs are closed, but their claims are still shown, because claims are checked only in a pick's first 7 days. The 7 still open fix none of the measured gaps: they're features and fixes that edit the spec for their own changes. wildduck's adds 11 operations, none documented; devtrack's removes 2. The comment "claims" are offers on issues about something else (docling: a code fix), on issues since deleted (stellar_Earn) or closed (agora), on a deleted repo (Stellar-MarketPay), or not offers at all (holographic-memory) | Each PR's spec measured before and after, with DocScout's own scorer; comments read |
| Maintainers asked for help (23 picks) | **Only 5 ask for the work DocScout found** (OpsiMate, zowe, agora, Drix10, QualityOnDemand). 8 ask for other API-docs work (three outdated statements, Tauri commands instead of the REST spec, a Node.js library reference), and 10 aren't about API docs (a licence badge, code bugs, a new provider, Go doc comments, copy buttons on a docs page). Labeled 6 Nov, the 6 borderline ones by you ([tests/fixtures/m6/help_requests.json](../tests/fixtures/m6/help_requests.json)). 8 of the 25 issues are now closed or deleted | Every issue read in full |
| The gap's numbers | The measured docs file changed for **51 of 106** picks within 2–3 weeks, and 2 files are gone. Measured again, the work needed grew for 30 of 48 specs (new endpoints without docs), stayed the same for 13 and shrank for 4. None of the 4 gained a request or success example: devtrack and openreader removed operations, and OxiCloud (232 → 78 operations needing work) and open-wearables (136 → 91) added one example to a shared error response that every operation refers to (next row) | The file's version when found and now; changed specs measured again |
| "N operations have no request or response examples" | **Too lenient.** The check counts an example anywhere in an operation. Of the 12,315 operations in 87 spec picks, 582 have examples only on error responses, usually one shared error message (OxiCloud 217, open-wearables 118, Inventoros 79), and 300 only on a parameter, like `limit=10`. Neither shows what a call takes or what it returns. Counted the way a reader needs (below), 10,988 of the 11,717 operations that return something have no success example, and 3,733 of the 4,179 that take a request body have no request example | Where each example sits, in every spec pick |
| The project | 1 repo deleted, 1 renamed, 4 with no push for 30+ days (2 of them past 50) | One batched GraphQL check |

What this means:
- **Keeping picks is sound.** Gaps don't close within weeks: none of the 48 changed specs gained a request or success example, and projects add endpoints faster than they document them.
- **Measuring has to count the right examples**, or a shared error example looks like hundreds of documented operations, in the gap check and in PR measuring alike (3).
- **The card must be checked again:** claims and help requests change daily, and the numbers drift.
- **Gemma can't be asked on every change.** 60 of the 119 live picks had an open PR updated in the last day: about 60 questions a day now and 500 at 1,000 picks, beyond its free tier. Measuring a PR needs no question.

### Goal and exit check

Every listed pick is still open, and every line on its card was checked recently: claims, help requests and whether the project exists, within 6 hours; the gap's numbers, within 6 hours of the docs changing; the health checks, within 7 days.

- **Claims:** at most 1 wrong of the 15 claimed picks of 6 Nov (today none holds up), and every real claim in the test set found.
- **Help requests:** at least 21 of the 23 agree with your labels, and none of the 10 that aren't about API docs counts.
- **No listed pick** whose repo is deleted, archived or without a push in 60 days, and no card that shows a closed issue as a help request.
- **A new PR or offer** on a listed pick shows on its card within 6 hours.
- **Every open pick is listed** once the backlog is cleared.
- **The daily run takes at most 10 minutes longer** at today's 120 picks, and each of the other runs at most 5 minutes.

### How it works

**1. A pick stays listed while it's open.**
- No age limit on the website (`[picks] keep_open`). The laptop keeps its daily reports and "Still open from earlier" lines.
- A pick leaves the list when:
  - the work left falls below the size cutoff (5): it goes back into the normal pool, to be checked again after 90 days like any repo, with the reason "docs fixed";
  - the project fails the health checks: back into the pool, reason "went quiet";
  - the repo is deleted or made private: "ignored", reason "repo gone".
- A renamed repo keeps its pick under the new name. If the new name is already in the memory, the two records merge, so the project isn't listed twice.
- Each card shows when it was found and when it was last checked: "Found 20 Oct · checked 2 hours ago".

**2. A look at what changed, every 6 hours: one request per 30 picks** (60 until 15 Nov).
- One GraphQL request asks, for each pick: its current name, whether it's archived, its last push, the version of the measured docs file, its open PRs (how many, and the latest update), and each help-request issue's state, update time and comment count.
  - 15 Nov: three runs had failed (11, 14 and 15 Nov) when GitHub answered the look's first request with something that wasn't JSON, which stopped the run. Timed that day on the 190 listed picks: a request for 60 picks took GitHub 10–12 s, at its time limit, and the first try came back as a 502 with an HTML page; 30 picks take about 5 s. So a request asks about 30 picks, and an answer that isn't JSON is asked again (after 2 and 4 s), then counts as a GitHub failure like a 502: the batch is split, and picks GitHub still can't answer for wait for the next look.
  - Checked 6 Nov: 120 picks in 2 requests and 19 seconds, 1 point each of the 5,000 an hour. Renames are followed, and a deleted repo or issue fails only its own part of the answer.
- The answers are kept with the pick (`details.watch`) and compared with the last look:
  - docs file changed: measure it again in this run;
  - PRs or comments changed: check claims in this run;
  - a help-request issue closed or deleted: off the card, and the score's bonus recomputed;
  - repo renamed, archived or gone: as in 1;
  - nothing changed: no further requests.
- Prose docs span several files, which the look can't see, so the weekly re-check covers them (3).

**3. The re-check** ✅ (built 6 Nov as one check, [run/keep_open.py](../docscout/run/keep_open.py)).
- A re-check runs the checks a new candidate gets: health from GitHub now (licence, stars, committers, outside merges), then the docs measured again by the same code that found the gap. It runs in the run that spots a docs change (within about 6 hours of it), the first time a pick is looked at under M6, and at least every 7 days. If more are due than the run's cap allows, the rest wait for the next run. The look itself covers pushes and archiving.
- A pick whose docs got fixed (no gap, or less than the size cutoff left), that fails the health checks, or whose docs may be elsewhere with no help request that counts, leaves the list.
- The pick keeps its found date, its Gemma review and its place in the list. The new numbers replace the old ones, and a short history is kept (`details.history`: date, operations needing work, score).
- When the numbers move by a fifth or more, Gemma rewrites why the docs matter and the first steps, which quote the numbers.
- The measuring itself changes (confirmed 6 Nov, "Measuring changes" at the end of this section): examples are counted the way a reader needs them, so a shared error example can't look like hundreds of documented operations, and two gaps DocScout missed are counted, fields without descriptions and error bodies.

**4. Claims are per gap, and PRs are measured.**
- Each gap gets a stable key, stored with its finding: `description`, `parameters`, `fields`, `request_example`, `response_example`, `success_schema`, `errors` and so on for specs; `request_example`, `response_example`, `status_codes` and so on for prose.
- **An open PR that changes the measured docs file:** DocScout measures the file in the PR against the version the PR started from (the merge base, so later changes on the main branch aren't credited to the PR). The PR claims the operations that need work before it and not after it.
  - Operations it adds or removes don't count, and neither does progress inside an operation that still needs work: osk-backend #356 describes one parameter of an operation whose others are still undescribed.
  - Checked 6 Nov on all 14 flagged PRs, including PRs from forks.
- **A PR that doesn't change the measured file** can't claim its gaps, when the spec is hand-written.
- **Generated specs** (11 of the 91 spec picks): the real work happens in code annotations, so Gemma judges the PR, one gap at a time.
- **Offers in comments:** Gemma judges them, one gap at a time, and only on help requests that ask for this work (5). An offer counts for 30 days from the person's last comment on the issue (today: 3 months), so a new comment from them restarts the 30 days. Once their PR for the issue appears, the PR is measured instead. After 30 days of silence the offer stops counting, but the card still mentions it, so a writer can ask whether they're still on it.
- A PR is measured again only when its head commit changes.
- **The work left** is the work on the main branch, minus what open PRs fix, minus the gaps that live offers cover. A pick goes below the rest only when the work left is under the size cutoff. Otherwise it keeps its place, with one line per claim: "PR #2667 removes 2 operations; the other 133 still need work."

**5. Help requests must ask for this work.**
- **Bounty programs are filtered by code first:** labels and bots such as Stellar Wave and `drips-wave[bot]` go into a setting, like today's bounty labels. Their issues aren't help requests, and their applicants aren't claims.
- **Gemma reads each issue** (title, labels, the start of the text) next to the gaps, and answers one of three ways, with a quote that code checks is in the issue:
  - **asks for this work:** the score bonus, "Maintainers asked for help" and the looser health check; it can make a "docs elsewhere" pick listable, and its comments are read for claims;
  - **other API-docs work:** shown as a related issue, with none of the above;
  - **not API docs:** not shown.
- A "docs elsewhere" pick has no measured gap, so there "this work" means work on the project's API reference.
- Features of a docs site (copy buttons, search, styling) aren't API-docs work, even on the API page (free-llm-api-hub #180).
- The looser health check still runs before Gemma. If Gemma then says the issue doesn't ask for this work, the repo must pass the normal thresholds, from numbers already fetched.
- Each issue is asked about once, and again only when its text changes.
- **Each request's text is read before Gemma is asked** ✅ (fixed 8 Nov). On the website, the look runs asked about listed picks' requests without fetching their text, so all 41 requests on the site were judged from title and labels alone; the test set, which has the text, didn't show it. writerslogic/warm #10, "Node.js API reference with usage examples", counted as a request for the REST spec's missing examples; its text asks for the Node.js library's ~40 methods, which is other API-docs work. Now a request without its text is fetched first (one GitHub request each), and the new text makes it due, so every listed pick's requests are asked again within the runs' Gemma caps.
- **Bug reports are filtered by code too** ✅ (8 Nov): a title in the conventional bug form ("bug(api): …", "fix: …", "[Bug] …", but not "fix(docs): …") marks a code fix, whatever Gemma answers. Gemma read docling-pipelines #296 ("bug(api): document-libraries routes deviate from their OpenSpec") as docs work in every live run, though it asks for the code to match the spec; two people had split the fix, while the card showed it as a help request nobody had claimed. A reworded question got #296 right on the test set but not with the live pick's context (3 of 3 asks still "this work"), and agreement on the test set fell to 20 and then 16 of 23 (partly the busy 31B handing questions to the 26B), so the question stayed as it was. On the test set the rule matches 2 issues, both labeled code bugs; on the 93 listed picks of 8 Nov only #296, so docling-pipelines leaves the list on the next run. The "bug" label isn't used: 2 of the 5 requests for this work carry it.

**6. The website.**
- **Free:** the best 3 found in the last 7 days, topped up with older picks when the week has fewer. **Subscribers:** every open pick, best first or newest first.
- Every card says "Comment on the issue, or open one, before you start". That's how the next writer, and DocScout, see someone is on it.
- "Picks from the last 7 days" becomes "every open pick, checked every 6 hours", on the page and in the paywall text.

**7. Runs: when, what, and their limits.**
- **The cron job runs every 6 hours** (04:15, 10:15, 16:15 and 22:15 UTC) instead of once a day. It's one schedule in render.yaml, so there's no second cron job and no second $1 monthly minimum.
- **The daily run** is the first run of the day (UTC) that finds the day's work not done, normally the 04:15 one. If it fails, the next run tries again, instead of waiting a day as now. It:
  1. looks at every listed pick;
  2. acts on what changed, within caps: up to 40 gap checks, 40 claim checks, and 30 Gemma questions for claims, help requests and rewrites (`[llm] checks_per_run`);
  3. runs the 7-day health checks that are due;
  4. finds new repos with the GitHub budget left, then Gemma reviews them, as today.
- **The other three runs** only look, act on what changed with smaller caps (20 gap checks, 20 claim checks, 10 Gemma questions), and publish the picks again. Most claims need no Gemma question, since PRs are measured.
- **A run still going** when the next one starts: the new run sees it in the memory and stops at once.
- **Within a cap**, the picks free visitors see go first, then the newest. The rest wait for the next run, and each card says when it was last checked.

Projected from the 6 Nov checks, per day:

| Listed picks | Looks | Claim checks | Gap and health checks | Gemma questions | Added time |
|---|---|---|---|---|---|
| 120 (today) | 4 × 4 requests | about 60 picks, in about 6 requests | about 3 gap checks and 17 health checks | about 5 | 5–10 min in the daily run, about 2 min in each of the others |
| 1,000 | 4 × 34 requests | about 500 picks, in about 50 requests | about 25 and 140 | up to 60 (the caps) | 45–60 min in the daily run, most of it Gemma's 30 questions; 5–15 min in each of the others |

**8. Laptop and website.**

| Setting | Laptop | Website |
|---|---|---|
| `[picks] keep_open` | off | on |
| `[checks] measure_prs` | on | on |
| `[checks] help_requests_by_gemma` | on (about 50 s a question on `e2b`) | on |
| `[llm] checks_per_run` | 5 | 30 in the daily run, 10 in the others |
| `[picks] look_every_hours` | off (the laptop doesn't keep picks) | 6 |

Each is a switch, so a problem on Render is fixed in deploy/render.toml without undoing code.

**9. Stored data.** Everything new lives in a finding's details (`watch`, `history`, per-gap `claims`, Gemma's `help` answers) or its gaps (the keys), so the SQLite file needs no migration. A rename moves the repo record to the new name in both stores, and the contract tests run each new behavior against both.

### Build order

Each step can ship on its own.

| Step | What | Exit check |
|---|---|---|
| **6a. Test set** | The 23 help requests and 15 claimed picks labeled from their full text (first pass done 6 Nov; you label the 6 borderline ones). **Real claims too:** all 15 claims of 6 Nov are wrong, so a check that never flags anything would pass a test set made only of them. Real ones are rare, since none of the 48 changed specs gained a request or success example. So the set uses open-wearables PR #1976 (merged 4 Nov: error responses documented for 32 operations, plus one shared error example that must not count as 119 examples), real offers placed next to a gap they match, and made-up cases. Small specs, before and after, kept as test fixtures. ✅ Built 6 Nov: [help_requests.json](../tests/fixtures/m6/help_requests.json) (25 issues) and [claims.json](../tests/fixtures/m6/claims.json) (the 15 flagged picks, 21 comments with names replaced, 3 PRs on a generated spec; 8 real claims to find) | Labels agreed: help requests ✅; claims ⏳ your review |
| **6b. Help requests** | ✅ Built 6 Nov: the bounty filter, Gemma's question ([llm/help_requests.py](../docscout/llm/help_requests.py)) and its effects (bonus, activity check, listing, claims, drafts, cards), the health-check order, and `docscout eval-claims`. Existing picks' requests are asked about once, up to `[llm] checks_per_run` a run. **When deployed**, of the 23 listed picks with a help request: 3 keep it (OpsiMate, zowe, Drix10), 11 stay listed without the bonus and the line, and 9 leave the list, since their docs may be elsewhere and their only request doesn't count (sciencediscovery and solongate are on the site now) | ✅ Passed 6 Nov with Gemma 4 31B: 21 of 23 picks agree; the 2 misses (bernstein, atom) are C answered B, which don't count either way; none of the 10 C picks counted; every quote found; 53 s a question on the free tier. The first try reached 18 of 23: Gemma counted requests about another API (Tauri commands, a Node.js library) because the question didn't say which spec the gaps were in, so it now names the measured spec and its file. The categories in the prompt were written with these labels in view, so the result is optimistic: new help requests are checked as they come (6e). In the 6d dry run, Gemma answered docling #296 (labeled C, a code bug) as this work, so a pick that should leave stays. Fixed 8 Nov by a code rule for bug-report titles (section 21, 5), after a reworded question didn't hold |
| **6c. Claims per gap** | ✅ Built 6 Nov: the measuring changes (section 9), gap keys, measuring PRs ([analyze/pr_measure.py](../docscout/analyze/pr_measure.py)), per-gap questions for comments and for PRs on a generated spec, the 30-day offer rule, and "Partly claimed" with the work left on cards (section 10). On six large specs the new rules match the 6 Nov script (OxiCloud: 204 of 204 operations without a success example) and take up to 8 s for a 1.9 MB spec, mostly parsing. **When deployed,** new picks are measured with the new rules; listed picks keep their numbers until 6d measures them again, but their claims are checked the new way on the next run | ✅ Passed 6 Nov: the 14 flagged PRs, measured under the new rules on GitHub as it is now, fix no measured gap (7 change the measured file, 7 don't). Gemma 4 31B found all 8 real claims in the test set, each with exactly the right gaps, and made 1 wrong one: an offer to fix code on docling #296, an issue that 6b keeps it from reading in a run |
| **6d. Open picks stay listed** | ✅ Built 6–7 Nov: the look every 6 hours ([run/watch.py](../docscout/run/watch.py)), re-checks, leaving the list, renames, caps ([run/keep_open.py](../docscout/run/keep_open.py)), the free 3, card dates and wording, `docscout look`, the job's main and look runs, and `DOCSCOUT_ATLAS_DATABASE` for a dry run. The first passes found three problems, all fixed: GitHub timed out on one 60-repo look (a failed batch is now split, and a pick it can't answer for waits); parsing large specs with the pure-Python YAML parser took most of a 76-minute run (libyaml and the JSON parser now, 4.5 times faster on an 838 KB spec); and PRs inactive for 90 days counted as claims (they don't now, as Gemma's old prompt had it). "Partly claimed" now shows only when a claim takes an operation off the work left | Dry run 6–7 Nov on a copy of Atlas, without new searches: 10 runs. The backlog of 120 picks was through its first checks by the 7th; 96 stay listed (8 on the site before), 24 leave, each with a reason (in the 7 Nov summary). Settled look runs take 1–3½ minutes; the main run's addition is estimated at 6–8 minutes (a look, plus about 14 weekly re-checks a day). The first runs after deploying take longer while the backlog clears: about 30 minutes for the first main run, then 2–13 minutes per look. ✅ You agreed with the reasons for all 24 (7 Nov) |
| **6e. Docs and launch** | The README, the public skill (claims per gap, help requests, bounty programs) and this plan; deploy, then watch 3 days of runs. You label the next new help requests as they arrive, a check of 6b's question on cases it wasn't written with. ✅ Deployed 6 Nov: the first M6 run (a main run, 23:59 UTC) took 18 minutes and the 7 Nov main run 20, both without errors; after them, 66 open picks were listed and the rest waited for their first re-check. ✅ 7 Nov: the README (a section on the website, the measuring and claim rules, `eval-claims`, the website's settings) and the public skill (help requests sorted three ways, bounty programs, the example and field rules, measured PRs, the 30-day offer rule, the work left); the dry run's database deleted from Atlas | ⏳ 3 days of clean runs (7–10 Nov), Gemma within its caps; ⏳ at least 9 of the next 10 new help requests answered as you label them |

- **Why this order:** each step goes live when it's done. 6c reads comments only on help requests that pass 6b. 6d brings the list back, and comes after 6b and 6c, so the picks that return carry correct claims and help requests (confirmed 6 Nov).
- **Tests:** unit tests for each part (recorded GraphQL answers, the PR fixtures, the merge rule, caps and priorities, the cards) and contract tests for both stores. `docscout eval-claims` measures Gemma's two new questions on the test set: live, never in the test suite, like `eval --llm`.

### Risks

| Risk | What limits it |
|---|---|
| Gemma's new questions are no better (prompt v3) | The test set first; narrow questions; quotes checked by code; each a switch |
| A PR restructures the spec (split files, moved `$ref`s), so measuring misreads it | Only operations in both versions count; if the PR's spec doesn't parse, Gemma judges it |
| A spec over 2 MB | The same cap as today; such a PR is judged by Gemma |
| Gemma busy or down | Caps, the 26B fallback, and "not checked yet", never a guess (as today) |
| A run cut off midway | Each check saves as it goes; the look's answers are saved only after they've been acted on |
| Two runs at once | A run still going makes the next one stop at once |
| More writers see the same pick | "Comment before you start"; claims checked every 6 hours |
| The list grows long | The look for changes and caps; pages of 10; filters for the size of the job and help requests, and a search by what the project is about or its language (8 Nov); each pick in Atlas as a small part per version and its content stored once, so a page loads only what it shows and a run writes only what changed (10 Nov) |

### Decisions (confirmed 6 Nov)

1. The free 3: the best from the last 7 days, topped up with older picks when the week has fewer.
2. Offers without a PR count for 30 days from the person's last comment on the issue.
3. A pick goes below the rest only when its unclaimed work is under 5 operations or endpoints.
4. Gap checks in the run that spots the change; health checks every 7 days.
5. The laptop gets 6b and 6c, not 6d.
6. The order: 6a to 6e, so the list comes back with correct claims.
7. Looks for changes every 6 hours, not once a day.
8. Examples in two lines, counted the way a reader needs them (below).
9. Field descriptions counted, and error bodies counted in the error line (below).

### Measuring changes (confirmed 6 Nov, built in 6c)

Measured on 6 Nov on 87 spec picks, 12,315 operations.

**Examples, in two lines,** as the prose check already does:
- **Request example**, for operations that take a request body: "3,733 of 4,179 operations that take a request body have no request example".
- **Response example**, for operations that return something, which is all but empty answers like 204 No Content: "10,988 of 11,717 operations have no example of a successful response".
- So a GET that returns a list needs only a response example; a POST that sends JSON needs both; a DELETE that answers 204 needs neither. For a GET, the request is the address and its parameters, which the parameter line covers.
- Examples on parameters (`limit=10`) or on error responses count for neither line.
- Most picks' example gaps grow: wppconnect-server, the top free pick on 6 Nov, goes from 9 of 158 operations without examples to 156 of 158 without a success example; OxiCloud from 18 of 235 to 204 of 204.

**Fields without descriptions,** a new line: "2,140 of 3,400 fields have no description (e.g. `User.status`, `Order.total`)".
- It counts every field a reader sends or gets back: in request bodies and in success and error responses, including nested objects and array items, and each field once, even when many operations share it. Fields of schemas no operation uses don't count.
- Parameters keep their own line ("operations with parameters without descriptions"), so between the two lines, everything a reader sends or receives is covered.
- On 6 Nov, 21,338 of the 43,838 top-level fields in the picks' shared schemas had no description (48%). At least half were undescribed in 52 of 77 picks, and all of them in 9. The full count, nested and inline fields included, is measured in 6c.
- An operation whose request or response fields lack descriptions needs work, so it counts toward the gap's size.

**Error bodies:** an operation documents its errors only when at least one of its error responses describes its body. 2,855 of the 8,495 operations that list error responses don't.

**Not added:** request bodies without a schema, which only 10 of 4,168 are.

**Weights,** still out of 100: description 20 · parameters 10 (was 15) · fields 10 (new) · request example 7 and response example 8 (were "examples", 15) · success schema 10 · errors 10 · overview 10 · security schemes 5 (was 10; usually one or two sentences of work) · tags 5 · servers 5.

The public skill gets the same rules (6e). The comparison rounds keep the numbers measured at the time.

**Not in M6:** more sources, the other answer to the dry pool (code search added 10 Nov, section 20); a way for subscribers to restore access (section 20). The language filter once listed here is covered by the search (8 Nov): "go" or "python" finds the picks in that language.

## 22. M7: a contribution skill and an open API (16 Nov)

**Where it came from.** In November one of DocScout's picks led to a docs issue that the maintainer approved the same day. What convinced them was evidence: past issues where users lost time, or maintainers spent time answering, because the API reference didn't say something. Each was checked against the reference as it was when the issue was filed, and the writer caught four claims that went further than the evidence. The pick was later dropped, because the project only works by breaking another platform's terms (an unofficial client of a consumer app), and neither DocScout nor the agent that recommended it had raised that. The idea that followed: let anyone's AI agent go through DocScout's picks, suggest the best fit, and help draft an issue backed by checked evidence.

**A skill first, an MCP server only if people ask** (decided 16 Nov):
- most of the value is the method (what counts as evidence, how to check it, how to write the issue), and that's what a skill holds; an MCP server could carry it only as a prompt, which clients show unevenly;
- the evidence step needs an agent with GitHub and shell access, which is where skills work;
- the data needs a server either way, so a JSON endpoint in the website serves the skill now, and an MCP server later would be about two tools over it.

**The API** ([hosted/web.py](../docscout/hosted/web.py)):
- `GET /api/picks`: open picks, best first, 50 a page (`limit` up to 100), each with a summary and a link to the whole pick, with the website's choices: `q` (the website's search), `size`, `work` (the kind of work, since M8 step 8b), `help=1` and `sort=latest`. On every filter, search and order tried in the tests, it gives the same picks as a subscriber's page;
- `GET /api/picks/{owner}/{repo}`: one pick with every field the website shows; `GET /api` describes them;
- free, read-only and without a key for now (decided 16 Nov). That bypasses the website's paywall, which costs nothing while payments are in Stripe's test mode, since anyone can unlock every pick with the test card anyway. Before real payments, the API needs a key or goes back to the free 3. The website is unchanged;
- it reads the list from Atlas once per published version and serves every request from that copy, so heavy use can't drain Atlas's weekly transfer; a choice it doesn't offer gets a 400 that names the ones it does.

**The skill as built** (`propose-api-docs-contribution`, [its last version](https://github.com/Tammibriggs/doc-scout/blob/ca558a27ac710cd99f6bcaa050bf76e277e0579e/skills/propose-api-docs-contribution/SKILL.md); merged with the public skill on 14 Dec, below), in five steps since 19 Nov (four when built), with the writer deciding after the shortlist, the recommendation and the draft:
1. shortlist picks through the API, with docs published as pages by default, asking what kind of work the writer wants (19 Nov);
2. rule out projects that only work by breaking another platform's terms, that someone is already on (including a maintainer-approved plan, which DocScout doesn't count yet), or whose requirements or own rules the writer can't meet; check the gap is still there, where the fix goes, what readers see, and the project's prospects (the last three added 19 Nov);
3. gather evidence for every candidate left, before recommending (until 19 Nov, only for the pick the writer chose): search the repo's issues for what the gap names; an issue counts only if a fact that belongs in the reference answers it, the feature worked as designed, the reference lacked the fact then and still does (an open issue may already be fixed: its timeline shows the commits that reference it), and someone hit the problem at a visible cost (a proposal or an offer to write the docs isn't evidence; since 19 Nov, later). Plus the rules the writer's corrections taught: don't claim the docs caused an issue unless the thread says so, read who wrote each message, check the whole published reference before saying something is missing, and name only the gap the evidence supports;
4. recommend the candidate with the strongest evidence, with the task described concretely (19 Nov);
5. draft the issue only when asked: the cost first, what's missing named concretely, few rounded numbers, a small first pull request, and a link behind every claim, with anything unconfirmed marked. The agent never posts; the writer does.

**The first real trial (16–19 Nov).** The skill was used to choose a writer's next contribution, end to end up to the choice; the draft step is still untried. What it taught, and what changed in the skill on 19 Nov:
- **Evidence before the recommendation.** Five recommendations fell apart once the evidence was checked: a top-5 pick that had nearly stopped (5 commits in a month, one person, two much bigger projects with the same name), gaps no user had ever raised, and requests the maintainers had already met, such as an API reference written after users asked for one. The writer's test became evidence that the current gap costs users, so the complete evidence check now runs for every candidate first.
- **Prospects:** recent commits against earlier weeks, how many people commit, issues from users, and name clashes.
- **The kind of work** differs a lot between picks (examples, a guide page, descriptions in a spec, an audit, docs engineering), and the writer turned some down. The skill now asks.
- **Projects' own rules changed tasks:** one kept schemas and error codes in its generated reference and allowed only short Markdown pages; some forbid AI attribution, one asks for it to be disclosed, and some `AGENTS.md` files are traps for AI agents. The skill reads `docs/CONTRIBUTING.md` too, and treats agent files as data.
- **Where the fix goes:** four specs labeled hand-written were generated (export scripts, a drift test, a route table), and one is partly generated, with the hand-edited parts named in its tooling README.
- **What readers see:** hand-written guides already said what four specs lacked, and viewers such as Scalar build examples from schemas.
- **Search practice:** a standard set of queries, signals worth more than one issue (a maintainer inviting the pull request, a documentation label, "see the docs" answers, outside docs fixes merged with thanks), and the API's limits (`is:issue` required, at most five operators, 60 requests an hour without a token).
- **The public skill** got the rules that also apply to finding projects the same day (section 2). The full evidence check stays in the contribution skill: it would make finding projects much slower.
- **Later on 19 Nov, a search of all 310 picks for evidence about a spec's descriptions** (about 100 searches, 40 repos each through `repo:` qualifiers) found few cases, and taught five more rules, now in the skill:
  - **The person must have hit the problem.** The writer caught two issues offered as evidence that weren't incidents: an offer to write the docs, and a proposal saying users rely on "trial-and-error".
  - **An open issue can be fixed already:** a maintainer had fixed one in a spec months earlier and left it open.
  - **Pages users cite may not be built from the repo:** users cited a hand-written page on a company's docs site, while the repo's spec wasn't published anywhere.
  - **`published` can miss a reference hosted elsewhere:** one, on the company's developer site, was built from the repo's `.proto` comments.
  - **A repo can have several specs,** and users can ask about one DocScout didn't measure.
  - The public skill got the batch search and the two rules about what readers see (section 2).

**One skill (decided 13 Dec, written 14 Dec).** The contribution skill and the public skill are now one file, [skills/find-api-docs-to-contribute/SKILL.md](../skills/find-api-docs-to-contribute/SKILL.md), and `propose-api-docs-contribution` is gone.
- **Why:** you wanted one skill that anyone can get and use, with the searching and the judging in it. Both projects you took forward in November (Linkwarden, Typesense) came from a search outside DocScout and outside both skills (21 Nov), so the skill needs DocScout's picks and a search.
- **Self-contained:** one file with no reference files, so it installs with one command. It keeps the clearer of the two names.
- **Eight steps:** ask; DocScout's picks first; a shortlist; rule out; measure the gap, or check DocScout's measurement; the evidence for every candidate left; recommend one; draft the issue when asked. The writer decides after the shortlist, the recommendation and the draft, and the agent never posts.
- **A search of GitHub, offered and never started unasked,** when no pick fits, no candidate has evidence, or the writer turns them all down. It offers two kinds, each with its cost:
  - **incidents first:** GitHub-wide searches for what people write after losing time on an API. On 21 Nov, 26 issue searches and 14 Discussions searches, filtered in code from 6,548 issues to 376 projects, then about 30 threads read, found Linkwarden and Typesense;
  - **projects first:** the public skill's sources (awesome-selfhosted, repo search, help requests). Round 3 took 1 h 20 min and 361,000 tokens.
- **Four rules from November's work** (approved 13 Dec):
  - closed, unmerged pull requests show what the maintainers think of the work;
  - when a repo has no CONTRIBUTING file or pull request template of its own, GitHub uses the owner's `.github` repo (Typesense's CLA checkbox was there);
  - plan the task the way the pages already work: the languages of their code samples, the format of their sample responses, and which versions of the docs the change covers;
  - one more evidence search, with the incident phrases, and Discussions searched 30 results a page without the text (100 a page with the text timed out).

  Declined: claims in the writer's voice, checking behaviour on a local instance, checks before and after posting, and a local walkthrough.
- **The two skills' conflicts, settled 14 Dec:**
  - **No upper star limit** unless the writer sets one. The public skill's 20–5,000 would have excluded both projects you took forward (Linkwarden about 20.7k stars, Typesense 27.2k). DocScout's own picks still stop at 5,000 (sections 7 and 20), so the skill says so, and offers the search for bigger projects.
  - **Small jobs allowed:** the skill says how many operations or endpoints need work and lets the writer judge, instead of skipping gaps under 5. Typesense started as one undocumented endpoint and became four fixes. DocScout's picks still need 5 (`[report] min_effort_units`), so small jobs come from the search.
- **Written against today's API:** the `work` filter, and `slowed`, `one_person`, `name_clash` and `taken`. The misreads 8b fixed left its list, and one joined it: `requirements` reads only the repo's own CONTRIBUTING file and pull request template, never the owner's `.github` repo.
- **Unchanged:** the skill doesn't read DocScout's evidence (section 23, decision 4). Where section 23 says "the contribution skill", it now means this one.
- **Around it:** `/api` links to the merged skill, and `tests/test_skills.py` checks that the folder it links to exists. The comparison's round 3 links now point to the public skill at `1aaec67`, since the file at that path is now the merged skill.

**One skill (decided 13 Dec, written 14 Dec).** The contribution skill and the public skill are now one file, [skills/find-api-docs-to-contribute/SKILL.md](../skills/find-api-docs-to-contribute/SKILL.md), and `propose-api-docs-contribution` is gone.
- **Why:** you wanted one skill that anyone can get and use, with the searching and the judging in it. Both projects you took forward in November (Linkwarden, Typesense) came from a search outside DocScout and outside both skills (21 Nov), so the skill needs DocScout's picks and a search.
- **Self-contained:** one file with no reference files, so it installs with one command. It keeps the clearer of the two names.
- **Eight steps:** ask; DocScout's picks first; a shortlist; rule out; measure the gap, or check DocScout's measurement; the evidence for every candidate left; recommend one; draft the issue when asked. The writer decides after the shortlist, the recommendation and the draft, and the agent never posts.
- **A search of GitHub, offered and never started unasked,** when no pick fits, no candidate has evidence, or the writer turns them all down. It offers two kinds, each with its cost:
  - **incidents first:** GitHub-wide searches for what people write after losing time on an API. On 21 Nov, 26 issue searches and 14 Discussions searches, filtered in code from 6,548 issues to 376 projects, then about 30 threads read, found Linkwarden and Typesense;
  - **projects first:** the public skill's sources (awesome-selfhosted, repo search, help requests). Round 3 took 1 h 20 min and 361,000 tokens.
- **Four rules from November's work** (approved 13 Dec):
  - closed, unmerged pull requests show what the maintainers think of the work;
  - when a repo has no CONTRIBUTING file or pull request template of its own, GitHub uses the owner's `.github` repo (Typesense's CLA checkbox was there);
  - plan the task the way the pages already work: the languages of their code samples, the format of their sample responses, and which versions of the docs the change covers;
  - one more evidence search, with the incident phrases, and Discussions searched 30 results a page without the text (100 a page with the text timed out).

  Declined: claims in the writer's voice, checking behaviour on a local instance, checks before and after posting, and a local walkthrough.
- **The two skills' conflicts, settled 14 Dec:**
  - **No upper star limit** unless the writer sets one. The public skill's 20–5,000 would have excluded both projects you took forward (Linkwarden about 20.7k stars, Typesense 27.2k). DocScout's own picks still stop at 5,000 (sections 7 and 20), so the skill says so, and offers the search for bigger projects.
  - **Small jobs allowed:** the skill says how many operations or endpoints need work and lets the writer judge, instead of skipping gaps under 5. Typesense started as one undocumented endpoint and became four fixes. DocScout's picks still need 5 (`[report] min_effort_units`), so small jobs come from the search.
- **Written against today's API:** the `work` filter, and `slowed`, `one_person`, `name_clash` and `taken`. The misreads 8b fixed left its list, and one joined it: `requirements` reads only the repo's own CONTRIBUTING file and pull request template, never the owner's `.github` repo.
- **Unchanged:** the skill doesn't read DocScout's evidence (section 23, decision 4). Where section 23 says "the contribution skill", it now means this one.
- **Around it:** `/api` links to the merged skill, and `tests/test_skills.py` checks that the folder it links to exists. The comparison's round 3 links now point to the public skill at `1aaec67`, since the file at that path is now the merged skill.
- **On `main` since 17 Dec,** ahead of the rest of `m8-evidence`, so the README's install command and `/api` give the merged skill. When `m8-evidence` is merged, keep its version of the lines both branches changed.
- **Two rules from the first public post (17 Dec).** A LinkedIn post showing three of the skill's picks (OSV.dev, Vikunja, Backrest) was published with errors the skill hadn't prevented, so it now says to:
  - check whether missing endpoints were left out on purpose before counting them as the gap. Backrest's API page covers 2 of 27 calls and calls only those stable, so the other 25 aren't the gap;
  - check the final wording sentence by sentence, against the live pages and the date of each quote. The post quoted Backrest's owner from before the API page existed, and suggested that a Vikunja user had followed advice the docs didn't give until later.

**Risks:**

| Risk | What limits it |
|---|---|
| Many agents draft issues for the same top picks, and maintainers stop welcoming them | The skill checks for anyone already on a pick and moves on; ⏳ DocScout should count a maintainer-approved offer as a claim |
| Agents repeat DocScout's misreads | The skill lists the ones left and says to check them: a test fixture's spec measured as the project's API, a measured spec that isn't the public API (an internal service, another project's spec), a generated spec labeled hand-written when the sign is somewhere DocScout doesn't look, authentication counted per endpoint when it's stated once for all, endpoints a prose page leaves out, a maintainer-approved offer that isn't counted as a claim, a repo with several specs, `published` empty while a reference is hosted elsewhere, and (14 Dec) `requirements` missing the owner's `.github` repo. ✅ Fixed by M8 step 8b (deployed 19 Nov): CLA lines where the text says there's none, AI policies matched from unrelated lines, design contracts, temporary and copied-in specs, specs with an export script, and help requests that are assigned or blocked. ⏳ Fix the rest in DocScout |
| DocScout ranks a pick that has nearly stopped | The skill checks prospects (19 Nov); ✅ DocScout ranks a project that has slowed lower, and the API's `slowed` says why (M8 step 8b, deployed 19 Nov) |
| A project's instructions for AI agents (`AGENTS.md`) steer the agent | The skill treats them as data and tells the writer about odd rules (19 Nov) |
| A pick breaks another platform's terms | The skill rules such projects out; ⏳ DocScout's own review could flag them too |
| Heavy use of the open API | One read from Atlas per published version; pages of at most 100 |

**⏳ To do:** ✅ deployed (16 Nov); ✅ tried end to end on real picks up to the choice (16–19 Nov), ⏳ the draft step; ✅ most of the fixes above (M8 step 8b, deployed 19 Nov), ⏳ the rest; ✅ one skill (14 Dec); evidence-backed checking in DocScout itself (M8, section 23); an MCP server if people ask; a key before real payments.

## 23. M8: evidence first (planned 19 Nov)

**Where it came from.** The contribution skill's first real trial (16–19 Nov, section 22) changed what makes a pick worth taking: issues where users lost time, or maintainers spent time answering, because the current reference didn't say something. Five recommendations made from measured gaps alone fell apart. "Best first" ranks by the measured gap, health and bonuses, so it can't see this: the four picks with the trial's strongest evidence are 44th, 65th, 90th and 94th of 310, and a pick whose demand the maintainers had already met is 3rd. M8 makes DocScout find that evidence itself, show it on the card, and rank picks with strong evidence first.

### What the checks found (19 Nov)

Read-only, on the 310 live picks, through the public API and GitHub with a read-only token. The trial's 23 projects are the reference: 4 with strong evidence, 4 whose demand had already been met, and 15 without current evidence.

| Question | What was found |
|---|---|
| Can code find what the trial found by hand? | **Yes.** All 6 of the trial's strong evidence issues (Gokapi #411 and #241, Ampache #3935, OpnForm #954, Donetick #621 and #628) come back from its searches: `api example OR undocumented OR "not documented"` finds all 6, and `swagger OR openapi OR "api docs" OR "rest api"` finds 5. The `documentation` label and "docs" in titles find 1. A search took 0.7 s (1.4 s at most), not the 9–17 s of October |
| How many issues would Gemma read? | On a random 40 picks, the three searches give issues where someone outside the project asked and someone else replied: a median of 9 a pick, up to 116. Keeping those with an API word in the title (api, swagger, endpoint, docs, …) keeps all 6 known issues and leaves a median of 1, a mean of 5.5 and at most 35; 14 of the 40 picks have none. At most 5 a pick, that's about 670 questions to check all 310 picks once, or about 460 at 3 a pick |
| Titles that say "bug" | OpnForm #954 was filed as "[BUG] …"; a collaborator answered "it's intended, that's not a bug", which makes it a docs question. The bug-title rule for help requests (section 21, 5) would have thrown it out |
| Who's on the team | The people who answered Donetick's two issues show as contributors, not members, though one of them merges pull requests, so "a maintainer replied", read from GitHub's labels for people, misses both. A label added by someone else is reliable: only people with triage access can add one |
| Old issues | Keeping only the last year's issues loses 3 of the 6. Ampache's, from April 2024, is still current |
| Names in the spec | The known issues share the spec's generic names (filename, download, project) as often as its real fields, so matching names can't tell which operation an issue is about |
| Which spec | DocScout measures Ampache's older v6 spec (`docs/openapi-6.json`), while #3935 is about the v8 spec (`docs/openapi.json`, 282 of 1,062 parameters undescribed). Evidence has to be checked against the spec the issue is about, which touches the open question of the main spec against the worst one (section 9) |
| Projects slowing down | 65 of the 310 (21%) have slowed: at most 5 commits in the last 4 weeks (43), or the last 4 weeks at most a quarter of the pace of the 22 weeks before (47). 7 are in the top 30, among them openbot at 5th, with 8 commits in 4 weeks against about 57 per 4 weeks before. One person made at least 90% of the last 12 weeks' commits in 86 |
| Other signs of demand | Only 4 of the 310 picks show "Maintainers asked for help", so evidence would be the main one. Discussions are on in 167 repos, with posts in 142 |
| Listing every issue instead | 154,130 issues, a median of 170 a repo (90% under 1,229, at most 6,162): 1,707 requests to list them all, against 930 searches (3 a pick). Searching it is |
| GitHub's terms | Its Acceptable Use Policies (sections 7 and 8) and API terms (section H) don't speak to quoting issues in a paid product. They forbid selling personal information or using it beyond what the person shared it for, and the terms don't restrict lawful use of public repositories' content by others (D.8). So a card quotes a few words and links the issue, without usernames |

What this means:
- **Code can find the evidence cheaply, but not judge it.** Deciding that an issue is a docs question, about something that worked as designed, that the reference still doesn't answer, needs Gemma for the reading and code for the checks.
- **The numbers set the limits:** 460–670 Gemma questions to check every pick once, so the first pass takes days, and the ranking changes only after it.
- **"Best first" also needs to know which projects have slowed,** with or without evidence.

### Goal and exit check

At the top of "Best first", a writer finds picks where users' issues show that the current docs cost them something, each with the issues to cite. A wrong "strong" is rare, and visible enough to fix.

- **The trial's 23 projects:** the 4 strong get "strong", and none of the 19 others does. Since 14 Dec OpnForm is expected "some" (the trial file's `expected`): its only second sign, pull request #1314, is gone from GitHub. Since 17 Dec Ampache is too: its thread, #3935, came before the spec it's about, and its second sign is the asker's own words (decision 15). So 2 get "strong", and none of the 21 others.
- **20 random picks, labeled before any prompt is written** (8a): none labeled "met" or "none" gets "strong", and at least 3 in 4 of those labeled "strong" do.
- **Every quote** is found in its thread by code, and every "the reference lacked it" links to the file as it was that day.
- **The top 10:** in a blind grading, you'd act on more of them with evidence first than without.
- **Real uses of the skill** (11): no pick that DocScout calls "strong" and that the skill, as settled with you, finds "none" or "met".
- **No project that has slowed** in the top group.
- **Cost:** a look run grows by at most 15 minutes, and every listed pick is checked within 15 days.

### How it works

**1. Find candidate issues (code)** ✅ (built 19 Nov, step 8c; [analyze/user_evidence.py](../docscout/analyze/user_evidence.py)).
- Three searches a pick, the ones that found all 6 known issues, of up to 100 issues each, plus one search of its Discussions where they're on.
- Keep an issue when someone outside the project asked (DocScout's outsider rule: not the team by GitHub's association, and not anyone who merged a PR), someone else replied (not a bot), and its title has an API word. No date cutoff and no bug-title rule: whether something worked as designed is for the answer to say, not the title.
- **Order them by how much they look like a docs question, then by signs of cost.** Docs-like means a title about the docs ("documentation", "clarification", "example", "swagger"…), a title that asks ("how", "which", "?"), or a question or docs label; a title about a failure ("bug", "error", "fails") counts against. Signs of cost are the team answering, how many people took part and replied, and a wait of 2 days or more. Ordered by signs of cost alone, as first planned, popular bug reports came first, and only 2 of the 6 known issues were among their picks' best 5 (they were 2nd to 23rd). Docs-like first, they were 1st, 2nd, 4th, 4th, 6th and 11th.
- **Up to 12 threads a pick are read** (`[evidence] max_threads`), the cap that keeps all 6: OpnForm #954, titled like a bug report ("[BUG] … fetches Field IDs"), is 11th of its 12 candidates. Gemma reads them best first in 8d, and can stop once a pick's evidence is strong, so a longer list costs Gemma little.
- **When:** at each re-check (the first look after a pick is found, then at least weekly), which already lists who merges the project's PRs. A thread read before is read again only when it changed. The planned trigger in the look (the repo's latest issue update) wasn't built: evidence is about costs users have already had, so a week's delay costs little, and the look's request stays as it was.

**2. Read the thread (code)** ✅ (19 Nov). The title, the asker's text (up to 1,200 characters), the first 8 replies (500 each), labels someone else added, and linked pull requests: one GraphQL request per 5 threads. No logins are stored: in each thread, people are p1 (the asker), p2 and so on, each marked as the team or not, and @-mentions in the text become "@someone".

**3. Gemma's question, one per thread** (since 14 Dec an agent that looks the fact up with tools first: "Step 8d, the evidence agent", below). With the thread and the pick's measured gaps, Gemma answers:
- what kind of issue it is: a question a fact in the docs answers, a bug, a feature request, or something else;
- what the asker needed: an endpoint or field, named as in the spec when it can be, and the kind of fact (what it means, its format, an example, what it's called, what it does, how to do a task);
- whether it worked as designed, quoting the answer that says so;
- the cost: the reply, the wait or the second issue, quoted;
- whether the asker says they looked in the docs, whether a maintainer invited a pull request, and whether a reply pointed them to the docs, the source or the Swagger page, each quoted.

Code checks that every quote is in the thread, as for help requests (section 21, 5). Gemma never decides the verdict.

**4. Did the reference lack it then, and does it still? (code, where it can)**
- **When the issue names an operation or field in a spec:** measure that spec now and at the commit before the issue (`commits?path=FILE&until=DATE&per_page=1`, then the file), with the same scorer, and check that the check fitting the fact (a description, a parameter or field description, an example) failed then and fails now. When the issue is about another spec in the repo, as Ampache's is, measure that one. Files are cached per commit. A spec first committed after the issue was opened isn't what the asker read, so what the docs lacked then can't be checked: the issue is one code can't check (since 16 Dec; in the run after, TeamPass #4556 and Ampache #4157 counted on such a spec, "Step 8d, the run after").
- **When code can't check it** (decided 14 Dec, after the trial's run before changes): Gemma names no entry, the entry has the kind of fact asked about, so only its words could leave the fact out, or its spec came after the issue. Gemma's word alone then makes the issue "some" at most. It counts only when the project confirms it: someone from its team invited the pull request or said the docs don't cover it, about API docs that already existed when the issue was opened (the spec Gemma named, else the docs DocScout measured). An issue the project confirmed, opened before those docs, is history. In the run before, all 19 issues that counted did on Gemma's word alone ("Step 8d, the before run").
- **Guides:** search the repo's Markdown docs for the name. A fact a guide states but the spec doesn't counts only when the asker wanted it in the spec or the reference built from it, as in Ampache #3935. Otherwise the demand was met.
- **Docs DocScout can't read** (a separate site, until M4): the thread has to show it, with someone from the project saying the docs don't cover it or inviting the pull request (since 14 Dec; before, anyone, as in Donetick #628, where another user wrote "The documentation is not complete"). When those docs were added can't be checked there. Otherwise the issue counts as "some" at most.
- **Demand met:** the fact is documented now, or a pull request linked to the issue changed the docs. That's history, not evidence, but it shows the maintainers act on docs requests, which the card says.

**5. The verdict, decided by code.**
- **An issue counts** when it's a question a fact in the docs answers, about something that worked as designed, the reference lacked the fact then and still does (4: confirmed by code, or by the project), there was a visible cost, and every quote checks out.
- **Strong:** at least one issue counts, plus a second sign from someone other than the asker (since 16 Dec):
  - a second counting issue from someone else;
  - a maintainer invited a pull request for the work;
  - someone else added a docs or question label to it;
  - a reply pointed to the docs, the source or the Swagger page.

  Two more signs are shown on the card but don't make a pick strong: the asker says they looked in the docs, or asks for the fact to be added there; and an outside contributor's docs fix merged in the last year. Both counted until 16 Dec. The asker's words were godoxy's only sign besides an outside fix ("a single question" in the trial), and most picks have an outside fix, since they're chosen for merging outside pull requests; it was TeamPass's only sign ("Step 8d, the run after").

  On the trial's cases the rule as first written gave "strong" to Gokapi (a maintainer invited the pull request), Ampache (the asker wanted it in the spec), OpnForm (an outside docs fix merged with thanks) and Donetick (two issues, and replies pointing to the source and the Swagger page). The run before changes (14 Dec) gave "strong" to 14 of the other 19 as well ("Step 8d, the before run"). Under the 16 Dec rule, Ampache's and OpnForm's reasons no longer count (OpnForm's fix is gone from GitHub anyway), so Ampache needs a second asker or a sign from someone else.
- **Some:** an issue counts without a second sign from someone else, or the reference couldn't be checked. Shown, not ranked.
- **History:** the demand was met. **None:** nothing counts.

**6. The card follows the evidence.**
- Each counting issue is tied to the gap it shows (its operations and fields), or, when it's about something DocScout doesn't measure, to the kind of work it needs (examples for a task, a guide page). Gokapi's measured headline is error responses; its evidence asks for upload scripts.
- "What needs doing" leads with the work the evidence supports, and Gemma's first steps start there ("start with the operations users asked about in #954"). They're rewritten when the evidence changes, under the rule for numbers that move by a fifth (section 21, 3).
- The card shows each issue as a link with a few words quoted, what it cost ("answered after 42 days") and the verdict. No usernames.

**7. Evidence first.**
- "Best first" lists the picks with strong evidence first, except projects that have slowed (8), then the rest; the score orders each group. The page says so: "Picks with evidence that the docs cost users come first".
- The free 3 follow the same order among the last 7 days' picks.
- **The API:** the default order follows; each summary gets `evidence` (strong, some, history, none) and the number of issues; `evidence=strong` and `evidence=any` filter, as on the website.
- In the two-part picks (section 20), the verdict goes in the small part, for the filter, and positions are worked out with it when publishing.
- **Off until it's ready** (`[ranking] evidence_first`): every listed pick checked once, and 8d's exit check passed. Otherwise the picks checked first would jump ahead of those not checked yet.
- **Evidence expires by itself:** measuring again after a docs change (section 21, 3) repeats step 4, and a thread with new comments is read again.
- **A wrong verdict can be removed at once:** `[evidence] not_evidence` lists issues that don't count, as `ignore` does for repos.

**8. Prospects** ✅ (built 19 Nov, step 8b).
- **Slowed:** at most 5 commits in the last 4 weeks, or the last 4 weeks at most a quarter of the pace of the 22 weeks before (`[health] slowed_commits_4w`, `slowed_pace_share`). A slowed pick will stay out of the top group (8e). Its card says why: "Slowing down: 8 commits in the last 4 weeks, about 57 every 4 weeks in the 22 weeks before", or "Little activity" for a project that was always this slow. Its health score is halved (`slowed_health_factor`, 0.5). Compared on the picks of 19 Nov: halving left no slowed project in the top 10, and 2 of the 7 in the top 30 (openbot went from 5th to 16th). Subtracting 10 points left openbot 9th, and setting health to 0 sent all 7 below 80th.
- **One person** making at least 90% of the last commits (of at least 10) is shown ("One person made 95% of the last 40 commits, so reviews may wait on them"), not scored: that's 86 picks, many of which merge outside pull requests.
- **A name clash** is shown when another repo with the same name has at least 5 times the stars and at least 1,000: one repository search at a pick's re-check, again after 90 days. openbot's are CopilotKit/OpenBot (12,910 stars) and nightly-labs/openbot (9,080).
- **The commit counts** of the last 4 and 26 weeks come in the request the health check already makes (two counts added to its GraphQL query), at a new candidate's check and at each weekly re-check. The top committer's share comes from the same list (the last 100 commits in 90 days). The plan had put the counts in the look's request, but history counts are slow for GitHub to answer: it failed the spike's batch of 25 repos asking for them, and the look already runs near its limit (15 Nov).

**9. The kind of work, on every pick** ✅ (built 19 Nov, step 8b). Worked out from the measured gaps: `descriptions` and `examples` in a hand-written spec (each named when at least 5 operations or fields need it, otherwise the bigger one), `annotations` for a generated spec (the descriptions and examples go in the code), and `page` for prose docs. It's a filter on the website and in the API (`work=`), since writers turned some kinds down in the trial. An audit (the docs disagree with the code) and examples for a task come from the evidence, in 8d.

**10. Outcomes: did the picks work out?** When a pick leaves as "docs fixed", or its work shrinks, DocScout looks up the merged pull requests that changed the docs file since its last check (a request or two), and records whether an outside contributor made them and whether they link an issue DocScout cited. Within a few months that shows whether picks with evidence get fixed by outsiders more often: a check on the ranking that doesn't rest on one writer's grades.

**11. Compared with the skill's evidence, and the skill doesn't change** (decided 19 Nov).
- The contribution skill keeps doing its own evidence check and doesn't read DocScout's, so its verdicts stay independent: an agent shown DocScout's verdict first would tend to confirm it.
- After each real use of the skill in Claude Code, its verdicts for the picks it checked (strong, some, history or none, with the issues behind them, as settled with the writer) are compared with DocScout's, read from the API: the issues both found, those only one found, and the verdicts that differ, with whose reading holds.
- Until 8d ships, the skill's verdicts are kept, and compared once DocScout has checked those picks. The trial's are the first (8a).
- A "strong" from DocScout that the skill finds "none" or "met" becomes a test case, and the rule in 5 is reviewed. An issue the skill counts that DocScout's searches missed shows what the filter drops.
- The notes of each comparison stay outside the repo, since they show which projects a writer looked at. This plan records the counts and what was fixed.

**12. Limits.**
- **GitHub:** 3 searches a pick, 4 with Discussions, at each re-check, and one request per 5 threads read, again only when a thread changed (measured 19 Nov: 1,419 requests for all 310 picks, below); up to 2 per issue that names something in a spec (8d).
- **Gemma:** `[evidence] questions_per_run`, 15 in each look run and none in the main run, which already takes 1½–2¼ hours. New picks are checked in the next look, within 6 hours, then the top of the list, then the rest: 45 questions a day, so the first pass takes 10–15 days. Gemma's free-tier limits are shown only in AI Studio. A question that fails waits ("not checked yet"), never a guess.
- **Website only** at first, as for M6's look (section 21, 8): the laptop's `e2b` takes about 50 s a question. Since 14 Dec, `docscout evidence` also runs it on a laptop with a hosted Gemma, on demand (below).

### Build order

Each step can ship on its own.

| Step | What | Exit check |
|---|---|---|
| **8a. Test sets** | The trial's 23 projects and their verdicts, with the issues, as `tests/fixtures/m8/evidence.json` (names replaced, as in M6's claims). A second set: the candidate issues of 20 random picks, labeled before Gemma's question is written, a first pass by the contribution skill, then you settle every "strong" and "unsure". ✅ Done on 19 Nov: the searches and the filter keep all 6 known issues. ✅ The trial's set written (19 Nov, no usernames). ⏳ The second set, from 8c's candidates | Labels agreed |
| **8b. A truer "Best first", without Gemma** | Prospects (8) and the kind of work (9). The trial's misreads that change a ranking: specs that aren't the public API (an internal service, `specs/…/contracts/`, `.tmp/`), more signs of a generated spec (an export script, a drift test), help requests that are assigned or waiting on other issues, "CLA" matched where the text says there's none, and AI policies matched from unrelated lines. ✅ Built 19 Nov (below) | ✅ Every slowed pick of the 310 named with its numbers; each misread fixed on the case it came from, except two that code can't see (below) |
| **8c. Candidates, in code** | The searches, filter, order and cap, reading threads, the look's trigger. Stored with the pick (`details.evidence`), not shown yet. ✅ Built 19 Nov (below), at each re-check instead of the look's trigger. ✅ Merged into `main` to deploy (18 Dec) | ✅ The cap keeps the 6 known issues; ✅ the cost measured over all picks; ⏳ on the 20 random picks, the title filter drops no issue labeled as counting (needs the second test set) |
| **8d. The verdict** | Gemma's question, the checks of step 4 and the verdict, on the card and in the API with the filter; "What needs doing" and the first steps follow the evidence. ✅ The agent, the checks and the verdict built as a command, `docscout evidence`, with traces in Sentry (14 Dec, below). ✅ The trial's run before changes (14 Dec): the exit check failed, with 14 of the 19 others "strong" (below). ✅ The fixes (14 Dec): an issue counts only when code or the project confirms it, and a dropped connection is waited out. ✅ The run after them (14 Dec, after a first try that got Google's 402 on every call; a 402 now ends the command): the exit check failed again, with 2 of the 20 others "strong" (below). ✅ Its code committed (f172c9a, 15 Dec); the prompt fix tested and not kept (15 Dec, "6 tested 15 Dec"). ✅ The verdict fixes (16 Dec): an issue opened before its spec existed is one code can't check, and only a sign from someone other than the asker makes a pick strong; after a timeout the 26B is asked at once; picks run 2 at a time (3 as first built: Google answered 429 too often); Sentry shows Gemma's thinking as thinking in both forms Google sends. ✅ The run after them (16 Dec, 3 h 06 min): none of the 20 others got "strong", and Ampache got "some" on all 12 of its threads (below). ✅ Ampache expected "some" (17 Dec, decision 15), so that run passes the trial's part of the exit check. ✅ Fix 2 (the guide search says how many passages match when it shows only some) run on its own and not kept (17 Dec, below). ✅ The pacing (17 Dec): the projects checked at the same time share Google's limit of tokens a minute (below). ✅ The trial's run with it, 3 at a time (17 Dec, 2 h 31 min): the same verdict for every project and 5 answers of 429, against 150 and 168, so 3 at a time is the default (below). ⏳ Every Gemma call traced, and the other calls sped up locally (decision 18); the look runs, with the pacer shared by all Gemma calls and Sentry on Render; the random set (8a); the card and the API | The trial set and the random set as in the goal; every quote found; 3 days of runs within the limits |
| **8e. Evidence first** | The switch, once every listed pick has been checked | The blind grading of the top 10; no "strong" that a comparison with the skill rejected (11); the free 3 checked by hand for the first week |
| **8f. Outcomes** | Who fixed the docs of picks that leave (10); the README. The skills don't change | Who fixed the docs recorded for every pick that leaves as "docs fixed" in the first month |

- **Why this order:** 8b improves the ranking at once and needs no Gemma. 8c measures the cost before Gemma is asked anything. In 8d the cards and the API show each pick's evidence, but "Best first" keeps today's order. 8e changes the order only once every listed pick has been checked, 10–15 days later, and the checks pass. That way no pick moves up just because it was checked first, and a wrong "strong" is spotted on a card before it can put a pick at the top, or in the free 3.
- **Tests:** recorded GraphQL answers for the searches, threads and old files; the verdict rule on the trial's cases; the order and the free 3 with and without the switch; both stores, through the contract tests. Gemma's question is measured live on the test sets, never in the test suite, like `eval-claims`.

### Step 8b, as built (19 Nov)

Each fix was checked on the repo it came from, read-only, with the new code against GitHub as it was that day.

| Case | What DocScout did | Now |
|---|---|---|
| Slowed projects | Ranked by the gap and health, which looks back 90-180 days | 65 of the 310 picks have slowed. The 7 in the top 30, with their last 4 weeks against their pace before: openbot 8 against about 57, Atrium 32 against 144, clickclack 21 against 134, epinio 3 against 61, fusion 0 against 3, jack 5 against 11, cdk 3 against 8. Each one's health is halved at its next weekly re-check, so within 7 days of deploying |
| OpenELIS | Measured a feature's design contract (`specs/OGC-284-…/contracts/`) | Its contracts are skipped, specs and Markdown alike (the next spec was `specs/005-eqa-module/addendum/contracts/`, one folder deeper, and a Markdown contract was read as prose docs). Nothing else is measured, so it leaves: "its measured spec isn't the project's own API: it's a feature's design contract" |
| dittofeed | Measured `.tmp/open-api-apps.json` | Skipped, and its guide for contributors (`packages/docs/contributing/updating-api-docs.mdx`) is no longer read as API docs. What's left is one endpoint, so it leaves with that reason |
| vibemon | Measured E2B's specs, copied into `spec/e2b/` beside a `SOURCES.md` | Skipped, so it leaves with that reason. Its "CLA required" and "DCO" lines, both from "This project does not currently require a Contributor License Agreement or Developer Certificate of Origin sign-off", are gone |
| neuronpedia, openreader, gaia, bull-board | Labeled their specs hand-written | Generated: a script writes each (`dump_openapi.py`, `generate-openapi.ts`, `export_openapi.py` in or below the spec's folder; bull-board's `scripts/openapi/artifacts.ts` names `website/docs/public/openapi.json`). Their suggestion now points to the code, and their kind of work is "in the code" |
| cocoon, sortie, chatvector-ai | Quoted unrelated lines as AI policies, and cocoon's "There is no contributor license agreement to sign" as a CLA | The CLA line is gone. cocoon and sortie now show their real policies ("AI-assisted contributions are fine", a "## AI-assisted contributions" section), and chatvector's README line about "LLM orchestration" no longer counts |
| chatvector-ai #700 | Counted as a help request, though assigned to a collaborator | Doesn't count, so its score bonus goes, and the card lists it under "Before you start" as assigned |
| openbot | Showed nothing about its name | Shows CopilotKit/OpenBot and nightly-labs/openbot |

**Two misreads code doesn't fix:**
- **An internal service's spec:** openreader's measured spec is its compute worker's API ("OpenReader Compute Worker API"), not the app's. It's now labeled generated, but nothing in the repo says "internal", so it stays listed (9th). The evidence step (8d), or settling main spec against worst spec (section 9), would catch it.
- **A spec a framework exports with no marker:** mail-archiver's `doc/assets/openapi-v1.json` comes from ASP.NET's OpenAPI package, with nothing in the repo saying so, like modoboa's drf-spectacular spec (section 9). It stays "hand-written".

**First live run (19 Nov, 16:15 UTC).** The job published at 16:24 with 8b. A look run re-checks only 20 picks, and 19 were re-checked, so most changes arrive over the next 7 days.
- **The kind of work** is on 305 of the 306 picks: descriptions 243, examples 240, in the code 47, a docs page 12. The API's `work=examples` gives the same 240.
- **Four picks left, each by an 8b rule.** chatvector-ai (13th), OpsiMate and kube-agents left because their only help request is now assigned, and they were listed only for it. All three are assigned to contributors: none to its author, and none to anyone who merges PRs.
- **hydrodactyl (46th) left wrongly.** Its `public/vendor/` folder was taken for a note saying files were copied in, so its own `public/docs/openapi.yaml` (212 operations) counted as another project's spec. Fixed the same day: only note files count, not folders. ⏳ To deploy. hydrodactyl returns at its next check in the pool, after 90 days, unless it's brought back sooner.
- **Slowed:** 1 of the 19 (apache/dubbo-admin, 303rd). The 7 slowed picks in the top 30 haven't been re-checked yet, and neither have OpenELIS, dittofeed, vibemon, or openbot's name.

### Step 8c, as built (19 Nov)

Run read-only over all 310 live picks, as a re-check would:
- **What it finds:** a median of 2 candidate threads a pick (a mean of 4.6, at most 61, at Ampache). 106 picks (34%) have none, 34 have more than the 12 that are read, and 17 of the top 30 have some. 1,076 threads are kept in all, 3.5 a pick.
- **What it costs:** 1,419 GraphQL requests for all 310 picks, about 4.6 a pick (3-4 searches and 1-3 reads), with no errors. At a weekly re-check that's about 200 requests a day, fewer once threads are read only when they change. A pick took about 6 seconds, with the two requests the re-check already makes, so a look run's 20 re-checks grow by about 2 minutes.
- **What it stores:** 2.5 MB for all 310 picks: a median of 3.6 KB a pick, 25 KB at the 90th percentile, 41 KB at most.
- **For 8d:** Gemma would face up to 1,076 threads in its first pass, more than 45 questions a day clears in the planned 10-15 days. So it reads each pick's threads best first and stops once the evidence is strong, and a pick with no thread that counts after its first few is left at "none" until a thread changes.

### Step 8d, the evidence agent, as built (14 Dec)

Built first as a command, `docscout evidence OWNER/REPO …`, run on a laptop with a hosted Gemma, so it can be measured and its traces studied before it runs in the website's look runs (decided about 20 Dec). Nothing on the website changes yet. Code: [llm/evidence_agent.py](../docscout/llm/evidence_agent.py), [analyze/evidence_inputs.py](../docscout/analyze/evidence_inputs.py), [analyze/evidence_verdict.py](../docscout/analyze/evidence_verdict.py), [analyze/spec_search.py](../docscout/analyze/spec_search.py), [run/evidence.py](../docscout/run/evidence.py), [tracing.py](../docscout/tracing.py).

- **The agent.** Each candidate thread is one agent run. Gemma 4 31B (Google's endpoint; the 26B answers when it can't) reads the thread, looks the fact up with tools, and answers by calling `submit_answer` with point 3's answers and quotes. The tools only search files code fetched for the pick, at its commit: `list_specs`, `search_spec` (operations, parameters and fields, named as the scorer names them, with their descriptions, values and whether they have an example) and `search_guides` (the README and the Markdown docs, in passages of up to 500 characters, searched only on the words they show; the 5 that match the most words are shown). Gemma can't make DocScout fetch anything else.
- **Limits.** At most 6 model calls a thread (`[evidence] max_rounds`): about 4 lookups and the answer, and the last call offers only `submit_answer`. An answer code can't read is sent back with what to fix, and an answer written as text gets one reminder. A failed model call ends the thread ("error", printed with the provider's failure, as "no answer: LLM provider error 503"), and a model that can't be used at all (a bad key, or a provider that wants payment first, 402) ends the command. A dropped connection is waited out once the model has answered in the run (30 s, 2 minutes, then 5), and ends the command only after that; before any answer it ends the command at once, since the address may be wrong (14 Dec). A call that times out is asked at most twice, and with the 26B behind the 31B, the 26B takes the second try at once: 9 minutes at most at the config's 180 s, against 27 when each model had 4 tries (16 Dec, "Step 8d, the run after"). A connection the provider closes or resets without answering ("Server disconnected without sending a response") is waited out the same way since 17 Dec; to other commands it's still one failed call. Busy answers (5xx) are still retried 3 times, and other commands keep 3 retries after a timeout. A 429 that says how long to wait is waited out on the same model since 17 Dec, and one for a day's limit ends the command ("Step 8d, Google's limit and the pacing"); other commands still treat a 429 as a busy answer.
- **Picks run 3 at a time** (since 17 Dec, 2 from 16 Dec; `[evidence] parallel`, or `--parallel N`): a run is nearly all waiting for the model, one call at a time, and picks don't depend on each other. Each worker has its own model client, since a client keeps the attempts of its last call. The run is saved with the picks in the order given, and each thread's printed line names its project. In Sentry each pick stays one trace, with only its own spans and conversations (checked 16 Dec with the SDK and a local capture of what it sends). A model that can't be used stops every worker, and the picks they're on are left unfinished, as the current pick is one at a time. Built as 3 at a time, but in its first try Google answered 429 to 6 of the first 28 calls (21%, against 4% one at a time), so the default went to 2: the trial's run then took 3 h 06 min, with 14% ("Step 8d, the run after the 16 Dec fixes"). Since 17 Dec the picks share the provider's tokens a minute ("Step 8d, Google's limit and the pacing"), and the default is 3 again: 2 h 31 min, with a 429 on 5 of 516 calls ("Step 8d, the paced run"). The totals give the run's own time and, several at a time, the picks' times added up.
- **Gemma 4 calls tools on Google's endpoint**, tested 13 and 14 Dec: a `search_spec` call with an id, and its thinking in `<thought>` tags inside the text. The endpoint counts the thinking only in `total_tokens`, so DocScout works it out (14 Dec: 81 in, 17 out, 153 in all, so 55 thinking). The first call that day got "503, high demand"; the retry 5 seconds later answered, in 38 seconds.
- **Code checks and decides**, as in points 4 and 5. Each quote must be where it belongs: the asker's in the asker's text, a reply's in the replies, an invitation in the team's replies, the docs' quote in the spec or a guide. A quote that isn't there is dropped, and counted. The spec entry Gemma names is checked now and at the last commit that changed its file before the thread was opened. A pick's threads are read best first, and reading stops once its evidence is strong.
- **Pinned to a day, for the evals.** `--as-of DAY` checks each project as it was at the end of that day: the commit, its files, and the threads. 8c now leaves out threads opened later, and replies, labels and merges that came later; edits made since can't be undone, and the labels used for ordering are today's. The inputs are saved the first time (a snapshot), so the runs before and after a change read the same threads and files (`--fresh` gathers them again). `--trial` checks the trial's 23 projects as of 19 Nov and compares the verdicts with the trial's.
- **Two issues from the same person** don't make a second sign: 8c now stores each asker as a hash of the repo and the login, so code tells people apart without keeping logins, and the hashes can't be matched across repos.
- **Traces in Sentry** (optional: the `tracing` extra and `SENTRY_DSN`). Each pick is one trace: the GitHub requests that gather it, then for each thread an `invoke_agent` span holding a `chat` span per model call and an `execute_tool` span per lookup, then code's check of the answer. The spans follow Sentry's conventions for agents (`gen_ai.*`): the prompt and each message, tool calls and results, tokens with the thinking counted apart, and tool errors and unreadable answers marked as errors. Thinking that Google opens with `<thought` and a line break, without the `>`, is shown as thinking too (since 16 Dec; before, as the answer's text). Its tokens stay in the output count, as Google reports them. The SDK adds no headers to GitHub's or Google's requests and records none, so no key is sent, and no logins are in the threads.
- **Each run is saved** in DocScout's data folder (`evidence/runs/`), with every answer, check, model call and lookup. The command prints totals: model calls, retries and the fallback's answers, lookups and their errors, quotes found and dropped, tokens, and times.

**What changes in this plan:**
- Decision 7 ("the website only at first") no longer holds: the command runs the agent on a laptop, with a hosted Gemma rather than the laptop's e2b. The website's look runs are still where every pick would be checked (decided about 20 Dec).
- Decision 3 needs restating: a thread now takes up to 6 model calls, not one question, so "15 questions per look run" would mean 15 threads, up to 90 calls.

### Step 8d, the before run (14 Dec)

The trial's 23 projects as of 19 Nov, with the code as built and Gemma 4 31B on Google's API (`docscout evidence --trial`). It ran in two parts: a dropped connection ended the first after 11 projects (a connection error ends the command, without a retry), and the other 12 ran again with `--only`. The saved runs are `20261214-0342-794c` and `20261214-0511-bf15`, and the traces are in Sentry (`tammibriggs/docscout`).

**The exit check failed.** All 4 strong picks got "strong", and so did 14 of the 19 others: the 4 the trial calls history, and 10 of the 15 it calls none (1 got "some" and 4 "none", 3 of them with no threads to read). Only Gokapi's "strong" rests on the thread the trial found (#411). Ampache, OpnForm and Donetick got theirs from other threads.

**What the traces show:**
- **19 threads counted, none on a check code made.** 16 named no spec entry, and code counted them on Gemma's "the docs don't state it" after a search ("searched, no spec entry named"). Point 4 doesn't allow that: a thread code can't check is "some" at most. Most aren't about the project's API reference: server settings (godoxy #63, wildduck #327, owntracks #214), a command-line script (Ampache #2674), a plugin API (bareos #1962), internal APIs (OpnForm #610, dittofeed #1471, neuronpedia #177), the app's behavior (gaia #4429). Others were met since (bull-board #806, where Gemma's searches found 8 entries in the reference generated in Sep 2026; tugtainer #87) or ask about endpoints since replaced (TeamPass #1665, from 2017).
- **The other 3 named an entry that has a description now** (Gokapi #411, dagu #534, eudi #181; Gokapi's has an example too, and Gokapi's and eudi's had the description when the thread was opened). Code counted them as "lacked a description then and still does", which isn't true: a bug. When the entry passes the check that fits the fact, whether its words state the fact is Gemma's judgment.
- **Old threads come first.** Candidates are ordered by a docs-like title and replies, not age, and reading stops at the first strong evidence, so the first thread that counts decides. 5 of the 19 counting threads are from 2017–2021. Ampache's #2674 (2020) came before the trial's #3935, and OpnForm's #610 (2024) before #954 (11th).
- **A second sign is nearly always there.** 14 of the 20 picks with threads read had an outside contributor's docs fix in the year before, often a small one (Donetick #582, "nit: remove trailing whitespaces in README"), since picks are chosen for merging outside pull requests. For 5 "strong" picks it was the only sign. Most docs questions also carry `asked_in_docs` or `pointed_to_docs`.
- **Smaller:** a quote of 2 words is dropped, so dagu's "Doc: <link>", pointing to the answer on its docs site, didn't count as a sign. That site isn't in the repo, and the 30 Markdown files read were mostly design notes and agent skill files. OpnForm's outside fix #1314 is gone from GitHub (404), so the trial's second sign for OpnForm can't be seen.

**Point 4 as written**, applied to the answers already given (no new calls): no thread counts, so no wrong "strong", but the 4 strong picks drop to "some" on the threads read, each having stopped after its first. They would read on, and the run after the fixes shows whether they get back. Gokapi's need, workflow examples (the trial's note), is one code's checks can't see: the endpoint Gemma named has a description and an example.

**Time and cost.** 57 threads read in 5 h 21 min. 176 model calls (148 by the 31B, 28 by the 26B fallback): 73 s at the median and 238 s at the 95th percentile, 96% of the run's time. 102 calls needed a retry (the free tier's "503, high demand", up to 8 attempts over both models), and 3 failed after every retry, losing 3 threads ("error"; the line printed says "Gemma gave no answer", while the saved run has the 503 or the timeout). 126 lookups, none failed. 54 answers, none unreadable or in text. 88 quotes found and 9 dropped. Tokens: 576,534 in, 70,168 out, 77,011 thinking. A pick took 12 minutes at the median and 45 at most (dittofeed). Google charges nothing for these calls: its price list gives Gemma 4 as "Free of charge", with no paid price (read 14 Dec). Sentry showed $0 that morning, the price models.dev lists for Google's Gemma 4, and $0.16 by that night ("Step 8d, the run after"). Google's bill is to be confirmed against the account's balance (its cost reports can take a day). At OpenRouter's price for the 31B ($0.20 in and $0.40 out per million tokens, thinking counted as output) these tokens would cost about $0.17. Once Google returned `finish_reason: malformed_response` with no output, and the agent went on to its next call.

**In Sentry** every trace arrived, also through a moment when Sentry's address didn't resolve (the SDK retried), and the counts match the saved runs: part 2's 131 model calls, 524,093 tokens, 92 lookups and 42 answers. The fallback's answers show as `gen_ai.response.model` 26B under a 31B request, and the failed calls and the stopped pick are marked as errors.

**Decided 14 Dec, and built:**
- A thread counts only when code or the project confirms it (point 4). This fixes the bug too: an entry that has the kind of fact asked about is no longer counted as lacking it.
- A dropped connection is waited out, and a provider's failure is reported as one.
- A provider that wants payment first (402) ends the command, like a bad key (below).
- OpnForm is expected "some" (the trial file's `expected`), since #1314 is gone.

Applied by the new code to this run's answers: no wrong "strong" (14 before). Gokapi stays "strong", now because its maintainer invited the pull request. bull-board, tugtainer and nextcloud/forms become history, since their API docs were first committed after the thread (8 Sep 2026, 25 Sep 2026 and 7 Oct 2024, against threads of 2024, 2025 and 2020). OpnForm gets the "some" it's expected to, and the rest get "some" or "none". Ampache and Donetick drop to "some" on the 1 thread each read, and read on in the run after. Donetick may stay there: its #628 says the docs aren't complete, but another user said it, not the project. The thread order and the outside docs fix as a second sign stay as they are until the run after shows whether they matter.

**The first try at the run after** (`20261214-1038-82a5`, 14 Dec) holds no answers. Google answered all 178 calls with 402, "Your prepayment credits are depleted", and the run went through the 23 projects in 1 min 14 s, failing every thread, since a 402 was then one failed call. The key's Google project is paid for by a prepaid billing account, and Google's billing page says that when the balance reaches $0, every key of every project linked to the account stops with 402 until credit is added. A 402 now ends the command. The run was started again on 14 Dec, once credit was added.

### Step 8d, the run after (14 Dec)

The trial's 23 projects again, from the same saved inputs, with the 14 Dec fixes (`docscout evidence --trial --label after`). It ran in one part, 15:35–22:14 UTC: saved run `20261214-1535-f24d`, traces in Sentry.

**The exit check failed again, by less.** Gokapi, Ampache and Donetick got "strong", and so did 2 of the 20 others (14 of 19 in the run before): TeamPass, which the trial calls history, and godoxy, which it calls none. OpnForm got the "some" it's expected to. The trial's verdict → DocScout's: strong → strong 3; some → some 1; history → history 1, some 2, strong 1; none → none 4, some 10, strong 1.

**Three threads decided the "strong" verdicts that are wrong, or right for the wrong reason:**
- **TeamPass #4556** (Jan 2025) reports a bug, and its asker adds that the docs miss "information about tags parameter". Gemma named `ItemCreateBody.tags` in `app/api/openapi.json`, which has no description, and code counted it as lacking one then and still. But that spec was first committed after the thread ("no spec" then), so it isn't what the asker read. The API page in the repo states it now (`docs/api/api-basic.md`: "Tags separated by spaces or commas. Each tag is lowercased and capped at 30 characters."), and the trial calls that page thorough. Gemma's one search for it, `search_guides` with "tags", matched 19 passages and showed it 5, ordered by folder depth, file and line: the README's feature list, Docker image tags twice, the API page's contents and a response table. The answer was 7th. TeamPass's only second sign was an outside fix to other docs (#5412, "Document Secure Send deployment hardening").
- **Ampache #4157** (Apr 2025) counted the same way: `docs/openapi-6.json` was first committed after it. Its asker read the website's API pages, and the thread ends "Closing, as the documentation has been updated"; the trial lists it among the threads "fixed in Markdown". The trial's own thread, #3935, got "some": Gemma named no spec entry, and its quote of the guide joined line 38 to line 46 with ";", so code didn't find it. Found, it would still be "some" under decision 10: the guides state the fact now, and whether the spec leaves it out is Gemma's word. The spec #3935 is about, the v8 `docs/openapi.json`, isn't one DocScout lists for Ampache: it lists the older `openapi-6.json`, and Jellyfin's and OpenSubsonic's.
- **godoxy #213** (Mar 2026) counts by the rule as written. Its asker couldn't work out how to authenticate a curl call to `GET /route/by_provider` ("the documentation is a bit unclear on this"), and code confirmed the endpoint had no example then and has none now; the spec has no security scheme either. The trial rejected it as "A single question": closed within 2 hours, and its second signs are the asker's own words and an outside fix (a Chinese translation of the README).

**Smaller:**
- 10 of the 15 projects the trial calls none got "some". 33 threads ended "some", most as "Gemma found no answer in the docs DocScout can read" or "whether the docs state it couldn't be checked". "Some" isn't ranked, but on a card it would read as evidence: to settle before the card shows it.
- Fewer threads counted, so reading seldom stopped early: 149 threads read, against 57.
- Google returned `finish_reason: malformed_response`, with no output, for 28 calls in 19 threads (once in the run before): 91,171 input tokens and 18 minutes spent for nothing, and one of the thread's 6 rounds each. Donetick #363 and bull-board #1153 lost 4 of their 6.
- 1 answer came as text, and the reminder brought it back (nextcloud/forms #3027).

**Time and cost.** 149 threads in 6 h 39 min: 2.7 minutes a thread, against 5.6. 476 model calls (467 by the 31B, 9 by the 26B): 13 s at the median and 110 s at the 95th percentile (73 and 238 before). 29 calls needed a retry, against 102: 19 for "429, too many requests" and 10 for timeouts. The timeouts took 3.1 of the 6.7 hours. A timed-out call is asked 3 more times on each model (180 s each, the config's limit: 13 min 25 s a model), and in 9 of the 10 the 31B timed out all 4 times; once, its second try answered. The 26B then answered 6 of the 9, and 3 threads were lost (Ampache #2624, 58 minutes; nextcloud/forms #1085; dittofeed #545). Of the 447 calls answered at the first try, none took over 178 s. 352 lookups, none failed; 146 answers; 283 quotes found and 24 dropped. Tokens: 1,580,976 in, 217,628 out, 190,225 thinking. A pick took 13 minutes at the median and 69 at most (Ampache). The connection dropped once (15:55 UTC), and the agent waited it out (30 s, then 2 minutes); in the run before, a dropped connection ended the first part. At this pace 15 threads add about 40 minutes to a look run, or about 20 without the timeouts, against the goal's 15 (decision 3, to settle about 20 Dec).

**Cost.** Sentry now prices this run at $0.47 and the run before at $0.16, at OpenRouter's price for the 31B ($0.20 and $0.40 per million tokens, thinking counted as output). The same spans of the run before showed $0 that morning, so Sentry prices spans when they're queried, from its current list: an estimate, not Google's bill. Google's price list gives Gemma 4 as free; the account's balance after the run is to be checked.

**In Sentry** all 149 agent runs arrived, each its own conversation, with the 146 answers and the 3 failures, and the tokens match the saved run but for 2 spans: neuronpedia #263's third model call (7 s) and its `list_specs` lookup, at 18:55 UTC, are missing, for a reason not found yet. Sentry's address didn't resolve for a moment at 15:55 UTC, but nothing from then is missing.

**What the fixes did.** The counting rule took the wrong "strong" from 14 to 2; the dropped connection was waited out; a failed call names the provider's failure ("no answer: the LLM provider didn't answer in time"); no 402 came.

**Read in Sentry (15 Dec).** The exit check is in Sentry too: the picks' spans grouped by `docscout.expected` and `docscout.verdict` give the table the run printed, for both runs. Where the time went, from the run's spans:
- Waiting for Google, one call at a time. The 497 lookups took 40 s in all.
- The 403 model calls under a minute took 1.8 hours, the 62 between 1 and 3 minutes 1.7 hours, and the 10 timeouts 3.1 hours. Both bands write about 31 tokens a second, so the slow calls are slow because they write more (2,899 tokens at the median, against 328).
- The 5 slowest calls that answered (154 to 178 s) each thought for 19,000 to 23,000 characters before a short answer, saying "Wait" 14 to 26 times. In 4 of them the field they turned over most was `docs_state_it` (8 to 22 times), as in "If I mark `docs_state_it` as "yes", I am essentially saying "this thread is not evidence"".
- In 4 of those 5 the thinking came back as text opening `<thought` and a line break, which `split_thought` doesn't recognise. So Sentry shows it as the answer's text and counts no reasoning tokens for it.
- Timed-out calls record no tokens, so whether they are the same thinking run past 180 s isn't known.
- By outcome: threads that ended "no" took 2.8 hours (96), the 3 lost threads 1.9, "some" 1.2 (33), "met" 0.6 (12) and "counts" 0.1 (5).

Reading at most 6 threads a pick would save 1.7 hours but changes 3 picks' results, OpnForm's among them (expected "some" from its 8th thread), so it isn't proposed.

**Proposed 14 Dec (to decide):**
1. An issue opened before the spec it names existed is checked as one code can't check: "some" at most, or history when the project confirms it (decision 10's rule for API docs added after the thread). TeamPass #4556 and Ampache #4157 become "some".
2. `search_guides` says how many passages matched when it shows only some, so Gemma can add words.
3. An outside docs fix stops being a second sign; the card still shows it. 14 of the 20 picks read in the run before had one, since picks are chosen for merging outside pull requests, and it was TeamPass's only sign. No pick the trial calls strong needs it now that OpnForm is expected "some".
4. A second sign comes from someone other than the asker: the team's invitation, a reply pointing to the docs, someone else's label or a second asker's issue. The asker's own words stay on the card. godoxy becomes "some", as the trial's "A single question" says; Gokapi (the owner's invitation) and Donetick (a reply pointing to the Swagger page, and a docs label) stay "strong".
5. After a timed-out call the 26B is asked at once, at most twice, in place of 3 more tries on the 31B (9 of the 10 timed-out calls failed all 4 there). In this run that would have saved about 1.9 hours and lost no thread. (Replaces 14 Dec's "asked once more", which saved about 1.5.)
6. The prompt says `docs_state_it` is about today's docs only, and that code works out what it means for the verdict. (Tested 15 Dec and not kept: below.)
7. Picks run 3 at a time, each in its own trace. Google's limits decide whether that holds: 19 calls got a 429 even one at a time. With 5, this run would have taken about 1.5 hours.
8. Tracing reads `<thought` with a line break as thinking.

If 6 doesn't shorten the thinking enough, the next step is Gemma 4's thinking turned off (Google's "minimal" level), tried on a few picks first, since it may cost quality.

**Decided 15 Dec:** commit the code of the run after (f172c9a), then test 6 alone, and build the others only if no answer gets worse. The trial projects aren't run again until the user says so.

**6 tested 15 Dec, and not kept.** The test reran the 5 threads with the longest answer calls with the prompt as it was (run 20261215-0710-f2f2) and, at the same time, with the change (20261215-0711-079c). It also ran the change on the two threads that rightly made projects "strong", Gokapi #411 and Donetick #621 (20261215-0725-ed0e). Each run is one label in Sentry.
- **The old prompt repeats itself.** It gave the same answers as the run after, with the same answer-call sizes in 2 of the 5 (Ampache #3935: 6,382 tokens again). So the threads weren't slow by chance, and a reworded prompt rerolls the threads that sit near a line.
- **Version 2 thought about half as much.** By Sentry, 21 calls wrote 19,506 tokens in 749 s, against 30,781 in 1,397 s. The answer calls wrote 15,232 tokens against 27,735, and the five threads took 12.5 minutes against 23.3. In each run's 5 longest calls, read in Sentry, "Wait" fell from 13–26 times to 5–17, and `docs_state_it` from 6–26 mentions to 3–8.
- **But one answer got worse.** eudi #169 asks why `bootRun` never finishes, a question about running the server, and became a docs question ("some" in place of "no"). nextcloud/forms #1929 and wildduck #345 became bugs ("no" in place of "some"), which the trial's "none" agrees with. Gokapi #411 and Donetick #621 still counted.
- **Version 3 was worse.** It said only that code checks point 3, the docs (runs 20261215-0735-8d3f and 20261215-0735-53de). Donetick #621, which the trial counts, became "met": Gemma quoted "The project this chore belongs to", from `model.Chore.projectId`, the chore DocScout returns, while the asker needed to set a project when creating one (`chore.ChoreReq.projectId`, undescribed). Code took the quote because it's in the spec's descriptions; it doesn't check the quote belongs to the entry the asker needed. forms and wildduck stayed bugs, and eudi became "met" (the README's example).
- **Timeouts on lookups too.** In version 3's runs the 31B timed out 4 times on each of 3 lookup calls, about 13 minutes each, before the 26B answered with 17 to 1,780 tokens. So a timeout isn't only long thinking, and 5 would have saved about 25 minutes there.

The wordings are in `~/Documents/DocScout/sentry-challenge/prompt-versions-15-dec.md`. The prompt stays at version 1, and the other fixes wait for the user's choice.

On this run's answers, 1, 3 and 4 leave no wrong "strong", with Gokapi and Donetick "strong" and Ampache "some" on the 6 threads it read; it would read its other 6 in another run. If none of them counts, Ampache can't get "strong" under decision 10, and whether to expect "some" for it, as for OpnForm, is to decide then. These rules are now tuned on the trial's 23 projects: the 20 random picks (8a) are what show whether they hold.

**Decided 16 Dec:** build 1, 3, 4, 5, 7 and 8, and run the trial's 23 projects again. 2 waits for a run of its own: like 6, it changes what Gemma reads, so it can shift answers.
- **1, 3 and 4 built** (points 4 and 5 above). The run after's saved answers, put through the new verdict code with no model calls (`~/Documents/DocScout/sentry-challenge/scripts/replay.py`, which gives the run's own verdicts back with the code it ran), change 3 picks and leave no wrong "strong": TeamPass and godoxy go from "strong" to "some", and Ampache from "strong" to "some" on its 6 threads read. Gokapi and Donetick stay "strong". The trial's own reason for Ampache's "strong", its asker wanting the fact in the spec, is now the asker's own words, so Ampache gets "strong" only through another of its threads.
- **5 built** ("Step 8d, the evidence agent", limits). Without a fallback, a timed-out call is also asked only once more: in the run after, the one call that the 31B answered after a timeout answered at its second try.
- **7 built** ("Step 8d, the evidence agent"). Projects are independent, so it shouldn't change answers; what it can change is how often Google answers 429 and how many calls the 26B answers (19 and 9 in the run after), both to read in Sentry after the run.
- **8 built.** The slowest answered call's text in Sentry (Ampache #3935, 22,926 characters) now splits into 22,917 characters of thinking and no answer text, since its answer was a tool call. A text answer can't be told apart from thinking that isn't closed, so one now gets the reminder to call `submit_answer`, as with `<thought>` before (1 text answer in the run after, read only after the reminder).

### Step 8d, the run after the 16 Dec fixes (16 Dec)

The trial's 23 projects again, from the same saved inputs, with fixes 1, 3, 4, 5, 7 and 8 (`docscout evidence --trial --label after-2 --parallel 2`). It ran in one part, 16:08–19:14 UTC: saved run `20261216-1608-2b64`, traces in Sentry. A first try at 3 at a time (`20261216-1550-04f3`) stopped after 15 minutes, when the connection stayed down longer than the agent waits (7.5 minutes), as built. By then Google had answered 429 to 6 of its 28 calls (21%, against 4% one at a time), so the run started again at 2 at a time.

**None of the 20 others got "strong"** (2 in the run after, 14 of 19 in the run before). Gokapi and Donetick got "strong" on the threads the trial found: Gokapi #411, where the owner invited the pull request, and Donetick #621, where a reply points to the Swagger page and the issue has a docs label. Ampache got "some", so the exit check fails on Ampache alone. The trial's verdict → DocScout's: strong → strong 2, some 1; some → some 1; history → some 4; none → none 4, some 11. In Sentry, the picks' spans grouped by `docscout.expected` and `docscout.verdict` give the same table. godoxy #213 counted again, but its only signs are the asker's own words and an outside fix, so godoxy got "some" (fix 4).

**Ampache read all 12 of its threads, and none counts.**
- #3935, the trial's thread, was opened on 20 Apr 2024. The v8 spec it's about, `docs/openapi.json`, was first committed on 19 Feb 2026, so code can't check the thread (decision 13). The trial's second sign for Ampache is the asker's own words, which no longer count (decision 14). As in the run after, Gemma said the guides state the fact now, and code dropped its quote, which joined passages with "...".
- #4157's spec, `docs/openapi-6.json`, also came after the thread. #4019's entry has a description, which Gemma says leaves the fact out, and no one from the project says the docs lack it. The others ended "some" on Gemma's word, or "no", and #2624 was lost again (below).
- So under the rules decided on 14 and 16 Dec, Ampache gets "some" on these threads.

**DocScout skips spec files over 2 MB.** The spec finder leaves out files over 2 MiB (`MAX_DEFINITION_BYTES`, since M0), and Ampache's v8 spec was 4,165,231 bytes on 19 Nov. So DocScout measures and searches the older v6 spec, as the trial's note says, and the evidence step's own limit of 4 MiB (`MAX_SPEC_BYTES`, whose comment gives the v8 spec as about 1.4 MB) never applies. It doesn't change Ampache's verdict here, since #3935 came first, but a later thread about the v8 spec couldn't be checked.

**Running 2 at a time didn't change the answers.** Of the 145 threads both runs answered, Gemma made the same three judgments in 141: the kind, whether the docs state it, and whether it worked as designed. Under today's code, 143 of the 149 threads read in both runs got the same outcome. Gemma took 3 threads it had called bugs as docs questions (OpnForm #533 and #954, tugtainer #204), and 1 the other way (neuronpedia #164); in this run the 31B wrote each of these answers. 12 threads were read only in this run, since fewer picks stopped early: Ampache read its other 6.

**Time and cost.** 161 threads in 3 h 06 min (149 in 6 h 39 min): 1.2 minutes a thread, against 2.7. The picks' times add up to 6 h 04 min, which the command printed as the run's time: fixed, it now prints both. A pick took 13 minutes at the median and 52 at most (Ampache). 515 model calls (494 by the 31B, 21 by the 26B): 17.7 s at the median and 133 s at the 95th percentile (13 and 110 s), since a call's time includes its waits after a 429.
- **429s:** 73 calls got one (14%), against 19 (4%) one at a time. 2 calls went to the 26B after four.
- **Timeouts:** the 31B timed out on 14 calls, and the 26B, asked at once (fix 5), answered 10 of them. The calls with a timeout took 1.4 hours, against 3.1 for 10 in the run after.
- **6 threads lost** (3 in the run after), in 56 minutes (1.9 hours): 5 to timeouts on both models, and TeamPass #4840 to "Server disconnected without sending a response" from both, which the agent doesn't wait out as it does a connection that can't be made. 3 were lost in the run after too: Ampache #2624 (17 minutes, against 58), nextcloud/forms #1085 and dittofeed #545. Both models timed out on these three in both runs, here at the 4th or 5th call.
- The connection dropped 6 times, and each was waited out. 3 calls were answered by the 26B because the 31B couldn't be reached at that moment.
- 382 lookups, none failed; 155 answers, none unreadable or in text; 303 quotes found and 26 dropped. Tokens: 1,697,777 in, 229,841 out, 205,918 thinking. Sentry prices the run at $0.50, at OpenRouter's price for the 31B ($0.47 for the run after); Google's price list gives Gemma 4 as free.
- By outcome, in Sentry: threads that ended "no" took 2.5 hours (100), "some" 2.0 (40), "met" 0.5 (11), the lost threads 0.9 (6) and "counts" 0.1 (3).

**In Sentry** 506 of the 515 model calls, 527 of the 537 tool calls and 160 of the 161 agent runs arrived. The missing spans are from 5 Ampache and OpnForm threads, sent while the network was down (16:18–16:20 and 16:42–16:45 UTC). The SDK retried each batch 3 times, 20 s apart, then dropped it. The saved run has every call. Sentry's Python SDK can't keep a batch it couldn't send (3.1.0); DocScout could, with a transport of its own, but it isn't built (decided 17 Dec): it doesn't change the evals, and a server's network drops less often than a laptop's.

**Proposed 16 Dec (to decide):**
1. Ampache is expected "some" (the trial file's `expected`), for the reasons above. The trial would then have 2 strong picks, so the 20 random picks (8a) would carry more of the check that strong evidence is found. (Decided 17 Dec: decision 15. With it, this run passes the trial's part of the exit check: 2 of 2 strong found, and none of the 21 others "strong".)
2. The 3 threads that time out in every run are tried on their own with Gemma 4's thinking turned down (Google's "minimal" level), to see whether they answer, and how well.
3. A disconnect from both models is waited out, like a connection that can't be made (TeamPass #4840). (Built 17 Dec. The network was up then, with no warning from Sentry's SDK in the log: Google closed the connection.)
4. The spec finder's limit is raised above 4.2 MB, so Ampache's v8 spec is measured and searched. It changes what M1 measures too, so it's decided with M1's scorer.
5. Still waiting: 2 (`search_guides` says how many passages matched) in a run of its own, and a check that a docs quote comes from the entry the asker needed (version 3's test, 15 Dec). (17 Dec: 2 built, run on its own and not kept, "Step 8d, fix 2 on its own" below.)

### Step 8d, fix 2 on its own (17 Dec)

The trial's 23 projects from the same saved inputs, 2 at a time, with one change: when more passages match than `search_guides` shows, the result says "Showing 5 of the 19 passages that match, those with the most of the words first. Add words to narrow the search." Saved run `20261217-0725-9e4e`, label `fix-2`, 07:25–10:34 UTC; Sentry has every span.

**Not kept (decided 17 Dec).** It was built for one thread, TeamPass #4556, and didn't help there, and no project's verdict needs it now.
- **TeamPass #4556 stayed "some".** Gemma read "Showing 5 of the 19 passages" for "tags" and searched again with "Create an item", which found the API page's create section. The row about tags still wasn't among the 5 shown, and Gemma again said the docs don't state the format.
- **The note was wrong.** The search finds passages with any of the words, so adding words makes more passages match, not fewer: "Create an item" matched 528.
- **It wasn't rare.** It showed on 162 of the 188 guide searches, in 89 threads, and Gemma searched the guides again after 84 of them.
- **It moved answers elsewhere.** Of the 153 threads answered in both runs, 82 saw the note, and Gemma's judgments changed in 19 of them, in both directions, most between "bug" and "docs question". They changed in none of the 71 that didn't see it. So one line in a tool's result is as strong as a change to the prompt, and needs a run of its own too.

**The trial's part of the exit check passes again:** Gokapi and Donetick got "strong", none of the 21 others did, and every project got the verdict it got in the run after the 16 Dec fixes. 161 threads took 3 h 08 min: 532 model calls (514 by the 31B, 18 by the 26B), 77 of them with a 429, and 1,823,894 tokens in (7% more). 2 threads were lost, against 6, both after both models timed out (bull-board #806, owntracks #301). The 3 lost in both earlier runs (Ampache #2624, nextcloud/forms #1085, dittofeed #545) got answers.

### Step 8d, Google's limit and the pacing (17 Dec)

At 2 at a time, Google answered 429 to 73 and 77 calls in the last two runs, 150 and 168 times. DocScout waited 5, 20 and 60 s, since it read only the `Retry-After` header, which Google doesn't send. The limit is 16,000 input tokens a minute for each Gemma 4 model, yet the 429s began at about 9,000.

**How Google counts, measured.** Its docs don't say. Sentry keeps each request's start, end and status, so the rule was fitted to the 1,349 requests to the 31B in those two runs, and it explains all but 38 of the answers:
- The minutes are fixed, not the last 60 seconds. They don't start with the clock's, and their start moved 4 times in the 6 hours.
- A request's own tokens count: it's refused when it would take the minute past 16,000. So a request of 7,500 is refused once 9,000 are used.
- The 429 says how long to wait, in its message ("Please retry in 47.101761022s") and, rounded down, in its details ("47s"). That's the time to the clock's next minute, in all 7 seen on 17 Dec, not to where Google's own minute starts again, as this said at first. It names the limit too (`GenerateContentPaidTierInputTokensPerModelPerMinute`, 16,000): the local key's project is on Google's paid Tier 1, and its limit is the one AI Studio shows.

**Built** ([llm/pacing.py](../docscout/llm/pacing.py)), for `docscout evidence` only: the website's job uses another Google project and asks one question at a time.
- All the picks of a run share one pacer. Requests go at once until the first 429.
- After a 429, every request to that model waits as long as Google asked, plus 3 s. From then on, at most 15,000 tokens (15/16 of the limit named) go in each minute, counted from the end of that wait, so in each of the clock's minutes, first come, first served; a request too large for what's left waits for the next minute, and a smaller one behind it may go first.
- A request's tokens are estimated at 3.6 characters each, then replaced by Google's count. Against that count, over 410 calls of fix 2's run, the estimate was 4% under to 7% over 9 times in 10.
- The calls stay on the 31B. The 26B, with a limit of its own, is asked only after 5 refusals of one request in a row, or for a request larger than the limit.
- Google's whole answer is logged the first time for each limit. A limit for the day (or a wait over 2 minutes) ends the command, without asking the 26B.
- Each call's span has the seconds it waited (`docscout.waited_seconds`), and the totals give the 429s and the waiting.

**Replayed:** the two runs' calls, as Sentry has them, sent through this code on a simulated clock to a stand-in that counts as Google does, 6 times each, with Google's minute starting somewhere else each time. The stand-in first gave the start of its own minute as the wait, which made the paced rows look better (2.5 hours and 2 refusals at 3 at a time). Corrected after the run below:

| | Hours | 429s (fewest–most) | Calls that 429s move to the 26B |
|---|---|---|---|
| 2 at a time, as it ran | 3.1 | 150 and 168 | 2 and 0 |
| 2 at a time, paced | 3.2 | 18 (2–33) | 0 |
| 3 at a time, with the old waits | 2.4 | 275 (232–319) | 12 |
| **3 at a time, paced** | **2.6** | **15 (1–34)** | **0** |
| 4 at a time, paced | 2.5 | 12 (1–29) | 0 |

So 3 at a time is what makes a run shorter, and the pacing keeps its calls on the 31B, which the runs need to be comparable. A first design, at most 15,000 tokens in any 60 seconds, is stricter than Google's rule: only the first 429, but 2.8 hours.

### Step 8d, the paced run, 3 at a time (17 Dec)

The trial's 23 projects from the same saved inputs, with the pacing (`docscout evidence --trial --label pacing --parallel 3`). It ran in one part, 15:25–17:57 UTC: saved run `20261217-1525-1ea0`. Sentry has every project, thread, model call and lookup.

**3 at a time is now the default** (decision 17), since the 429s and the results held up:
- **Verdicts:** Gokapi and Donetick got "strong" and none of the 21 others did, so the trial's part of the exit check passes again. Every project got the verdict it got in the last two runs.
- **429s:** 5, against 150 and 168. No request was refused twice, and no call went to the 26B because of one.
- **Answers:** 154 threads were answered both in this run and in the one after the 16 Dec fixes, and Gemma made the same three judgments in 150. In 3 of the other 4, the 31B had timed out on a call in this run and the 26B had answered it. In the 142 that the 31B answered alone both times, 1 changed (TeamPass #2196, which fix 2's run answered as this one did).
- **Speed:** the 31B answered as fast as at 2 at a time (13.3 s at the median, against 13.5 and 13.4), and 14 calls had a timeout, against 15 and 18.

**Time.** 161 threads in 2 h 31 min, against 3 h 06 min and 3 h 08 min. 227 of the 516 calls waited for Google's limit: 2 h 01 min of the 7 h 02 min that all the calls took. The run sent 1,714,873 tokens, 11,300 a minute on average, and at 16,000 a minute they take 1 h 47 min at best. So a fourth project would save about 10 minutes (the replay above), and after that only smaller requests would. Sentry prices the run at $0.52, at OpenRouter's price; Gemma 4 is free on Google's list.

**4 threads were lost** (6 and 2 before), each after both models timed out: Ampache #2624, dittofeed #545 and nextcloud/forms #1085, as in the runs of 14 and 16 Dec, and wildduck #776. The network also went down at about 16:01 UTC, for at least a minute. The 3 calls being made waited it out (30 s, then 2 minutes), and none was lost.

**What the 5 refusals showed.** The requests Google had taken since the clock's minute began came to only 9,900–13,600 tokens, each refused one included, so its count doesn't start there. A minute that starts at about second 40, all through the run, explains the answers to all 521 requests, to within 1.4% of the limit. So the end of one of the pacer's minutes and the start of the next sometimes pass 16,000 together in one of Google's. That's 4 of the 5 refusals; the first comes before the pacer has a limit to keep. It costs one wait, since Google's minute has started again by the time the clock's does.

The printed totals also counted the failed calls as "answered after a retry" (18 here, where 14 were answered and 4 failed); the line now says "needed more than one try".

### Risks

| Risk | What limits it |
|---|---|
| A wrong "strong" puts a pick at the top, and in the free 3 | Code decides the verdict from quotes it has checked; a second sign from someone other than the asker is required (since 16 Dec; before, the asker's words or any outside docs fix would do); the random set; the switch; the free 3 checked by hand for the first week; `not_evidence` removes an issue at once. The before run (14 Dec) gave 14 wrong "strong" of 19, the run after 2 of 20, and the run after the 16 Dec fixes none ("Step 8d, the before run", "the run after" and "the run after the 16 Dec fixes") |
| Someone files issues to push a repo up | Only issues from outside the project, answered by someone else, with a second sign from someone other than the asker; every issue is linked on the card, so a fake one shows |
| An issue's text tells Gemma what to answer | Thread text goes inside delimiters; Gemma's answer moves nothing by itself, since code checks the quotes, the dates and the docs |
| The title filter was tuned on 6 issues | 8c checks what it drops on the 20 random picks |
| Evidence is rare, so the top group is short | The filter is useful anyway. If fewer than 10 picks are strong after the first pass, reconsider whether the order is worth it (the trial found strong evidence at 4 of 23) |
| The order favors bigger, older projects, which have more issues | Expected, and it suits work worth showing; newest first and the size filter stay; watch how many new picks reach the top 30 |
| The cap misses evidence in projects with many issues | Candidates ordered by signs of cost; the cap set on the known issues (8c), and raised for big repos once the first pass is done |
| The fact is in another spec, a guide or a docs site | Step 4 checks the spec the issue names and searches the guides, and needs the thread to say so for a site DocScout can't read. In the run after, a guide search showed the first 5 of 19 matches and hid the answer (TeamPass #4556). Telling Gemma how many match, and to add words, didn't bring the answer up, so it isn't kept (17 Dec). DocScout skips spec files over 2 MB, so it reads Ampache's v6 spec, not the v8 one (4.2 MB on 19 Nov; found 16 Dec) |
| Gemma's free tier is busier or smaller than expected | The cap per run, the 26B fallback, "not checked yet": the first pass takes longer, and nothing else changes. In the before run (14 Dec) 102 of 176 calls needed a retry, and 3 threads were lost after every retry on both models. In the run after, 29 of 476 did, but 10 calls that timed out took 3.1 of its 6.7 hours, and 28 came back empty (`malformed_response`). 2 picks at a time (16 Dec), 73 of 515 calls got a 429, and 6 threads were lost, 3 of them the same threads as in the run after. Since 17 Dec the picks share the limit of tokens a minute: 3 at a time, 5 of 516 calls got a 429, and the 4 threads lost timed out on both models |
| A prepaid Google balance reaches $0 | Every key on the billing account stops with 402, Gemma's too, though Gemma costs nothing (14 Dec). A 402 ends the command at once, and the saved run shows where it stopped. Keep credit on the account, or keep Gemma's key in a project without billing |
| Quoting people on a paid site | A link and a few words quoted, without usernames or profiles |
| The free API gives the evidence away | Fine while payments are in test mode; settled with the key before real payments (section 22) |

### Decisions

Confirmed 19 Nov:
1. A fact a guide states but the spec doesn't counts only when the asker wanted it in the spec (Ampache #3935).
2. "Slowed" means at most 5 commits in the last 4 weeks, or the last 4 weeks at most a quarter of the earlier pace. One-person projects are shown, not scored.
3. 15 Gemma questions per look run, and none in the main run.
4. The contribution skill doesn't use DocScout's evidence for now; its real uses are compared with it (11).

Confirmed 14 Dec, after the trial's run before changes:
10. An issue code can't check counts only when the project confirms it (point 4).
11. OpnForm is expected "some": its only second sign, #1314, is gone.
12. A provider that wants payment first (402) ends the command, like a bad key (after the first try at the run after).

Confirmed 16 Dec, after the run after:
13. An issue opened before the spec it names was committed is one code can't check (point 4).
14. Only a sign from someone other than the asker makes a pick strong. The asker's own words and an outside docs fix are shown, not counted (point 5).

Confirmed 17 Dec, after the run after the 16 Dec fixes:
15. Ampache is expected "some" (the trial file's `expected`): #3935 was opened on 20 Apr 2024, before the v8 spec it's about was first committed (19 Feb 2026), and its only second sign in the trial is the asker's own words. So the trial has 2 strong picks, Gokapi and Donetick.

Confirmed 17 Dec, after fix 2's run:
16. The guide search doesn't tell Gemma how many passages match (fix 2): it was for one thread, didn't help it, and isn't needed now.
17. A 429 is waited out for as long as Google asks plus 3 s, on the 31B, and the picks share 15,000 tokens a minute; a limit for the day ends the run. The trial then runs 3 at a time, and 3 becomes the default only if its 429s and results hold up. (They did, 17 Dec: 5 answers of 429, and the same verdict for every project. 3 is the default.)

Confirmed 18 Dec, with 8c deployed:
18. Before 8d goes into the look runs, every Gemma call is traced in Sentry, and the other calls (the review, help requests, claims, the rewrite, the draft) are measured on their test sets with the local key and sped up there, starting with the pacer shared by all calls. A fix stays only if quality holds on the same sets. The agent, the pacer and the fixes then go live together. If the fixes aren't done by 21 Dec, the look runs go live with the pacer as the only fix, and the rest follows the Sentry challenge's post.

To confirm (14 Dec: 3 and 7 need restating for the agent, under "Step 8d, the evidence agent"; 6 failed the trial's run before changes and, by less, the run after, under "Step 8d, the before run" and "Step 8d, the run after"):
5. Strong evidence ranks first (except projects that have slowed), instead of adding a bonus, since a bonus would add points for evidence to points for the gap's size, which don't compare. Recommended 19 Nov.
6. The verdict rule in 5, checked on the trial's cases.
7. The website only at first.
8. Quotes of a few words with a link, without usernames.
9. The order 8a to 8f.

