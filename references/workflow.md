# 从覆盖清单到可批注画布

## 用一张截图试跑

以下示例使用独立克隆的仓库。把获准使用的截图命名为 `search.png`，放入旁边的 `review-input/` 目录，在同一目录准备以下两个 UTF-8 文件。从包含 [SKILL.md](../SKILL.md) 的技能根目录运行命令。若技能已装进宿主的技能库，请把 `../review-input` 换成技能库之外的本地测试目录。

```text
工作目录/
├── app-ui-review/        # 技能根目录
│   ├── SKILL.md
│   └── scripts/
└── review-input/         # 本次评审
    ├── search.png
    ├── plan.json
    └── review.json
```

**先检查依赖。** 运行脚本需要 Node.js 22+、Python 3、Pillow 和 [FrameTack CLI](https://github.com/Kiasma1/frametack)。网页采集还需要 Python Playwright 及 Chromium、Chrome 或 Edge。首次安装 FrameTack 时执行下方的 `npm install` 命令。

```powershell
node --version
python -I -B -c "from PIL import Image; print(Image.__version__)"
npm install -g https://github.com/Kiasma1/frametack/archive/refs/heads/main.tar.gz
frametack --help
```

`review.py` 默认优先使用 `frametack`，也兼容旧的增强版 `html-canvas`。要直接使用可信的本地源码，请将 `FRAMETACK_CLI` 设为 `bin/frametack.mjs` 的绝对路径。设置该变量后，可在 PowerShell 中用 `node "$env:FRAMETACK_CLI" --help` 核对入口。手动运行下文命令时，可用 `node "$env:FRAMETACK_CLI"` 代替 `frametack`。

确认有 `capture`、`audit --scan`、`audit --findings`、`feedback --json` 和 `export`。跟踪复验另需 `track`。若缺少命令，先保留清单，用原图做静态评审。

**第一步**　将下方示例保存为 `plan.json`，把环境和场景换成真实信息。示例把真机操作单独列为未测项。

```json
{
  "title": "书架搜索评审",
  "targets": {
    "web": {
      "platform": "Web", "mode": "screenshot",
      "device": "390 × 844 窄屏示意", "version": "demo"
    }
  },
  "cases": [
    {
      "id": "search", "group": "01 搜索", "title": "搜索结果",
      "state": "键盘占位区展开", "target": "web", "source": "search.png"
    },
    {
      "id": "tap", "title": "真机打开最后一条",
      "gap": "只有网页截图，尚无真机操作记录"
    }
  ]
}
```

在技能根目录运行。输出目录 `run-01` 必须尚未创建。以下命令在 PowerShell 和常见 Unix shell 中使用相同的相对路径，macOS 和 Linux 上按环境将 `python` 换成 `python3`。

```sh
python -I -B -X utf8 scripts/review.py collect ../review-input/plan.json ../review-input/run-01
```

**第二步**　打开原图，核对 `run-01/evidence.json` 中的画面编号。把真实结论写入 `review.json`。下面的位置与文字仅用于演示，按原图调整。没有发现问题时使用空数组 `"issues": []`。

```json
{
  "summary": "搜索框和结果层级清楚。优先检查末项摘要遮挡。",
  "reviewed": ["search"],
  "issues": [
    {
      "id": "SEARCH-01", "frame": "search", "severity": "minor",
      "x": 0.23, "y": 0.64,
      "text": "第五条结果的摘要被键盘占位区遮住。为列表留出底部空间，再滚动到末尾复查。"
    }
  ],
  "checks": [
    {"title": "真机点选末项", "status": "untested", "detail": "等待真机操作记录"}
  ]
}
```

**第三步**　在同一个技能根目录生成报告。

```sh
python -I -B -X utf8 scripts/review.py publish ../review-input/run-01 ../review-input/review.json
```

打开 `../review-input/run-01/report.html`。按原样使用示例数据时，应看到 1 张画面、1 张已审、1 条批注、1 项未覆盖。点击“打开批注画布”核对位置。保留整个 `run-01`，下次复查时使用新的输出目录。

## 多场景评审

先列场景和测试边界，再附上截图或离线页面。联机站点先按[平台流程](platforms.md)在受控浏览器中留图。以下示例从技能根目录开始，用另一份独立的 `../review-batch/` 存放计划、截图和操作记录。

### 1　准备 plan.json

每个原生场景一张本地原图，移动与 Windows 可同卷。每个来源填写构建版本和环境。配对时 device 写明设备和方向，state 是同一任务在同一状态的稳定标识。parent 指向前面已声明的旧版场景 id。模板中的未测项应换成真实缺口。

```json
{
  "title":"阅读器 · 界面评审",
  "targets":{
    "desktop":{"platform":"Windows","version":"1.1 · 发行哈希","mode":"guest","device":"Win11 · 浅色 · 默认字体","scale":1},
    "phone":{"platform":"iOS","version":"1.1","mode":"screenshot","device":"iPhone · 竖屏 · 默认字号","scale":3},
    "browser":{"platform":"Web","version":"1.1","mode":"web","device":"Chromium · 中文"}
  },
  "cases":[
    {"id":"find","group":"01 查找","title":"查找结果","state":"已查找","source":"find.png","target":"desktop","stepsText":"打开示例后查找春"},
    {"id":"mobile","group":"02 手机","title":"键盘展开","state":"键盘展开","source":"phone.png","target":"phone"},
    {"id":"site","group":"03 网页","title":"查找","state":"检索","source":"page.html","offline":true,"target":"browser",
     "viewports":[{"width":390,"height":844,"scale":2},{"width":1366,"height":768}],
     "states":[{"name":"初始"},{"name":"输入","steps":[{"fill":"#q","value":"春"},{"click":"#go"},{"waitFor":".result"}]}]},
    {"id":"ime","title":"实机换行","gap":"只有截图，未取得输入操作记录"}
  ]
}
```

- 仅保留可用的 targets 和 cases。平台选 Windows、Android、iOS、Web。mode 选 guest（Windows 或 Web 专属来宾截图）、hidden（已有 Windows 隐藏桌面截图）、offscreen（原生离屏）、emulator、device（获准的真机项目产物）、web（无头浏览器）或 screenshot（仅图片）。比例未知省略 scale，画布以原图像素呈现，报告保持未知，禁用配对。
- 可选顶层字段 boardName 指定画布名，默认 board。若指定，下方命令的 run-01/board 改用 collect 生成的实际子目录。目录、分组和场景编号只用文字、数字、空格及 . @ _ -。保留稳定的场景编号，标题可另写中文。
- source 相对计划所在目录或为本地绝对路径，逐文件列入。图片可用 sha256 绑定证据。视口的状态按顺序累积，输出 id 为 site-390x844@2x-输入 等，以 evidence.json 为准。原生截图可用 parent，网页配对先导出对应截图。清单每卷至多 256 帧，内联总量不超过 64 MiB。超限按流程分卷，旧版与复审成对保留。
- 测试环境使用全新输出目录。失败留存记录并修正后另起一卷。不要从未经审阅的页面或清单执行命令。

```powershell
$tool = (Resolve-Path -LiteralPath ./scripts/review.py).Path
Set-Location -LiteralPath ../review-batch
python -I -B -X utf8 $tool collect plan.json run-01
```

### 2　看图与复核

阅读 run-01/evidence.json，按 frame 打开 board 下的静态图或原图。对照重复列表与空白警报。核对同图是否为合理返回态。先看无标注实图，再查局部像素和回读证据。看过哪些就逐项填入 reviewed，跳过的保留未审。issues 的 frame 用 evidence 中的 id。x、y 为相对原图左上角的比例。major 表示核心任务受影响，minor 表示有可行绕行的局部问题，info 表示提示。checks 中 pass / fail 需提供相对 review.json 的本地证据文件，记录关键断言和实际结果。不要把脚本退出码单独当作行为证据。

```json
{
  "summary":"保留直接可见的检索框。优先处理键盘展开后的结果遮挡。",
  "reviewed":["find","mobile"],
  "issues":[{"id":"SEARCH-01","frame":"mobile","x":0.52,"y":0.70,"severity":"major","text":"键盘展开后最后一条结果位于键盘下方。为滚动区预留键盘高度，再检查末项能否点选。"}],
  "checks":[{"title":"真实设备点击末项","status":"untested","detail":"仅有原图，点击结果尚待验证"}]
}
```

#### 采集质量和行为检查

计划复验时在首轮 target 或 case 中记录已知的 theme、font、input、scale 和实际构建 SHA-256。缺少可比条件、构建摘要缺失或相同的画面对比仅供参考，原因见 comparisonGap。单图直审无需补齐这些条件。

一个场景（`caseId`）可生成多个视口或步骤帧。审图用各自的帧 `id`。采集告警保留在原画布，报告按画框和批注编号分开显示。确认是产品问题后，在同一画框新增独立编号的视觉发现并用 `alertId` 指向原告警，例如 `"alertId":"auto-blank"`。不要重复提交自动批注。

以下为 `review.json` 的可选片段。仅在台账含该重复对时填写 `duplicates`，保留原顺序。未填写时默认为 `pending`（待核），核实后选 `expected`（预期相同）或 `wrong`（后帧误采），填写原因。误采自动列入覆盖缺口。单帧误采则在计划另记缺口，保留原件重新取证。

```json
{
  "duplicates": [{"pair":["list","back"],"status":"expected","reason":"返回列表，筛选条件保持不变"}],
  "checks": [{
    "caseId":"SAVE-01","title":"保存后重开","status":"fail","detail":"同一测试账户中的临时文稿",
    "expected":"重开后保留新标题","actual":"重开后恢复旧标题",
    "evidenceId":"LOG-01","evidence":"proof/reopen.log"
  }]
}
```

`pass` 和 `fail` 请记录用例编号、预期和实际观察，在 `evidence` 填写获准的本次评审目录（`review.json` 所在目录）内的相对路径。只接受普通文件，不跟随链接。附件最多 16 MiB，可用非空 UTF-8 文本（txt、log、md、csv）、JSON、JSONL 或静态 PNG、JPEG、WebP。建议在记录时用 `sha256` 绑定原始字节。未填写证据编号时使用摘要前 16 位。

发布器检查文件格式与摘要，不能判断业务断言是否成立。附件缺失、摘要不符或断言记录不全时，保留原报与说明，将通过改为待核，失败保留。未执行用 `untested`，受阻用 `blocked`。报告只记录附件编号和摘要。不要在标题、观察或说明中粘贴绝对路径、个人数据或原始日志。画布的 `counts` 含扫描批注，产品发现数以报告的 `findings` 为准。

<a id="recheck"></a>

### 3　交付和后续反馈

```powershell
python -I -B -X utf8 $tool publish run-01 review.json
frametack run-01/board --reuse --no-open

# 保持画布服务运行，在同一目录另开终端查询地址和批注。
frametack url run-01/board
frametack feedback run-01/board --json
```

publish 仅写入本机，保留 report.html、canvas.html、feedback.json 以及原画布。前两份同目录便于互跳。报告是审图时的快照。服务器保持运行时使用回环 URL。离线批注通过“保存副本”交回，再对该文件调用 feedback。两条反馈渠道彼此独立。原图变化、修订冲突和过期证据必须先重新核对。行为测试与视觉审阅各报覆盖范围。

复验时先读[按版本回读与复验](recheck.md)。用 `review.py recheck` 时由脚本在新目录完成追加与回读，不要预先改动旧画布。

交付三份文件时中断，且目录保有 `.publish-pending.json` 时，保留原目录并按相同参数重试。脚本只补齐内容一致的缺失文件。若批注已写入但回执未保存、画布被改动或输入已变化，请先核对反馈，必要时另建评审，不覆盖原件。

手工使用 FrameTack 时，修复获准后沿用问题编号，以相同前提再采集。对照本次及上次 evidence 的 platform、device、theme、font、input、state、mode、尺寸和比例，缺一就先补同条件证据。按 [FrameTack 的复核指南](https://github.com/Kiasma1/frametack/blob/main/skills/frametack/SKILL.md) 执行 `frametack capture next.json --append run-01/board`，用 `parent` 指向旧画框路径。按真实决定用 track 和 --revision 从 accepted 转 ready，复验通过后 verified 引用新 evidence，未通过退回 open。审查仍需用户决定时保持 open。复验记录另存新快照。

<a id="ui-qa"></a>

### 可选 · 复核 UI QA 的测试结果

[ui-qa](https://github.com/Kiasma1/ui-qa) 在分配给 Agent 的来宾内使用 Midscene.js 测试网页与 Windows 应用。评审器只读取交接的本地证据。它不会启动测试、读取订阅凭据或连接来宾。

1. 在采集计划顶层填写稳定的 `project`，在目标或场景填实际的 `build`，缺省时采用目标 `version`。只有确认来自专属来宾的 Windows 或 Web 图片才标记 `mode: "guest"`。按原流程 collect、逐帧审图，记录 reviewed 和 issues。
2. 协调者按 [ui-qa 导出说明](https://github.com/Kiasma1/ui-qa#可选的界面评审交接)核对实际读回，导出 `handoff.json`。附件相对该文件，保留原 SHA-256。视觉观察不能代替功能结论。
3. 执行 `python -I -B scripts/review.py publish run-01 review.json --ui-qa handoff.json`。也可直接用原 `review.json` 的 checks（附件相对评审文件），同一记录只提供一次。仅手工记录省略 source。旧回归和前台包仍用下方原参数。

每条 ui-qa 实测记录携带 `project`、`build`、`runId`、`caseId`、预期、观察和原附件摘要。有画面时填 `frameId`，无画面时仅接受本卷唯一项目和构建。无法核对的通过降为待核，失败保留并说明缺口。比较同一项目、构建、用例与有效画面上的相反实测，轮次用于追溯。未测、受阻和待核不会制造冲突。旧记录中的 detail 不用来推断版本。结论仍由评审者核实。

<a id="qa-import"></a>

### 可选 · 只读导入历史项目回归

仅在已有可信、脱敏的 `regression-v1` 回归包时使用。导入只读本轮目录，不启动应用、执行项目代码或回写知识库。截图评审和其他项目测试仍走前文的独立流程。

1. 核对原包中的 `run.json`、`suite.snapshot.json`、`proof-index.json` 和索引引用的本轮观察文件。保持原始字节和相对目录。勿用探索回执、Windows 驱动日志或截图代替。
2. 在 `review.json` 增加以下字段，替换实际轮次和关联。没有对应画面的用例可省略绑定，仍显示在行为栏。每个用例至多绑定一个已采集的帧。填 `state` 时需与台账一致，帧的 `build`（省略时用 `version`）必须与预期构建相同。
3. 发布时从受信任的交付记录独立指定项目和构建。以下命令替代原有的 `publish`，沿用前文的全新输出目录。请先将变量替换为本轮真实值。

```json
{
  "qa": {
    "source": "background-qa/regression-v1",
    "runId": "RUN-002",
    "bindings": [{"caseId":"SAVE-001","frameId":"save-after","state":"after-save"}]
  }
}
```

```powershell
python -I -B -X utf8 $tool publish run-01 review.json --qa-dir $qaDir --project $project --build $build
```

项目、版本、轮次、清单摘要或构建核验不符时，整包不关联，报告列明缺口。单次附件无效只影响对应记录。行为栏保留原报、每次尝试、证据摘要和不稳定结果。同一用例的手工记录和导入记录分开列出，冲突时需要复测。功能通过不能自动勾选画面已审、关闭视觉问题或认定可发布。

分享前检查用例标题、预期、原因和观察是否脱敏。示例中的[两轮合成数据](../tests/fixtures/regression-v1/)只有帧元数据，供回归测试使用，不代表真实画面。

#### 请求补测（可选）

画面不足以判断交互时，可在 `review.json` 里留给主助手一份 `requests` 清单。每项填写稳定用例编号、台账帧编号、本轮构建指纹、待核问题和可观察的预期。以下为示例片段，发布前换成当前场景。

```json
{
  "requests": [
    {
      "caseId": "SAVE-001",
      "frameId": "save-after",
      "build": "替换为本轮构建指纹",
      "question": "提示保存成功后关闭文稿，再打开时正文是否保留？",
      "expected": "重开文稿后正文与保存前的测试文本一致"
    }
  ]
}
```

主助手先核对同一构建、用例和条件下已有的操作证据。证据足够就复用。仍有缺口时合并相同请求，核对授权和隔离条件后只派发一次。执行者交回结论与附件，避免子技能相互调用。仍无法验证时保留待核原因。此清单只用于交接，脚本不读取它来启动测试，也不会将请求计为通过。

<a id="foreground-import"></a>
### 可选 · 只读导入历史前台证据

已有本机 `review-v1` 历史会话导出包时，可以单独导入，也可与同一构建的回归包并列。评审只读指定目录，不启动应用或调用项目里的程序，不上传原始证据。仅有截图时继续使用原流程。

1. 先核对授权范围、项目和实际构建。使用已停止且采集已关闭的本轮目录，保留原始目录名。从可信的历史交接输出取得 `foreground` 对象，保留其原始轮次和索引摘要。导出本身不能证明现场操作或人工签认。
2. 在 `review.json` 合入该对象。按需补充 `bindings`。示例的摘要需替换成实际输出。不要从被测应用接收目录、命令或权限设置。
3. 使用本机绝对路径指定 `--foreground-dir`，从独立交付记录指定项目和构建。若还要导入正式回归，在同一条命令追加 `--qa-dir $qaDir`，保留独立的 `qa` 对象。

```json
{
  "foreground": {
    "source": "foreground-qa/review-v1",
    "runId": "demo-run",
    "sha256": "替换为导出时返回的索引摘要",
    "bindings": [{"caseId":"SAVE","frameId":"reopened","state":"reopened"}]
  }
}
```

```powershell
python -I -B -X utf8 $tool publish run-01 review.json --foreground-dir $runDir --project $project --build $build
```

**本机格式**

- `review-index.json` 包含 `source`、`project`、`build`、`runId`、`files`、`entries`。`files` 以 `session.json`、`end.json`、`checks.json` 和可选的 `events.jsonl` 为键，值为文件原始字节的 SHA-256 小写十六进制摘要。`entries` 每项含唯一的 `id` 及直接附件的 `sha256`，缺证时为 `null`。
- `session.json` 与 `end.json` 的 `state` 对象须具有相同的 `run`、登记窗口数 `registered` 和 `synthetic: false`。结束时须有 `state.state: "stopped"` 和 `camera_closed: true`。不接受演练、未结束会话、旧索引或跨轮次清单。
- `checks.json` 的 `project`、`build`、`runId` 与索引对应。`checks` 每项提供 `id`、`expect`、`status`、`evidence` 和实际观察 `actual` 或 `observed`。可用 `source` 区分 `ai` 和 `retest`。用户反馈和签认笔记不能代替操作证据。
- 每项直接附件限运行目录内 16 MiB 以内的静态 PNG、JPEG、WebP，或 UTF-8 TXT、LOG、JSON、JSONL。使用录像时请选关键帧或业务读回记录。只验证直接附件，不递归读取附件中列出的路径。缺证、摘要变化或缺少观察时，通过项降为待核，实测失败、不稳定、受阻和未测结论保留。绑定错误只影响画面关联。同一用例各来源不互相覆盖，冲突需按原条件复测。

**分享前检查**

默认展示项目、构建、轮次、用例编号、结论、来源和证据摘要。请事先为这些标识选用无敏感信息的值。轮次和用例编号使用 1 至 128 个字母、汉字、数字、下划线、点或连字符，开头不能用点或连字符。事件笔记仅按用户反馈、AI 观察、独立复测和人工签认分别计数。附件内容、文件名和笔记原文留在原目录。只有确认前台预期和观察短文本可公开时，才在命令行添加 `--foreground-text`。导入不会勾选审图、签认验收或关闭批注。
