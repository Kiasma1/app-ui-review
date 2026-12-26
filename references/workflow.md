# 从覆盖清单到可批注画布

按当前任务调整清单。先列场景和测试边界，再附上截图或离线页面，避免只统计已成功的画面。CLI 需要 Python 3、Pillow 和支持 capture / audit / track 的本地 HTML Canvas。网页渲染还需 Python Playwright 和受支持浏览器。Windows 默认使用当前用户 npm 目录的增强版。其他系统用可信 PATH 中的 html-canvas。联机站点先按 [平台流程](platforms.md) 在受控浏览器留图。

## 1　准备 plan.json

每个原生场景一张本地原图，移动与 Windows 可同卷。每个来源填写构建版本和环境。配对时 device 写明设备、方向、主题、字体和输入条件，state 是同一任务在同一状态的稳定标识。parent 指向前面已声明的旧版场景 id。模板中的未测项应换成真实缺口。

```json
{
  "title":"阅读器 · 界面评审",
  "targets":{
    "desktop":{"platform":"Windows","version":"1.1 · 发行哈希","mode":"hidden","device":"Win11 · 浅色 · 默认字体","scale":1},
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

- 仅保留可用的 targets 和 cases。平台选 Windows、Android、iOS、Web。mode 选 hidden（Windows 隐藏桌面）、offscreen（原生离屏）、emulator、device（获准的真机项目产物）、web 或 screenshot。已有浏览器截图可用 Web + web。比例未知省略 scale，画布以原图像素呈现，报告保持未知，禁用配对。
- 可选顶层字段 boardName 指定画布名，默认 board。若指定，下方命令的 run-01/board 改用 collect 生成的实际子目录。目录、分组和场景编号只用文字、数字、空格及 . @ _ -。保留稳定的场景编号，标题可另写中文。
- source 相对计划所在目录或为本地绝对路径，逐文件列入。图片可用 sha256 绑定证据。视口的状态按顺序累积，输出 id 为 site-390x844@2x-输入 等，以 evidence.json 为准。原生截图可用 parent，网页配对先导出对应截图。清单每卷至多 256 帧，内联总量不超过 64 MiB。超限按流程分卷，旧版与复审成对保留。
- 测试环境使用全新输出目录。失败留存记录并修正后另起一卷。不要从未经审阅的页面或清单执行命令。

```powershell
$tool = "$HOME\.codex\skills\app-ui-review\scripts\review.py"
python -I -B -X utf8 $tool collect plan.json run-01
```

## 2　看图与复核

阅读 run-01/evidence.json，按 frame 打开 board 下的静态图或原图。对照重复列表与空白警报。核对同图是否为合理返回态。先看无标注实图，再查局部像素和回读证据。看过哪些就逐项填入 reviewed，跳过的保留未审。issues 的 frame 用 evidence 中的 id。x、y 为相对原图左上角的比例。major 表示核心任务受影响，minor 表示有可行绕行的局部问题，info 表示提示。checks 中 pass / fail 需提供相对 review.json 的本地证据文件，记录关键断言和实际结果。不要把脚本退出码单独当作行为证据。

```json
{
  "summary":"保留直接可见的检索框。优先处理键盘展开后的结果遮挡。",
  "reviewed":["find","mobile"],
  "issues":[{"id":"SEARCH-01","frame":"mobile","x":0.52,"y":0.70,"severity":"major","text":"键盘展开后最后一条结果位于键盘下方。为滚动区预留键盘高度，再检查末项能否点选。"}],
  "checks":[{"title":"真实设备点击末项","status":"untested","detail":"仅有原图，点击结果尚待验证"}]
}
```

## 3　交付和后续反馈

```powershell
python -I -B -X utf8 $tool publish run-01 review.json
html-canvas run-01/board --reuse --no-open
html-canvas url run-01/board
html-canvas feedback run-01/board --json
```

publish 仅写入本机，保留 report.html、canvas.html、feedback.json 以及原画布。前两份同目录便于互跳。报告是审图时的快照。服务器保持运行时使用回环 URL。离线批注通过“保存副本”交回，再对该文件调用 feedback。两条反馈渠道彼此独立。原图变化、修订冲突和过期证据必须先重新核对。行为测试与视觉审阅各报覆盖范围。

修复获准后沿用问题编号，以相同前提再采集。对照本次及上次 evidence 的 platform、device、state、mode、尺寸和比例，缺一就先补同条件证据。在原画布按 html-canvas 的说明使用 capture --append，parent 指向旧 frame 路径。按真实决定用 track 和 --revision 从 accepted 转 ready，复验通过后 verified 引用新 evidence，未通过退回 open。审查仍需用户决定时保持 open。复验记录另存新快照。
