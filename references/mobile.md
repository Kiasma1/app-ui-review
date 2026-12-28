# Android 与 iOS 原生界面

从获准的测试构建、设备和模拟数据出发。按屏幕与用户路径列出状态，至少区分原生设备测试、离屏快照、已有图片和手机视口网页。跨端应用优先复用项目的原生集成测试、组件测试与截图用例。用设备侧证据核对界面跳转、断言、重试和状态回读。用 [ui-qa](https://github.com/Kiasma1/ui-qa) 测试的手机视口网页单列为 Web 结果。只读审图不要求连接设备。

## 遍历应用

先从项目路由、底部导航、深链与设置列出所有入口。每个主要入口至少走一次进入、二级操作、取消或提交、返回并核对状态。结合项目已有的 Android UI 测试或 iOS UI 测试，按需在专用环境编写临时测试。按可访问性标识或稳定的控件 ID 定位，等待页面标题和关键控件就绪。每次导航后核对当前应用、预期控件和数据，保存本步原图以及操作记录。危险操作用临时对象或模拟服务。没有可靠的驱动时逐项登记未测交互。

例如编辑资料可检查首页、详情、打开编辑、键盘弹出、无效提交、纠错、保存后返回、关闭再打开。让带键盘和收起键盘的页面使用不同的 state。为至少一条核心路径补充断网、重试、切后台恢复和权限拒绝等适用状态。记录回退能否返回上一个页面、草稿是否保留。把每种设备与字体配置单列为 target，同一状态在不同设备上分别审阅。

## 已有原图，或当前机器没有模拟器

直接导入用户授权的 PNG、JPEG 或 WebP。保留未标注的原图，在记录里注明已有截图、版本、设备、方向、系统、字体大小和未核条件。把交互能力、返回手势、屏幕阅读器或键盘实际行为列为未验证。手机尺寸 HTML 和模拟图分别标注 Web 与示意图，不能作为原生运行证据。

走主流程 `scripts/review.py` 时，在 `targets` 填 `platform` 为 `Android` 或 `iOS`，并记录 `device` 和 `version`。本轮确认过的模拟器用 `mode: emulator`，离屏测试用 `offscreen`，仅有外部截图用 `screenshot`。把图片路径放入对应的 `cases[].source`，用 `stepsText` 记录到达方式或证据边界。未测的手势或键盘交互另列 `gap`。

单独使用 [FrameTack](https://github.com/Kiasma1/frametack) 时，可将下例保存为 `capture.json`，图片路径相对于该文件。两种入口的 `scale` 都取物理像素与逻辑尺寸之比。若未知则省略，在描述里注明“缩放未知，仅核看原图像素”，不据此推算触控区域或关闭涉及逻辑尺寸的问题。

```json
{"items":[
  {"source":"android-search.png","group":"01 Android","name":"search","title":"搜索结果","platform":"Android","version":"1.2.0","state":"键盘展开","scale":2.75,"description":"项目测试截图，已核对结果列表和键盘边界"},
  {"source":"ios-empty.png","group":"02 iOS","name":"empty","title":"空结果","platform":"iOS","version":"1.2.0","state":"无匹配","scale":3,"description":"已有原图，返回手势未测"}
]}
```

执行 `frametack capture capture.json --out review`，再沿主流程扫描、审图与批注。原图非静态、EXIF 旋转、超过 6 MiB 或 2400 万像素时保留原件并记录失败。版本复核应匹配任务、平台、机型、方向、主题、字体、键盘状态、尺寸与缩放。

## 在已经运行的专用模拟器里补一帧

仅在明确授权并确认是本轮隔离环境后使用 `scripts/mobile.py`。它依赖 Python 和 Pillow，不启动 App 或模拟器、不输入、不切换前台、不上传。系统授权窗、通知或账号等有暴露风险时，先由项目测试排除干扰。工具不负责屏幕脱敏。若隔离或身份不明，转用已有证据。使用绝对脚本路径和已有本地证据目录，每次指定新文件名。

下面的命令从包含 `SKILL.md` 的技能根目录运行。请先准备好技能目录之外的 `../review-input/` 证据目录，替换设备标识、应用标识和输出文件名。

Android 需要可信 SDK 的 `adb`、已运行的本机 ADB 服务和明确的模拟器序列号。仅对本机回环地址 127.0.0.1 的 5037 端口操作。确认模拟器、包已安装，并在截图前后检查唯一的当前焦点所属包。系统弹窗或其他应用占用焦点时不保存。焦点可证明窗口归属，仍需核对实际页面。

```powershell
python -I -B -X utf8 (Resolve-Path -LiteralPath ./scripts/mobile.py).Path android --device emulator-5554 --app org.example.reader --isolated --out ../review-input/android-search.png
```

iOS 需要本机 macOS、已就绪的 Xcode 和明确的 Simulator UDID。该命令只能确认目标安装在已启动的 iOS 模拟器。仅当已获准暂存整个隔离屏幕、并且项目已把目标界面带到前台时，才显式允许前台待核。核对项目运行记录与原图，无法确认时保留为采集疑点，排除出已验证画面。

```sh
python3 -I -B -X utf8 "$PWD/scripts/mobile.py" ios --device 01234567-89AB-CDEF-0123-456789ABCDEF --app org.example.reader --isolated --allow-unverified-foreground --out ../review-input/ios-empty.png
```

成功时退出 0，标准输出的 JSON 是独立采集记录。保留设备、包名、前台状态（`matched` 或 `unverified`）、物理尺寸和 SHA-256。仅将 `source`、`platform` 及画布支持的业务字段写入 `items`。失败时检查标准错误与退出码，不把采集失败登记为产品缺陷。

## 审查重点

- 核对刘海、安全区、底部手势条、键盘遮挡、浮层和滚动末端。覆盖产品支持的窄屏、横竖屏切换、深浅色与增大字体，区分设备像素和 Android dp、iOS pt。
- 查触控区域和辅助功能树，观察列表加载、空态与错误重试。验证系统返回、关闭键盘、取消后恢复、切后台再返回时的实际状态。保存类任务用重新打开后的内容或测试断言做交叉验证。
