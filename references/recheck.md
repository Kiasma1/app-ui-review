# 在新画布复验原批注

`review.py recheck` 只处理已有评审的视觉反馈。它读取旧画布、复制经核对的原图与批注状态，在新目录追加复验画面。原目录保持不变。行为证据由同一构建的独立测试提供，视觉结论不能关闭功能问题。

## 1. 核对原批注和证据

在技能目录执行下列命令。将 `board` 换成旧 `evidence.json` 中的 `boardName`。离线文件只作数据读取，不执行其脚本。

```sh
frametack feedback run-01/board --json
# 用户交回离线副本时另外读取
frametack feedback returned.html --json
```

- 记录工作画布当前的 `revision`。用旧场景 ID 与批注 ID 一起定位。同号批注可在不同画框出现。不要用画框“采纳方案”代替具体批注的“采纳建议”。
- 如有离线副本，提供 `--offline returned.html` 并把文件原始字节的 SHA-256 填入复验请求顶层的 `offlineSha256`。副本可能保留旧修订号，还要逐帧核对原图。两个渠道的原始反馈分别保留在新目录的 `online.json`、`offline.json`。
- 只有离线批注明确采纳，且工作画布仍是原发布时同一条 open 批注，核对后可在对应事件写 `"useOfflineDecision":true`。双方决定冲突时保留两份记录，由用户确认。其他单独离线编辑需人工对照，脚本不会覆盖工作画布。
- 采纳只表示同意建议。修改与运行须单独核对用户授权。修复后用相同条件采集新的原图，检查实际目标与版本，再独立审图。不要把网页、远程地址、未核实的决定或打包名称当成复测证据。

## 2. 创建 recheck.json

沿用 [collect 的计划格式](workflow.md)，只列新截图和新组。下例中的修订号、两个摘要、画面条件和事件必须用实际值替换。没有离线副本时省略 `offlineSha256`。

```json
{
  "title":"检索列表复验",
  "revision":"工作画布当前修订号",
  "targets":{"web":{"platform":"Web","mode":"screenshot","device":"测试浏览器竖屏",
    "version":"2.0","build":"新构建文件的 SHA-256","theme":"light","font":"默认 16px",
    "input":"样例词 春","scale":2}},
  "cases":[{"id":"list-v2","parent":"list","title":"检索列表","state":"结果已加载",
    "group":"复验 02","target":"web","source":"list-v2.png","sha256":"新截图的 SHA-256"}],
  "reviewed":["list-v2"],
  "events":[{"frame":"list","id":"SEARCH-01","after":"list-v2","result":"pass",
    "comment":"同一搜索词和视口下，最后一条标题及说明均完整可见"}]
}
```

- 首次 `collect` 就在目标或场景记录 `build`、`theme`、`font`、`input`。构建指纹为 64 位小写十六进制 SHA-256，由项目从实际产物取得。脚本只核对格式和两次取值，并不执行或读取安装包。截图的 `sha256` 另行核对。
- 对比要求平台、设备、主题、字体、输入、状态、采集模式、逻辑尺寸和真实缩放比例明确且一致。旧记录缺条件时保留待核，可在获准环境重采基线。脚本不会把缺失比例推断为 1。
- `parent` 与事件的 `frame` 使用旧 `evidence.json` 中的帧 ID，`after` 指新帧 ID。脚本自行转换为 FrameTack 画框路径。例如 `list` 对应 `查找/list.html`。新组名和新帧 ID 均须未使用过。同帧多条批注逐项写事件。
- `reviewed` 只写本次实看过的新帧。结果为 `pass`、`fail` 或 `pending`，写下实际观察。没有新证据时可省略 `cases` 和事件的 `after`，保留待核原因。

## 3. 预览，核实后另存正式结果

```sh
python -I -B -X utf8 scripts/review.py recheck run-01 recheck.json preview-02
python -I -B -X utf8 scripts/review.py recheck run-01 recheck.json run-02 --apply
```

有离线反馈时两条命令都加上相同的 `--offline returned.html`。使用原目录以外全新的输出目录。默认预览不提交复验决定。只有核实修复授权、版本、用户决定和真实观察后才用 `--apply`。脚本在副本里调用 `capture --append`，追加后读取最新修订，提交 `track --revision` 前再次核对。原图或修订发生变化时停止，回读并重新核实后另建目录。

已采纳且新旧画面可比才转 ready。已审且通过时需要新画框作证，重复原图或新画面有采集告警时保留待核。失败退回 open。未测保留 ready。stale 表示证据变化，须重采或重新评审。检查新目录的 `report.html`、`canvas.html`、`feedback.json` 和 `recheck.json`。命令成功只表示快照生成成功，仍须核查待确认项和功能结果。下一次从最新确认的工作副本开始。
