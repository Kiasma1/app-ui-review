# ![App UI Review](banner.png)

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md" lang="zh-CN">简体中文</a></p>

**Give your agent a user task. See where the interface gets in the way, then run the same checks after a fix.**

App UI Review is an [Agent Skill](https://agentskills.io/specification) for Windows, Android, iOS, and the web. Start with a single redacted screenshot. If you can run the app, follow a task through dialogs, keyboard changes, scrolling, saving, and navigation. The agent reviews by default and only changes code with your permission.

[How the skills fit together](#how-the-skills-fit-together) · [Review workflow](#review-workflow) · [Setup](#setup) · [First review](#first-review) · [Reports and annotations](#reports-and-annotations)

## How the skills fit together

`app-ui-review` breaks a task into steps, gathers evidence, and flags what still needs testing. **For a screenshot review, you can use it on its own.**

```mermaid
flowchart LR
    R["app-ui-review<br/>Plan and review"]
    R -.-> Q["ui-qa<br/>Check behavior and results"]
    Q -.-> K["Midscene.js<br/>Use the agent's assigned desktop"]
    R -.-> D["design-intelligence<br/>Assess the layout"]
    R -.-> H["frametack skill<br/>Guide annotations"]
    H -.-> C["FrameTack CLI<br/>Capture and export"]
    R --> P["review.py<br/>Build the report"]
    P --> C
```

Dotted lines show optional tools. Solid lines trace the calls required to generate a report.

- **Exercise the app.** Use [ui-qa](https://github.com/Kiasma1/ui-qa) for Windows and web interactions, or reuse approved project tests. The host assigns an isolated guest to each agent. UI QA checks that assignment before using Midscene.js. Use a Windows guest for native Windows controls. If the guest is unavailable, review existing evidence and list the interactions that remain untested.
- **Review the design.** The `design-intelligence` skill can help a reviewer check visual hierarchy, reading order, contrast, and overlaps. A person or an agent with vision should inspect the original images.
- **Discuss a specific spot.** [FrameTack](https://github.com/Kiasma1/frametack) imports screenshots, captures offline HTML pages, and exports a board where you can pin comments. Its optional [agent skill](https://github.com/Kiasma1/frametack/tree/main/skills/frametack) explains how to review and track fixes. See [Reports and annotations](#reports-and-annotations) for setup.

## Review workflow

- **Screenshots only.** Review the supplied images and list untested interactions. Stop there without scanning the project or running the app.
- **Authorized app run.** Inventory the requested states and collect evidence in isolation. A text table works without FrameTack.
- **Existing report.** Check the version, issue IDs and current feedback first. Recheck only the relevant claims and leave gaps open without fresh evidence.

```mermaid
flowchart TD
    A["Screenshots<br/>Confirm the state"] --> C["Review each step<br/>Flag any gaps"]
    B["Running app<br/>Record actions"] --> C
    C --> D["Share findings<br/>You choose fixes"]
    D -->|Review only| E["Keep the evidence"]
    D -->|Fix approved| F["Fix and retest<br/>Compare results"]
    F -->|Still broken| D
    F -->|Passed| G["Attach evidence<br/>Mark as verified"]
    F -->|Inconclusive| H["Keep pending"]
```

Suppose the on-screen keyboard covers the last search result. What can the reviewer conclude at each step?

| Evidence | What the report can say |
| --- | --- |
| One screenshot | The keyboard covers the fifth result's summary. We still need to check whether scrolling reveals it. |
| A recording of the list scrolled to the bottom | One line remains hidden even at the end of the list. Reserve space for the keyboard below the results. |
| A retest on the same device after the fix | The full summary is visible. Tapping the last result opens the right item. Attach the new evidence to the original issue, `SEARCH-01`. |

## Setup

Every agent harness uses the same entry point, [SKILL.md](SKILL.md). Choose the approach that matches how your agent loads instructions. The skill instructions, reference guides, and report interface are in Chinese. You can ask a multilingual agent to write its findings in English.

### Agents with skill discovery

[Download the ZIP](https://github.com/Kiasma1/app-ui-review/archive/refs/heads/main.zip), extract it, and rename the folder containing `SKILL.md` to `app-ui-review`. Put the entire folder, including `scripts/` and `references/`, in the appropriate location relative to your project root.

| Agent harness | Project location |
| --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/app-ui-review/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) · [OpenCode](https://opencode.ai/docs/skills/) · [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) · [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/app-ui-review/` |
| Other tools that support Agent Skills | Place `app-ui-review/` in the configured skills directory. |

Select `app-ui-review` in the skill picker or name it in your request. The prompts below use plain language so you can adapt them to your harness.

### Custom agents and tools without skill discovery

Clone the repository into a directory your agent can read.

```sh
git clone https://github.com/Kiasma1/app-ui-review.git
```

Ask your agent to read `app-ui-review/SKILL.md` first and resolve the referenced guides and scripts relative to that file.

### Chat-only tools

Share the skill instructions and redacted screenshots with an agent that can view images. Ask for a table of findings. A text-only agent can draft a checklist for someone who can inspect the originals.

## First review

Attach two screenshots and try this prompt. Substitute your own screen and task.

```text
Use app-ui-review to compare these search screens with the keyboard open and closed.
The user wants to find and open the last result. What should we keep?
Rank the issues by impact. For each one, give the location, what you can see,
why it matters, and the smallest useful change.
List anything that still needs a scroll or tap test. Leave the code untouched.
```

<details>
<summary>Test the whole flow in a running app</summary>

```text
Use app-ui-review to test bookshelf search in an isolated environment
with a test account and sample data. Cover the initial screen, no results,
long titles, the open keyboard, opening the last item, and returning to the list.
Record a screenshot and the outcome for each step. Explain any gaps.
Pin findings to the screenshots if the board is available. Otherwise, return
a table of findings. Review only.
```

Platform guides in Chinese cover [Windows and the web](references/platforms.md) and [Android and iOS](references/mobile.md).

</details>

<details>
<summary>Verify a fix using the original issue ID</summary>

```text
Use app-ui-review to retest SEARCH-01 with the same device, font settings,
display scale, and search term. Keep the original and add a new screenshot.
Scroll to the end, check the summary, then tap the last item and verify the title.
Report visual changes and interaction results separately. Mark any device
checks you couldn't run as untested.
```

</details>

## Reports and annotations

**A vision-capable agent can return a table of findings without a CLI.** To run `collect` and `publish` in [review.py](scripts/review.py), you need local command execution, Python 3, Pillow, Node.js 22+, and the [FrameTack CLI](https://github.com/Kiasma1/frametack). Capturing offline HTML pages also requires Python Playwright and a browser.

```sh
npm install -g https://github.com/Kiasma1/frametack/archive/refs/heads/main.tar.gz
frametack --help
```

Check for `capture`, `audit`, `feedback`, `export`, and `track` in the help output. To use a trusted local checkout, set `FRAMETACK_CLI` to the absolute path of `bin/frametack.mjs`. By default, `review.py` looks for `frametack` first and falls back to the earlier enhanced `html-canvas` CLI.

| To do this | Open |
| --- | --- |
| Filter findings, inspect full-size images, and compare versions | `report.html` |
| Pin a comment and save an annotated copy | `canvas.html` |
| Check captured screens, duplicates, and gaps | `evidence.json` |
| Keep the working board and read the feedback saved at export | `board/` and `feedback.json` |

[Generate a report from one screenshot (Chinese guide)](references/workflow.md) · [Skill instructions](SKILL.md)

`publish` writes files locally. Both the report and the board include the original images. Check screenshots, account details, and comments before sharing.

The report keeps capture alerts and duplicate pairs separate from visual findings. Check a repeated image before counting a state as covered. The behavior section retains each original verdict, evidence ID and attachment digest. Missing or invalid proof puts a claimed pass on hold and leaves a reported failure visible. Supply only redacted descriptions. The report does not embed proof logs or their paths.

For the integration tests, set `FRAMETACK_CLI` to the absolute path of `bin/frametack.mjs` in [the tested checkout](https://github.com/Kiasma1/frametack/tree/120a78af8b6d814ea30a84dc9a5ee35d824e9554), then run `python -B -m unittest discover -s tests`. Without this setting only independent tests run.

### Optional follow-up

[Retest a finding](references/recheck.md) in a new snapshot. Keep the original board and offline copies.

**New [UI QA evidence](references/workflow.md#ui-qa).** Collect approved, redacted screenshots from the assigned guest with `mode: "guest"` on Windows or Web. Verify the build and the actual result, such as the contents of a reopened file. Record each reviewed result in `review.json` under `checks` with `source: "ui-qa"`, the case ID, expected and actual results, and a relative evidence path. Publish normally. Keep raw Midscene HTML and model responses private. A visual observation alone cannot establish a behavior pass.

**Older evidence.** Existing [regression bundles](references/workflow.md#qa-import) and [closed session exports](references/workflow.md#foreground-import) still work with `--qa-dir` and `--foreground-dir` respectively. These read-only importers require their original formats. The report keeps conflicting results visible for retesting. A passing behavior check never closes a visual issue.
