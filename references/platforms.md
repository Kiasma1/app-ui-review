# Windows 与网页的取证选择

## Windows

- 先查已审核的项目用例、离屏渲染和回归结果。按 [ui-qa](https://github.com/Kiasma1/ui-qa) 的流程核对构建和项目，检索已审核的用例并记录回执。实际交互与离屏诊断分栏记录。
- 运行前核对 exe 的 SHA-256、源版本和命令行模式，使用独立配置、合成样例和本轮专用目录。宿主为该 Agent 分配独立 Windows 来宾。按 [UI QA 桌面分配协议](https://github.com/Kiasma1/ui-qa/blob/main/references/desktop.md)核实归属和模型授权，在来宾内受信的 UI QA 目录运行 `python -B scripts/desktop.py check windows`。通过后按 [Windows 流程](https://github.com/Kiasma1/ui-qa/blob/main/references/windows.md)核对前台进程，再执行 `node scripts/midscene.mjs windows case.json --pid $targetProcessId`。失焦、分配失效或用户接管时立即停手，保留已有证据。
- 以进程、文稿标题、窗口类、稳定句柄和内容识别主窗，排除辅助窗与空白 GPU 画面。检查系统缩放、最小可用尺寸、长路径、键盘导航、焦点返回、窗口边缘、主题。未验证的屏幕缩放和实体跨屏分开记。界面输入测试要核对实际保存、重开或可观察反馈。退出核对桌面关闭和子进程清理。失败时使用新的隔离目录重试，保留原记录。
- 若只有可信原图，使用 screenshot 路线。不要把 exe 作为 FrameTack 的输入，也不要把仅隐藏控制台的普通 GUI 启动当作隔离桌面。

## HTML 与 Web

- 经检查的单文件 HTML 由 `collect` 调用 [FrameTack](https://github.com/Kiasma1/frametack) 无头离线采集。每个视口独立，同一视口内步骤累积。先等内容就绪，再采集交互前后。检查桌面、窄屏和实际断点两侧，定位 sticky 覆盖、焦点可见、键盘操作、长词溢出、横向滚动、加载错误和返回路径。
- 需要服务、外部资源、登录或真实路由时，先确认可用的授权测试实例和允许请求。复用已审查的项目测试，或在专属来宾内的 UI QA 目录运行 `python -B scripts/desktop.py check web`。通过后按 [Midscene Web 流程](https://github.com/Kiasma1/ui-qa/blob/main/references/web.md)配置运行时、浏览器、脱敏用例与证据目录，例如 `node scripts/midscene.mjs web case.json --url http://127.0.0.1:8000/`。回环地址指向来宾自身。按授权保留视口、DPR、触发步骤、页面断言、错误和截图。用 [guest 模式](workflow.md#ui-qa) 导入已核对的来宾截图。只有图片且来源待核时选 screenshot。远程 URL 与 Midscene 报告不可作为离线页面采集。
- 对固定导航或分栏，在浏览器中验证实际重叠、可点击区域与滚动终点，按需用 design-intelligence 的 layout_edges.py。输入法、无障碍读屏和原生手势须有对应环境和操作证据。


## 跨构建复验

- 初次采集和复测都记录制品 SHA-256、平台、设备、主题、字体、输入、状态和比例。Windows 区分系统缩放与应用缩放、专属来宾与历史隐藏桌面或离屏输出。Web 区分浏览器版本、视口、缩放、DPR、语言和键盘状态。无输入的场景明确记录“空输入”。
- 用同条件原图执行[按版本复验](recheck.md)。保留旧组和旧批注。只让新画面证明可见的变化，点击、取消、重开和持久化需另验。缺条件的对照保留待核原因。
