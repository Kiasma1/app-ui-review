# App UI Review

**让 Codex 逐屏评审应用界面，把问题标在截图上，修复后回到同一处复查。**

适用于 Windows 桌面应用、Android、iOS 和 Web。可以从一张截图开始，也可以按用户任务检查菜单、弹窗、空状态、错误恢复和不同窗口尺寸。默认只评审，修改产品源码需要单独授权。

[安装](#安装) · [第一次评审](#第一次评审) · [生成离线报告](#生成离线报告) · [复查修复](#复查修复)

## 一条评审意见是什么样的

假设你在检查一个宽 390 像素的书架搜索页。

> **SEARCH-01 · 搜索结果 · 键盘展开**
>
> 搜索“春”后，第五条结果《春山漫游》的书名可见，章节摘要被底部的键盘占位区遮住。用户很难靠摘要区分同名书目。建议为列表底部预留键盘高度。
>
> **复查方法**　在同一视口重新搜索，滚动到末尾，确认摘要能完整露出。再用真机键盘验证能否点开最后一条。

这里能从截图确认的是文字遮挡。能否滚动、点击后打开哪本书，需要操作记录或测试断言。报告分别统计已采集画面、已审画面、批注和未覆盖场景。

## 安装

把整个仓库放进 [Codex 的用户级技能目录](https://developers.openai.com/codex/skills/)。已安装 Git 时，在 PowerShell 或终端运行下列命令。若已有同名技能，先核对版本，保留本地改动。

```sh
git clone https://github.com/Kiasma1/app-ui-review.git "$HOME/.agents/skills/app-ui-review"
```

也可以[下载 ZIP](https://github.com/Kiasma1/app-ui-review/archive/refs/heads/main.zip)，解压后把含有 [SKILL.md](SKILL.md) 的那一层目录改名为 `app-ui-review`，放到 `~/.agents/skills/` 下。在 Codex 会话中输入 `$app-ui-review`。若列表尚未更新，重启 Codex。

> [!IMPORTANT]
> 只做静态审图时，给支持看图的 Codex 提供已脱敏截图即可。生成交互画布和离线报告还需要**增强版 HTML Canvas CLI**，本仓库未附带该工具。请先按下文检查可用命令。

## 第一次评审

**只有截图时**，附上你获准分享的原图，直接发送下面这段话。

```text
$app-ui-review 请审查这两张搜索页截图，分别是键盘收起和展开的状态。
先说哪些设计值得保留，再按影响排序列出问题。每条写明截图、位置、影响和最小改法。
把需要实际点击或滚动才能确认的事项单列。缺少画布工具时直接在对话中给出评审表。
```

**有可运行的项目时**，说明测试入口和范围。例如在项目中发送下面这段话。

```text
$app-ui-review 请在隔离测试环境检查书架搜索。覆盖首次打开、空结果、长标题、
键盘展开、打开末项再返回。先列场景，再按清单采集。使用测试数据，不改源码。
请交付带批注的画布和覆盖清单。无法执行的步骤注明原因。
```

| 输入 | 可以检查 | 需要补充的证据 |
| --- | --- | --- |
| PNG、JPEG、WebP 原图 | 层级、对比、留白、截断和遮挡 | 点击、焦点、滚动和保存结果 |
| 自包含 HTML | 在多个视口中输入、点击、等待并记录画面 | 在线路由、登录和数据持久化须在授权测试实例验证 |
| Windows 应用 | 通过项目已有测试或隔离桌面采集实际窗口 | 区分发行程序、离屏渲染和未测的跨屏环境 |
| Android 或 iOS 应用 | 导入项目截图，或从已启动的隔离模拟器补一帧 | 真机手势和系统键盘需另测。iOS 模拟器截图还需核实前台应用 |

按任务选用 [background-qa](https://github.com/Kiasma1/codex-background-qa) 做后台测试、`design-intelligence` 辅助视觉检查、`html-canvas` 管理批注。配套技能需单独安装。详见 [Windows 与网页](references/platforms.md) 和 [移动端采集](references/mobile.md)。

## 生成离线报告

下面用一张自备截图演示手动流程。日常评审时可以让 Codex 完成这些步骤。

```text
截图 + plan.json  →  collect  →  对照原图和 evidence.json 审图
                                            ↓
报告 + 批注画布   ←  publish  ←  把评审结果写入 review.json
```

### 1. 检查环境

本例使用 Windows 上的 PowerShell、Node.js 22+、Python 3 和 Pillow。采集离线 HTML 还需要 Python Playwright 和可用的 Chromium、Chrome 或 Edge。以下命令可检查运行环境，示例在 HTML Canvas 增强版 `0.2.0-local.1` 上验证过。

```powershell
node --version
python -I -B -c "from PIL import Image; print(Image.__version__)"
$canvas = "$env:APPDATA\npm\node_modules\@tt-a1i\html-canvas\bin\html-canvas.mjs"
node $canvas --help
```

如果缺少 Pillow，可在当前 Python 环境中运行 `python -m pip install Pillow`。Windows 脚本固定查找上面这个文件，其他系统从 `PATH` 查找 `html-canvas`。检查帮助中是否有 `capture`、`audit --scan`、`audit --findings`、`feedback` 和 `export`，跟踪修复还需要 `track`。命令不全时可先用上面的静态审图流程。

### 2. 采集一张截图

在技能目录之外准备一个测试目录，放入 `search.png` 和以下 `plan.json`。按实际情况替换设备、版本和状态。示例把未经验证的真机操作单独列出。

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

在测试目录运行下列命令。`collect` 会新建 `run-01`，重试时换一个新目录名。

```powershell
$tool = "$HOME/.agents/skills/app-ui-review/scripts/review.py"
python -I -B -X utf8 $tool collect plan.json run-01
```

### 3. 看过原图后写入批注

打开原图，对照 `run-01/evidence.json` 核对画面编号。把实际审过的编号填入 `reviewed`。下面的 `review.json` 对应开头的示例，请根据自己的截图改写。没有发现问题时填 `"issues": []`。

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

`x`、`y` 是从原图左上角起算的宽高比例，范围为 0 到 1。自动扫描用于发现疑似空白画面等采集问题，设计判断来自实际审图。

```powershell
python -I -B -X utf8 $tool publish run-01 review.json
Invoke-Item .\run-01\report.html
```

`publish` 只在本机生成文件。示例报告应显示 **1 张画面、1 张已审、1 条批注、1 项未覆盖**。点击“打开批注画布”就能继续评论。

| 文件 | 用途 |
| --- | --- |
| `report.html` | 查看评审快照，按分组、批注或未审状态筛选，放大原图 |
| `canvas.html` | 离线批注，通过“保存副本”交回反馈 |
| `evidence.json` | 核对画面来源、尺寸、摘要、重复项和缺口 |
| `board/` 与 `feedback.json` | 保留工作画布和导出时的反馈快照 |

报告和画布都含有原图。分享前核对截图、测试数据与批注，保留两个 HTML 文件的相对位置，方便从报告打开画布。

## 复查修复

保留旧版原图和批注，沿用问题编号。在相同设备、主题、字体、缩放和操作状态下采集新版。通过 `parent` 关联旧画面后，可以在报告中切换新旧版本。用户采纳建议后，仍需用新证据核实修复。

```text
$app-ui-review 请复查 SEARCH-01。对照上次截图，在相同条件下滚动到最后一条，
检查摘要是否完整，再核对点开后的书名。没有真机证据时保留未测状态。
```

多视口采集、版本配对、反馈回读和复验命令见 [完整工作流](references/workflow.md)。文档中的示例路径使用 `~/.codex/skills`，按本文安装时请换成 `~/.agents/skills`。
