---
name: propose-api-docs-contribution
description: Help a technical writer choose a project from DocScout's open picks (open-source REST APIs with measured gaps in their API docs, whose maintainers merge outside pull requests) and propose the docs work to its maintainers in an issue backed by checked evidence. Use when someone wants to pick an API docs project to contribute to, compare DocScout's picks, or draft an issue offering to improve a project's API reference.
license: MIT
compatibility: Needs web access to DocScout's API (https://docscout-web.onrender.com/api, free, no key), shell access, and the GitHub API through the GitHub CLI (`gh`, logged in) or a GitHub token in GITHUB_TOKEN.
---

# Propose an API docs contribution

You're helping a technical writer go from DocScout's open picks to an issue that proposes a docs contribution to a project's maintainers, backed by evidence they can check in a minute. There are four steps, and each ends with the writer deciding:

1. **Shortlist** the picks that fit the writer.
2. **Recommend one,** after ruling out the picks they shouldn't take.
3. **Gather evidence** that the gap costs the project's users or maintainers something.
4. **Draft the issue** when the writer asks, then go through every claim with them.

Never post, comment, open a pull request or contact maintainers yourself. The writer posts the issue, in their own words.

## DocScout's API

DocScout checks every listed pick every 6 hours. Its API is free and read-only, and needs no key:

- `GET https://docscout-web.onrender.com/api/picks`: open picks, best first, 50 a page, each with a summary and a `detail` link. Parameters:
  - `q`: what the project is about, as in the website's search ("ai", "payments", "go"). Every word must match;
  - `size`: `small`, `medium` or `big`, the size of the job;
  - `help=1`: only picks whose maintainers asked for this work;
  - `sort=latest`: newest first;
  - `page`, and `limit` from 1 to 100.
- `GET https://docscout-web.onrender.com/api/picks/OWNER/REPO`: one pick, with every field the website shows.

What the fields mean:

- `headline` and `findings`: the biggest gap, then the others, measured in `gap_file`. `gap_file_url` links the file at the commit DocScout measured;
- `effort`, `work` and `work_left`: the size of the job, the operations or endpoints that need work, and how many are left once claims are taken off;
- `published`: where the docs can be read without installing the project. Empty means DocScout found no published docs;
- `check_manually`: places the docs might live that DocScout couldn't read;
- `issues`: maintainers' requests for this work. `related`: other issues about the API docs;
- `claimed`, `partly`, `claimed_out` and `stale_offers`: the open pull requests and offers DocScout found, as of `checked`;
- `requirements`: a CLA, a DCO sign-off or an AI-contribution policy, each with the sentence DocScout matched;
- `local_setup`: easy (Docker, compose or a devcontainer), documented, or unclear;
- `outside_prs`: pull requests from outside contributors merged in the last 180 days;
- `why` and `first_steps`: why the docs matter, and where to start, written by Gemma from the measured gaps;
- `suggestion`: where the fix goes, such as the code annotations when the spec is generated.

DocScout's findings come from code and a model, and they can be wrong (see "DocScout's known misreads"). Check anything you'll repeat to the writer or to a maintainer.

## Tools

- **The GitHub API:** prefer the GitHub CLI if it's installed and logged in (`gh auth status`): `gh api`, `gh search issues`, `gh issue view`. Otherwise use `curl` with `-H "Authorization: Bearer $GITHUB_TOKEN"`. Never print or save the token.
- Issue search needs `is:issue` in the query, and hits GitHub's secondary rate limits quickly. Space searches out, and pause after a 403.

## 1. Shortlist

Ask the writer what they want, or use these defaults and say you did:

- any kind of project, ranking ones in their languages higher if they name some;
- any size of job;
- docs published as pages (`published` not empty): a reference that can only be read by installing and running the app means more work and fewer readers;
- up to 5 candidates.

Use `q`, `size` and `help` to keep the list short, instead of reading every pick. Then read each candidate in full.

## 2. Rule out, then recommend one

For each candidate, check these on GitHub before recommending it:

- **Platform terms.** Rule out a project that only works by breaking another platform's terms of service: an unofficial client or an automation of a consumer app such as WhatsApp or Instagram, or scraping a site that forbids it. Check what the project integrates with, and whether it uses an official API. Say why you ruled it out. A writer who learns this after a maintainer has approved their plan loses the work and the goodwill.
- **Someone already on it.** DocScout's claims are as of `checked`. Look through the repo's open issues and pull requests for anyone working on the same docs, including an issue where a maintainer accepted someone's plan: DocScout doesn't count those yet. If someone is on it, move on, or name the part that's left.
- **Requirements.** Find each `requirements` sentence in the repo (CONTRIBUTING, the README) and read it in context. Read CONTRIBUTING for rules about AI-assisted contributions, and tell the writer what it asks of them.
- **The gap is still there.** Open the gap file on the default branch, and check the headline in a few places.
- **The published docs.** Follow the links in `published`, and check that the published reference is built from the file DocScout measured.

Recommend one, with the reasons in a few lines: the gap, where the docs are published, outside pull requests merged recently, nobody on it, the requirements, and anything that would slow the writer down. Give each runner-up a line. The writer decides.

## 3. Gather evidence

The strongest proposal shows what the missing docs cost: past issues where a user lost time, or a maintainer spent time answering, because the reference didn't say something.

**Find candidates without reading everything:**

- Search the repo's issues, open and closed, for the endpoints, fields and parameters the gap names, and for words such as "swagger", "openapi", "docs", "documentation", "example", "parameter" and "field": `gh search issues --repo OWNER/REPO "..."`.
- Read the threads that match, with their comments. Read every issue only when the repo has a few hundred at most.

**An issue counts only if all four hold:**

1. Its question is answered by a fact that belongs in the reference: what a field means, its format, a required prefix, what an endpoint is called.
2. The route or field existed and worked as designed. A bug isn't a docs gap.
3. The reference lacked that fact when the issue was filed, and still lacks it. Find the docs file as it was that day: `gh api 'repos/OWNER/REPO/commits?path=FILE&until=DATE&per_page=1'`, then the file at that commit. A rewrite can remove descriptions that were there before, or someone may have added them since.
4. There was a visible cost: days of waiting, a maintainer or contributor answering, or a second issue.

Issues where the user says they looked in the reference are the strongest.

**Rules for what you claim:**

- Don't claim the docs caused an issue unless the thread supports it. If the user was following another guide, or used settings the project doesn't have, leave the issue out.
- Read who wrote each message, and give events in their order. Two related issues can come from two different people.
- Check the whole published reference before saying something is missing: tags, examples and their sample values, and other pages.
- Name the exact gap the evidence supports, not the whole set of gaps.
- Say "probably" rather than "would have prevented".

For each candidate, write down the link, the quote that shows the question and the cost, what the reference lacked (with a link to the file at that date), and how you checked. Keep a line for each one you rejected, and why. Show the writer the best three to five, and let them choose.

## 4. Draft the issue

Draft only when the writer asks. These choices worked:

- Open with what the gap costs users and maintainers, while keeping it true.
- Name what's missing concretely: "almost none of the parameters have a description", not "there are gaps".
- Use few numbers, and round them ("two of about 150"). A list of exact counts reads as machine-made.
- Cite the chosen issues in a line or two each: what the user tried, what the reference didn't say, and what it cost.
- Propose a small first pull request that's easy to review, such as one tag or group of endpoints, and say where the change goes: the spec file, or the code comments it's generated from.
- Don't name a branch unless it matters.
- Keep it short, and in the writer's voice.

Hand over the draft with the link and the quote behind every claim in it, and mark anything you couldn't confirm. Then go through the claims with the writer, one at a time.

## Before handing anything over

- Every number and fact comes from something you fetched in this session.
- Every claim has a link, and a quote where it's about what someone said.
- The cited issues support what the draft says about them.
- The writer knows what you couldn't check.

## DocScout's known misreads

Check these when they come up:

- "CLA required" can be flagged when the text says there's no CLA.
- An AI-contribution policy can be matched from any line that mentions AI, such as a changelog entry or a feature list.
- A spec in a test fixture can be measured as the project's API, when it describes another company's API.
- Authentication can be counted as missing on every endpoint when the README states it once for all of them.
- An offer a maintainer approved isn't counted as a claim unless it's on a help request.
