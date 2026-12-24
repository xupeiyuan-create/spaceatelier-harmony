# 空间造物局 SpaceAtelier

> 《鸿蒙高级应用开发工程师认证》期末大作业 · **主题二：空间造物局——交互式空间布置与方案编辑 App**
>
> **作者**：徐培源（20230313121，23物联）　**GitHub**：[@xupeiyuan-create](https://github.com/xupeiyuan-create)　**完成方式**：独立完成
>
> **仓库**：https://github.com/xupeiyuan-create/spaceatelier-harmony

![系统架构图](docs/系统架构图.png)

> 上图为 `tools/make_diagrams.py` 绘制的系统架构示意图；应用真实运行截图见第 5 节，演示视频见 `recordings/demo-recording.mp4`。

---

## 1. 作品简介

为宿舍、社团展位或小型活动教室做布局时，纸面草图无法回答「放不放得下、有没有明显压在一起、改错了能不能退回去、关掉应用还在不在」。**空间造物局**把这四件事做进一个完全本地运行的 HarmonyOS 应用：

- **3 种真实尺寸底图**：宿舍四人间 6.0×4.2m、社团展位 4.0×3.0m、活动教室 8.0×5.0m，带 0.5m 网格、门洞与窗/背景墙标识；
- **8 种可用物件**：单人床、书桌、衣柜、座椅、展板、展示台、绿植、音箱，各有默认尺寸与配色；
- **二维画布直接编辑**：点选物件出现四角控制点，按住拖动、放大/缩小、左转/右转、置顶、删除，全程可撤销/重做；
- **真实几何校验**：旋转矩形（OBB）用 Sutherland–Hodgman 裁剪求精确交集面积，重叠 ≥0.02㎡ 判为冲突并红色高亮；拖出四面墙被钳制并提示贴边；
- **方案管理**：命名保存（≤20 份）、另存副本、缩略预览列表、打开继续编辑、删除二次确认；
- **持久化恢复**：方案库 + 当前草稿以单份 JSON 快照写入 Preferences，强制结束进程后重启自动恢复；
- **应用内自检**：一键运行 21 条引擎断言（正常 7 / 边界 7 / 异常 7）并展示逐条期望/实际。

核心体验链路：**新建空间 → 选择物件 → 调整布局 → 检查冲突 → 撤销修正 → 保存方案 → 强杀重启 → 恢复修改**。

## 2. 题目要求与实现对照

| 题目要求 | 本作品实现 |
| --- | --- |
| 至少 2 种空间底图 | **3 种**：宿舍四人间、社团展位、活动教室（`findBaseMap`） |
| 至少 6 种可用物件 | **8 种**：单人床/书桌/衣柜/座椅/展板/展示台/绿植/音箱（`getItemSpecs`） |
| 添加、选中、拖动、缩放或旋转、删除 | 物件库点击添加（自动寻空位）；`hitTest` 点选（四角控制点）；`onTouch` 拖动；`scaleItem` 等比缩放；`rotateItem` ±15°；`removeItem` 删除；另有 `bringToFront` 置顶 |
| 撤销/重做 | `HistoryState` 快照栈，深度 40；状态栏常驻「撤销/重做」，每次修改可回退 |
| 画布边界与明显重叠反馈 | 边界：四向钳制 + 黄色「已贴边：左墙，已停在 (x, y)」；重叠：精确 OBB 面积 ≥0.02㎡ 判冲突，红色高亮 + 顶部徽标「冲突 N 处」+ 冲突条 |
| 至少 3 份方案命名保存、列表预览、重新打开继续编辑 | 上限 20 份；保存/另存/打开/删除；列表卡片用 Stack 按真实坐标与旋转绘制缩略预览；打开后可继续编辑并以 `revision+1` 更新 |
| 核心业务数据持久化，关闭进程后重新打开可恢复 | Preferences 单 JSON 快照（`space_atelier_store/snapshot_v1`），自动保存 + 串行写入；强杀重启恢复草稿与方案库 |
| 至少 6 条自动化测试，覆盖正常/边界/异常 | **Node 50 条**（正常 20 / 边界 17 / 异常 13）+ **Hypium 26 条**（正常 10 / 边界 8 / 异常 7 / 自检汇总 1）+ **应用内自检 21 条**（7/7/7）+ UI 自动化 16 步 |
| README：功能、开发环境、截图、运行方法、真实录屏 | 本文档 + `screenshots/` 21 张原生截图 + `recordings/demo-recording.mp4`（3 分 08 秒） |

## 3. 开发环境

| 项 | 版本 / 说明 |
| --- | --- |
| IDE | DevEco Studio 5.0.5 Release（`C:\Program Files\Huawei\DevEco Studio`） |
| SDK | HarmonyOS 5.0.5 / API 17（`compatibleSdkVersion: 5.0.5(17)`，`runtimeOS: HarmonyOS`） |
| 语言与框架 | ArkTS / ArkUI 声明式范式，Stage 模型，单 entry 模块 |
| 关键能力 | Canvas 2D、`TouchEvent`、`Tabs/TabsController`、`AlertDialog`、`@kit.ArkData` Preferences、`@kit.AbilityKit`、`@kit.PerformanceAnalysisKit` |
| 包名 | `com.xupeiyuan.spaceatelier` |
| 运行载体 | Huawei_Phone 模拟器（HarmonyOS 5.0.5，1260×2720，x86） |
| 测试运行时 | DevEco 自带 Node v22.23.4（type-stripping 直接执行 `.ts`）；Hypium 1.0.21 |
| 脚本工具 | Python 3.13（Pillow、imageio-ffmpeg）；hdc / uitest 来自 DevEco SDK |

## 4. 运行方法

### 4.1 DevEco Studio（推荐日常开发）

1. `File > Open` 打开本仓库根目录，等待 Sync 完成（首次会执行 `ohpm install`）；
2. 选择模拟器（如 Huawei_Phone）或已开调试的真机；
3. 点击 `Run 'entry'`，应用启动后进入「造物台」。

> 本工程未配置签名，命令行产出 `entry-default-unsigned.hap`，可直接安装到模拟器/调试真机；如需上架请在 `build-profile.json5` 配置自动签名。

### 4.2 命令行编译与安装（脚本同款，可复现）

```bash
# 1) 编译未签名 HAP（复用 DevEco 自带 node / hvigor / jbr）
bash -lc 'source scripts/env.sh && build_hap'
# 产物：entry/build/default/outputs/default/entry-default-unsigned.hap

# 2) 安装并启动（hdc 来自 DevEco SDK；Git Bash 下需关闭路径转换）
export MSYS_NO_PATHCONV=1
HDC="/c/Program Files/Huawei/DevEco Studio/sdk/default/openharmony/toolchains/hdc.exe"
"$HDC" install -r entry/build/default/outputs/default/entry-default-unsigned.hap
"$HDC" shell "aa start -a EntryAbility -b com.xupeiyuan.spaceatelier"

# 3) 一键跑完整验收流程并生成 21 张截图与运行日志
python scripts/demo.py

# 4) 重新录制演示视频（设备端连续截帧 + ffmpeg 合成）
python scripts/record.py
```

### 4.3 模拟器说明

模拟器使用 DevEco 的 Local Emulator（`Huawei_Phone`，系统镜像 HarmonyOS 5.0.5 phone_x86），启动命令形如：

```bash
"/c/Program Files/Huawei/DevEco Studio/tools/emulator/Emulator.exe" \
  -hvd Huawei_Phone -path "C:/Users/qianzhigang/Desktop/DeVECO" -imageRoot "D:/DeVECO/sdk"
```

## 5. 运行截图

所有截图由 `hdc shell snapshot_display` 采集，1260×2720 原生 JPEG，未裁剪未后期；操作由 `scripts/demo.py` 通过 `uitest` 真实点击/滑动触发，完整步骤与断言见 [`docs/运行日志.md`](docs/运行日志.md)。

| | |
| --- | --- |
| ![冷启动](screenshots/01-fresh-start.jpeg) ① 全新安装冷启动：首次使用横幅、尚未保存 | ![四物件](screenshots/02-four-items.jpeg) ② 添加 4 件物件：自动寻空位、无冲突 |
| ![选中编辑](screenshots/03-edit-selected.jpeg) ③ 选中书桌：放大 ×2、旋转到 15° | ![重叠冲突](screenshots/04-conflict.jpeg) ④ 拖绿植压书桌：冲突 2 处、红色高亮 |
| ![贴边反馈](screenshots/05-boundary.jpeg) ⑤ 拖出左墙：钳制并提示「已贴边：左墙」 | ![冲突消解](screenshots/06-resolved.jpeg) ⑥ 撤销并移开物件：布局整洁 |
| ![保存方案](screenshots/07-saved-first.jpeg) ⑦ 命名「宿舍改造方案」并保存 | ![另存副本](screenshots/08-saved-copy.jpeg) ⑧ 另存副本：方案库 2 份 |
| ![底图面板](screenshots/09-base-sheet.jpeg) ⑨ 底图面板：3 种底图 | ![展位方案](screenshots/10-booth-saved.jpeg) ⑩ 社团展位方案：展板/展示台/音箱/绿植 |
| ![教室方案](screenshots/11-studio-saved.jpeg) ⑪ 活动教室方案：5 个物件 | ![方案库](screenshots/12-library.jpeg) ⑫ 方案库：4 份缩略预览 |
| ![方案库上滑](screenshots/13-library-scrolled.jpeg) ⑬ 方案库上滑查看全部卡片 | ![重新打开](screenshots/14-reopen-edit.jpeg) ⑭ 打开「宿舍改造方案」继续追加物件 |
| ![更新方案](screenshots/15-updated.jpeg) ⑮ 保存更新：修订 v2 | ![删除确认](screenshots/16-delete-dialog.jpeg) ⑯ 删除副本二次确认 |
| ![删除完成](screenshots/17-library-three.jpeg) ⑰ 删除副本后剩余 3 份并提示 | ![自检](screenshots/18-selftest.jpeg) ⑱ 自检实验室：21/21 通过 |
| ![重启前](screenshots/19-before-restart.jpeg) ⑲ 强杀前：追加座椅（未点保存） | ![重启恢复](screenshots/20-restored.jpeg) ⑳ 强杀重启：草稿 6 物件 + 方案库 3 份已恢复 |
| ![重启后方案库](screenshots/21-library-restored.jpeg) ㉑ 重启后方案库 3 份完好 | ![录屏](docs/运行效果拼接图.png) ㉒ 运行效果拼接（报告图6.1） |

## 6. 演示录屏

- 文件：[`recordings/demo-recording.mp4`](recordings/demo-recording.mp4)（H.264 / yuv420p / 540×1166 / 19.84 fps / 188.4 秒 / 3.79 MB）
- 内容：冷启动 → 添加 4 件物件 → 拖拽制造重叠 → 移开消解 → 选中放大旋转 → 拖出墙面贴边 → 撤销 → 保存 → 切换展位/教室底图各保存 1 份 → 方案库预览与打开 → 自检 21/21 → 追加物件后强杀重启恢复 → 方案库 3 份。
- 采集说明：模拟器镜像不含系统录屏应用，`screenrecord` 不可用（官方录屏链路仅支持真机）。视频由设备端后台循环执行 `snapshot_display -w 540 -h 1166` 连续截帧（3737 帧），主机端 ffmpeg 以「帧数 ÷ 实际耗时」反算帧率合成；画面是真实运行输出，操作由 `uitest uiInput` 真实触发，不是系统级录屏文件。详见 [`docs/录屏日志.md`](docs/录屏日志.md)。

## 7. 测试

### 7.1 运行

```bash
# Node 侧 50 条自动化测试（直接加载应用真实源码 SpaceEngine.ts）
npm test
# 结果：tests 50 / pass 50 / fail 0，约 0.2~0.3s
# 日志：docs/测试运行日志.md

# 应用内自检（21 条）：应用「自检」页 → 运行自检
# 设备侧 Hypium（26 条）：entry/src/ohosTest，DevEco 中运行 entry 的 ohosTest
```

### 7.2 测试矩阵

| 套件 | 位置 | 条数 | 覆盖 |
| --- | --- | --- | --- |
| 几何与碰撞 | `tests/node/geometry.test.mjs` | 14 | 轴对齐/旋转 OBB 重叠面积、包含关系、45° 真实裁剪、命中检测、阈值 0.02㎡ 上下界、贴墙判定、退化多边形 |
| 编辑器操作 | `tests/node/editor.test.mjs` | 18 | 自动寻空位（4 物件零冲突）、不可变更新、缩放上下限与边界限制、旋转归一化与自动贴边、越界拒绝、置顶/删除、多步撤销重做与栈上限、未知类型/不存在 id/NaN/0 倍缩放 |
| 方案与存档 | `tests/node/store.test.mjs` | 18 | 名称校验（trim/18字/空/纯空格）、新建/更新/另存、打开深拷贝、删除当前方案、序列化往返、20 份上限、同毫秒 id 冲突、损坏 JSON、版本不符、脏数据净化 |
| Hypium 设备侧 | `entry/src/ohosTest/ets/test/SpaceEngine.test.ets` | 26 | 正常 10 / 边界 8 / 异常 7 / 自检汇总 1，与 Node 用例对应的 ArkTS 版本，`hvigor` 编译通过 |

> **关于 Hypium 实机执行**：本机模拟器镜像缺少可用的 testRunner，`hdc shell aa test` 返回 `TestFinished-ResultCode: -1 App died`，无法取得设备侧测试报告；因此对外证据以 Node 侧 50 条真实 TAP 输出（加载的是同一份 `SpaceEngine.ts`）与应用内自检 21 条为准，Hypium 用例保留用于在 DevEco Studio 连接真机/完整模拟器时运行。

### 7.3 统计

| 类别 | Node 50 条 | 应用内 21 条 | Hypium 26 条 |
| --- | --- | --- | --- |
| 正常 | 20 | 7 | 10 |
| 边界 | 17 | 7 | 8 |
| 异常 | 13 | 7 | 7 |
| 自检汇总 | — | — | 1 |
| 通过 | **50** | **21** | 编译通过，实机运行受镜像限制 |

## 8. 目录结构

```
spaceatelier-harmony/
├── AppScope/                          应用级配置与图标（app_name=空间造物局）
├── entry/
│   ├── src/main/ets/
│   │   ├── domain/SpaceEngine.ts      ★ 纯逻辑领域引擎（模型/底图/物件/OBB 几何/编辑/撤销重做/方案规则/存档编解码/自检）
│   │   ├── repository/StorageService.ets  Preferences 持久化服务
│   │   ├── pages/Index.ets            ★ 三页 UI：造物台 Canvas / 方案库 / 自检实验室
│   │   └── entryability/EntryAbility.ets
│   ├── src/main/resources/            字符串、颜色、图标、页面路由
│   └── src/ohosTest/                  Hypium 设备侧测试（26 条）
├── tests/node/                        Node 自动化测试（50 条）与 TAP 日志来源
├── scripts/
│   ├── env.sh                         编译/设备环境变量与 build_hap
│   ├── ui.py                          hdc + uitest 驱动封装（dumpLayout/click/swipe/inputText/snapshot）
│   ├── demo.py                        16 步完整验收流程 + 21 张截图 + 运行日志
│   └── record.py                      设备端连续截帧 + ffmpeg 合成演示视频
├── tools/                             架构图/流程图/报告配图生成脚本、fill_report.py 报告填充脚本
├── report/                            个人报告 WORD 副本（与提交件一致）
├── docs/                              软件需求说明书、运行日志、测试日志、录屏日志、示意图
├── screenshots/                       21 张原生运行截图
├── recordings/demo-recording.mp4      演示视频
└── README.md
```

## 9. 设计要点

1. **纯逻辑引擎三端复用**：`SpaceEngine.ts` 不 import 任何 HarmonyOS API，只使用可类型擦除的 TS 语法，因此同一份源码同时被 ArkTS 工程编译、被 Node 22 直接加载做 50 条单测、被应用内「自检实验室」调用做 21 条断言。
2. **精确 OBB 碰撞**：不用 AABB 近似，而是把两个旋转矩形做 Sutherland–Hodgman 凸多边形裁剪后鞋带公式求面积；45° 斜放长条与方块的真实重叠约 0.2628㎡，而包围盒近似会误报 0.6056㎡（已有测试覆盖）。
3. **不可变更新 + 快照栈**：所有编辑函数返回新数组不改入参，撤销栈保存修改前快照；UI 用 `@State` 重新赋值驱动刷新，Canvas 在每次状态变化后显式重绘。
4. **边界与约束分级**：拖拽 → 钳制贴边并提示；缩放 → 同时受最短边 0.3m、最长边 4.0m 与旋转后不越界三重约束；旋转 → 先尝试自动平移，放不下则拒绝并保持原角度；添加 → 先找空位，找不到放中央并如实告知。
5. **持久化健壮性**：单 JSON 快照一次 `put + flush`；写入串行化并合并连续改动；反序列化逐项净化（未知物件丢弃、重复 id 去重、越界拉回、非法尺寸回退、角度归一化、版本校验），任何损坏都不崩溃。
6. **自动保存**：拖动抬手/按钮/保存/打开/切换底图立即写盘；输入方案名 350ms 防抖；`onPageHide`/`aboutToDisappear` 兜底。

## 10. Git 提交记录

所有提交均由本人账号 `xupeiyuan-create <373027688+xupeiyuan-create@users.noreply.github.com>` 完成，完整历史见 [Commits](https://github.com/xupeiyuan-create/spaceatelier-harmony/commits/main)。关键节点：

| 短哈希 | 提交说明 | 主要变更 |
| --- | --- | --- |
| `4aa9cb6` | chore: 初始化 HarmonyOS 5.0.5(API 17) 工程脚手架 | 工程配置、资源、EntryAbility、scripts/env.sh |
| `3d048fd` | feat(engine): 新增纯逻辑空间布置引擎 SpaceEngine | 模型、底图/物件、OBB 几何、编辑操作、撤销重做、方案规则、存档编解码、21 条自检 |
| `1219195` | feat(ui): 造物台 Canvas 交互、方案库与自检页 | Index.ets 三页 UI、StorageService、自动保存与恢复 |
| `5361ec4` | test: 新增 50 条 Node 自动化测试 | geometry / editor / store 三个测试文件 + 根 package.json |
| `bb4e5b1` | chore(scripts): 新增 hdc+uitest 界面自动化驱动脚本 | scripts/ui.py |
| `7f3beab` | fix(ui): 撤销/重做常驻状态栏 | 修复选中物件后无法撤销 |
| `299c8f4` | test(hypium): 新增 26 条设备侧 ohosTest 用例与测试模块 | entry/src/ohosTest |
| `4e1424c` | fix(ui): 打开方案自动切回造物台、方案库删除提示与贴边提示保持 | TabsController、planNotice、dragEdge |
| `d3b4f78` | test(evidence): 新增完整验收自动化、录屏与报告配图脚本 | demo.py、record.py、tools/*.py |
| `339dd10` | docs: 补充 README、软件需求说明书与测试/运行/录屏日志 | README、docs/*.md、docs/*.png |
| `b4328b8` | test(evidence): 入库 21 张原生运行截图与 3 分 08 秒演示视频 | screenshots/、recordings/demo-recording.mp4 |

> 以上 11 条为应用开发与证据采集阶段提交；之后还有入库个人报告（`report/`）、报告生成脚本与提交记录表更新的收尾提交，完整历史见 GitHub Commits 页。

## 11. 相关文档

- [软件需求说明书](docs/软件需求说明书.md)
- [测试运行日志（Node 50 条 TAP）](docs/测试运行日志.md)
- [完整验收流程运行日志（16 步 + 截图索引）](docs/运行日志.md)
- [演示录屏采集日志](docs/录屏日志.md)
- [系统架构图](docs/系统架构图.png) · [业务流程图](docs/业务流程图.png) · [运行效果拼接图](docs/运行效果拼接图.png) · [数据恢复对比图](docs/数据恢复对比图.png)
