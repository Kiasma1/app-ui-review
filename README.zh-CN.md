# ![App UI Review](banner.png)

<p align="center"><a href="README.md" lang="en">English</a> · <strong>简体中文</strong></p>

**让 Agent 沿着用户的操作路径逐屏检查界面，标出问题，修复后用同一组场景复验。**

这份 [Agent Skill](https://agentskills.io/specification) 适用于 Windows、Android、iOS 和 Web。从一张脱敏截图就能开始。项目可以运行时，还能检查弹窗、键盘、滚动、保存和返回。默认只评审，修改源码需要单独授权。

[技能分工](#技能分工) · [评审流程](#评审流程) · [接入你的 Agent](#接入你的-agent) · [第一次评审](#第一次评审) · [报告与画布](#报告与画布)

## 技能分工

`app-ui-review` 负责把一次用户任务拆成可检查的场景，汇总证据，记录哪些地方还没测。**只看截图时，可以单独使用它。**

```mermaid
flowchart LR
    R["app-ui-review<br/>统筹评审与复验"]
    R -.-> Q["ui-qa<br/>操作验证与结果回读"]
    Q -.-> K["Midscene.js<br/>在 Agent 专属桌面操作"]
    R -.-> D["design-intelligence<br/>辅助视觉评审"]
    R -.-> H["frametack 技能<br/>画布操作指南"]
    H -.-> C["FrameTack CLI<br/>采集与导出"]
    R --> P["review.py<br/>生成报告与画布"]
    P --> C
```

虚线表示按需协作，实线表示生成报告时的脚本调用。

- **要操作应用**，可用 [ui-qa](https://github.com/Kiasma1/ui-qa) 测试 Windows 和网页，也可复用已获准的项目测试。宿主为每位 Agent 分配独立来宾，UI QA 核对归属后用 Midscene.js 操作。Windows 原生控件需要 Windows 来宾。缺少可用桌面时继续审阅现有证据，单列未测交互。
- **要判断设计**，可用 `design-intelligence` 辅助检查信息层级、阅读顺序、对比度和遮挡。由能看图的 Agent 或人工对照原图做判断。
- **要在图上讨论**，用 [FrameTack](https://github.com/Kiasma1/frametack) 导入截图、采集离线网页，并导出可批注的交互画布。配套的 [frametack 技能](https://github.com/Kiasma1/frametack/tree/main/skills/frametack) 提供审图和跟踪修复的操作指南，可按需安装。安装方法见[报告与画布](#报告与画布)。

## 评审流程

- **仅截图。** 审图后列明未测交互，交付后结束，无须扫描项目或启动应用。
- **获准运行应用。** 盘点任务范围内的入口和状态，在隔离环境采集。缺少 FrameTack 时仍可交文字表。
- **已有报告。** 先核对版本、问题编号和最新反馈，只复查相关项目。缺少新证据时保留待核。

```mermaid
flowchart TD
    A["已有截图<br/>核对设备和状态"] --> C["按任务逐屏检查<br/>列出问题和未测项"]
    B["可运行项目<br/>记录操作和画面"] --> C
    C --> D["交付评审表或画布<br/>由你决定是否修复"]
    D -->|只评审| E["保留原图和建议"]
    D -->|授权修复| F["修复后同条件复测<br/>对照新旧证据"]
    F -->|问题仍在| D
    F -->|通过| G["附上证据并标记<br/>已复核"]
    F -->|证据不足| H["保留待复核状态"]
```

**以搜索页的键盘遮挡为例**，随着证据增加，同一个问题的结论会怎样变化？

| 拿到的证据 | 可以写进报告的结论 |
| --- | --- |
| 一张截图 | 第五条结果的摘要被遮住，能否滚动查看仍待验证。 |
| 滚动到末尾的操作记录 | 列表已到底，摘要仍有一行不可见。建议为列表预留键盘高度。 |
| 修复后在同一设备上重测 | 摘要已完整显示，点击末项也打开了对应详情。将新证据关联到原编号 `SEARCH-01`。 |

## 接入你的 Agent

不同的 Agent Harness 共用同一个入口 [SKILL.md](SKILL.md)。支持技能发现的工具可以直接加载它，自建 Agent 也可以按文件路径读取说明。

### 支持自动发现 Skill

[下载 ZIP](https://github.com/Kiasma1/app-ui-review/archive/refs/heads/main.zip)，解压后把包含 `SKILL.md` 的目录改名为 `app-ui-review`，连同 `scripts/` 和 `references/` 一起放到项目中。以下路径从项目根目录起算。

| 运行环境 | 项目中的安装位置 |
| --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/app-ui-review/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) · [OpenCode](https://opencode.ai/docs/skills/) · [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) · [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/app-ui-review/` |
| 其他支持 Agent Skills 的工具 | 将 `app-ui-review/` 放入该工具配置的技能目录 |

在技能列表中选择 `app-ui-review`，或在任务里写明技能名。不同工具的调用语法各异，下面的提示词可以直接用自然语言发送。

### 没有技能菜单或使用自建 Agent

在 Agent 可以读取的工作目录中执行一次。

```sh
git clone https://github.com/Kiasma1/app-ui-review.git
```

让 Agent 先读 `app-ui-review/SKILL.md`，从该文件所在目录查找引用的文档和脚本。

### 只能在对话中提供材料

把技能说明和脱敏截图一起交给支持看图的 Agent，要求返回评审表。没有视觉能力时，可以先列检查清单，再交给能查看原图的人或模型判断。

## 第一次评审

把下面这段话和两张截图一起发给 Agent。换成自己的页面名称和操作即可。

```text
请按 app-ui-review 评审这两张搜索页截图，一张收起键盘，一张展开键盘。
用户的目标是找到并打开最后一条结果。请对照两张图，先说值得保留的设计，
再按影响排序列出问题。每条写明位置、可见现象、影响和最小改法。
把还需要滚动或点击才能确认的事项单列。只评审，不改代码。
```

<details>
<summary>有可运行的项目时，检查完整操作路径</summary>

```text
请按 app-ui-review 在隔离测试环境检查书架搜索，使用测试账号和模拟数据。
先列出首次打开、空结果、长标题、键盘展开、打开末项和返回列表这六个状态。
逐项记录截图与操作结果。不能验证的项目说明原因。只评审，不改代码。
能导出画布时把问题标在原图上，否则直接交付评审表。
```

平台操作见 [Windows 与 Web](references/platforms.md) 和 [Android 与 iOS](references/mobile.md)。

</details>

<details>
<summary>修复后，带着同一问题编号复查</summary>

```text
请按 app-ui-review 复查 SEARCH-01。用上次的设备、字体、缩放和搜索词重现问题。
保留旧图，附上新版截图。滚动到末尾后查看摘要，再点开末项核对书名。
分别报告画面变化与操作结果。缺少真机证据时保留未测项。
```

</details>

## 报告与画布

**用能看图的 Agent 输出评审表，无需安装命令行工具。** 要运行 [review.py](scripts/review.py) 的 `collect` 和 `publish`，需要本地命令执行权限、Python 3、Pillow、Node.js 22+ 和 [FrameTack CLI](https://github.com/Kiasma1/frametack)。采集离线网页还需 Playwright 和浏览器。

```sh
npm install -g https://github.com/Kiasma1/frametack/archive/refs/heads/main.tar.gz
frametack --help
```

确认帮助中列出了 `capture`、`audit`、`feedback`、`export` 和 `track`。使用可信的本地源码时，可将 `FRAMETACK_CLI` 设为 `bin/frametack.mjs` 的绝对路径。默认情况下，`review.py` 优先查找 `frametack`，找不到时兼容原先的增强版 `html-canvas`。

| 想做的事 | 打开哪个文件 |
| --- | --- |
| 按问题筛选、查看原图、对比新旧版 | `report.html` |
| 在具体位置留言，保存批注副本 | `canvas.html` |
| 核对哪些画面已采集、重复或缺失 | `evidence.json` |
| 保留工作画布，回读导出时的反馈 | `board/` 和 `feedback.json` |

[从一张截图生成报告，查看完整命令与示例](references/workflow.md) · [查看技能入口](SKILL.md)

`publish` 只在本机写文件。报告和画布都包含原图，分享前请检查截图、账号信息和批注。

采集告警和重复对单独列在采集质量栏。核对重复画面后再判断场景是否覆盖。行为检查保留原报状态、证据编号及附件摘要。附件缺失或无效时，通过标为待核，失败继续显示。请只填脱敏的简短说明，报告不嵌入附件日志和路径。

运行集成测试前，将 `FRAMETACK_CLI` 设为[已测试版本](https://github.com/Kiasma1/frametack/tree/120a78af8b6d814ea30a84dc9a5ee35d824e9554)的 `bin/frametack.mjs` 绝对路径，再执行 `python -B -m unittest discover -s tests`。未设置时仅运行独立测试。

### 可选的后续流程

[按原问题复验](references/recheck.md)时保留原画布和离线副本，新结果另存。

**[新的 UI QA 证据](references/workflow.md#ui-qa)**　Windows 和网页的专属来宾截图获准并脱敏后，用 `mode: "guest"` 采集。先核对构建和实际结果，例如重开后的文件内容。再将结果填入 `review.json` 的 `checks`，标记 `source: "ui-qa"`，附用例编号、预期、实测和相对证据路径，按常规流程发布。Midscene 原始 HTML 和模型响应留在私有环境。仅有视觉观察时，行为检查保留待核。

**历史证据**　已有[回归包](references/workflow.md#qa-import)和[已结束的前台会话导出包](references/workflow.md#foreground-import)仍可分别通过 `--qa-dir` 和 `--foreground-dir` 按原格式只读导入。报告保留各自结果和冲突，供复测使用。行为通过不会自动关闭视觉问题。
