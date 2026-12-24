# -*- coding: utf-8 -*-
"""以课程官方模板为底稿，填充徐培源（xupeiyuan-create）个人报告。

原则：
1. 封面、目录保留；模板中的「评分标准」整节（评分量表）删除，只保留学生正文；
2. 正文 15 个【填写提示】段落替换为本人内容；
3. 表格表头保留，数据行按内容扩展（表2.1 六模块、表3.1 六对象、表3.2 八接口、表4.1 十一条提交、表5.1 十条测试）；
4. 图题后插入架构图、流程图、运行效果拼接图、数据恢复对比图；
5. 统一排版：宋体小四正文、固定行距 22pt、黑体标题、表头底纹、页脚页码。

运行：python tools/fill_report.py
输出：../../鸿蒙高级应用开发工程师认证-20230313121-徐培源-期末大作业报告.docx（仓库 report/ 下同步一份副本）
"""
import copy
import os
import shutil
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph
from lxml import etree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 仓库根
ROOT = os.path.dirname(ROOT) if os.path.basename(ROOT) == 'tools' else ROOT
# 本脚本位于 spaceatelier-harmony/tools，仓库根为其上一级
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE = os.path.dirname(REPO)  # 实际工作区是 Desktop/徐培源，见下
WS_ROOT = r'C:\Users\qianzhigang\Desktop\徐培源'
TPL = os.path.join(WS_ROOT, '鸿蒙高级应用开发工程师认证_期末大作业个人报告模板 (1).docx')
OUT_NAME = '鸿蒙高级应用开发工程师认证-20230313121-徐培源-期末大作业报告.docx'
OUT = os.path.join(WS_ROOT, OUT_NAME)
DOCS = os.path.join(REPO, 'docs')
ARCH = os.path.join(DOCS, '系统架构图.png')
FLOW = os.path.join(DOCS, '业务流程图.png')
SHOT_MAIN = os.path.join(DOCS, '运行效果拼接图.png')
SHOT_RESTORE = os.path.join(DOCS, '数据恢复对比图.png')

CN_BODY = '宋体'
CN_HEAD = '黑体'
EN_BODY = 'Times New Roman'
EN_CODE = 'Consolas'
EN_HEAD = 'Arial'
BODY_SIZE = 10.5
BODY_LINE = 20
HEAD1_SIZE = 16
HEAD2_SIZE = 14
HEAD3_SIZE = 12


def set_font(run, name='宋体', size=10.5, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rf = run._element.get_or_add_rPr().get_or_add_rFonts()
    rf.set(qn('w:eastAsia'), name)
    rf.set(qn('w:ascii'), 'Times New Roman')
    rf.set(qn('w:hAnsi'), 'Times New Roman')


def set_run_font(run, cn, en, size, bold=False, color=(0, 0, 0)):
    run.font.name = en
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)
    rf = run._element.get_or_add_rPr().get_or_add_rFonts()
    rf.set(qn('w:eastAsia'), cn)
    rf.set(qn('w:ascii'), en)
    rf.set(qn('w:hAnsi'), en)


def clear_runs(p):
    for r in list(p.runs):
        r._element.getparent().remove(r._element)


def replace(p, text, size=10.5, name='宋体', bold=False, color=(0, 0, 0)):
    clear_runs(p)
    r = p.add_run(text)
    set_font(r, name, size, bold, color)
    return p


def replace_parts(p, parts):
    clear_runs(p)
    for text, font_name, size, color in parts:
        if color is None:
            color = (0, 0, 0)
        r = p.add_run(text)
        if font_name == EN_CODE:
            set_run_font(r, EN_CODE, EN_CODE, size)
        else:
            set_font(r, font_name, size, False, color)



def split_into_paragraphs(p, parts):
    """把含 \n 的长段落拆成多个独立段落：每个自然段都能单独首行缩进与设置行距。"""
    anchor = p._p
    for text in parts[1:]:
        new_el = copy.deepcopy(p._p)
        for r in list(new_el.findall(qn('w:r'))):
            new_el.remove(r)
        anchor.addnext(new_el)
        anchor = new_el
        np = Paragraph(new_el, p._parent)
        r = np.add_run(text.strip())
        set_font(r, '宋体', BODY_SIZE, False, (0, 0, 0))
    # 第一段去掉换行
    clear_runs(p)
    r = p.add_run(parts[0].strip())
    set_font(r, '宋体', BODY_SIZE, False, (0, 0, 0))



def remove_scoring_section(doc):
    """删除模板中的「评分标准」整节（标题 + 4 张评分表 + 空段），保留封面与目录。"""
    body = doc.element.body
    children = list(body)
    start = None
    for i, el in enumerate(children):
        if el.tag.endswith('}p'):
            txt = ''.join(n.text or '' for n in el.iter(qn('w:t'))).strip()
            if txt == '评分标准':
                start = i
                break
    assert start is not None, '未找到「评分标准」段落'
    end = None
    for i in range(start + 1, len(children)):
        if children[i].tag.endswith('}sdt'):
            end = i
            break
    assert end is not None, '未找到目录控件'
    for el in children[start:end]:
        body.remove(el)
    cover_last = children[start - 1]
    # 模板封面最后一段已带 <w:sectPr>（分节符本身就会另起一页）；
    # 若再无脑补一个分页段，会多出一张空白页，因此只在没有分节符时才补分页。
    if 'sectPr' not in cover_last.xml:
        br_p = OxmlElement('w:p')
        br_r = OxmlElement('w:r')
        br = OxmlElement('w:br')
        br.set(qn('w:type'), 'page')
        br_r.append(br)
        br_p.append(br_r)
        cover_last.addnext(br_p)
    settings = doc.settings.element
    if settings.find(qn('w:updateFields')) is None:
        upd = OxmlElement('w:updateFields')
        upd.set(qn('w:val'), 'true')
        settings.append(upd)


def shade_cell(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn('w:shd')):
        tcPr.remove(old)
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_fill)
    tcPr.append(shd)


def fill_rows_flexible(t, rows, size=9):
    """按内容行数扩展/收缩数据行（克隆末行保持模板单元格样式），再填入文本。"""
    need = len(rows)
    have = len(t.rows) - 1
    if need > have:
        last_tr = t.rows[-1]._tr
        for _ in range(need - have):
            new_tr = copy.deepcopy(last_tr)
            last_tr.addnext(new_tr)
    elif need < have:
        for _ in range(have - need):
            tr = t.rows[-1]._tr
            tr.getparent().remove(tr)
    assert len(t.rows) - 1 == need
    for i, row in enumerate(rows, start=1):
        assert len(row) == len(t.columns), '列数不匹配: %r' % (row,)
        for j, val in enumerate(row):
            cell = t.rows[i].cells[j]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            for extra in cell.paragraphs[1:]:
                extra._p.getparent().remove(extra._p)
            clear_runs(p)
            r = p.add_run(str(val))
            set_font(r, '宋体', size)


def insert_after(paragraph):
    new_p = OxmlElement('w:p')
    paragraph._p.addnext(new_p)
    return Paragraph(new_p, paragraph._parent)


def insert_picture_after(paragraph, path, width_cm):
    np = insert_after(paragraph)
    np.alignment = WD_ALIGN_PARAGRAPH.CENTER
    np.paragraph_format.space_before = Pt(4)
    np.paragraph_format.space_after = Pt(6)
    np.paragraph_format.keep_with_next = True
    np.add_run().add_picture(path, width=Cm(width_cm))
    return np


# ============================================================ 正文内容
HINTS = [
    # 0 项目简介
    """为宿舍、社团展位或小型活动教室做布局时，常见做法是在纸上画草图：家具到底放不放得下、两件家具是不是明显压在一起、挪错一步还能不能退回去、关了应用会不会白摆，全靠目测和记忆。空间造物局面向需要快速验证小空间布局的学生用户，把这些事放进同一块二维画布：应用提供宿舍四人间（6.0×4.2m）、社团展位（4.0×3.0m）、活动教室（8.0×5.0m）三种带网格、门洞和窗/背景墙标识的真实尺寸底图，以及单人床、书桌、衣柜、座椅、展板、展示台、绿植、音箱八种常用物件。用户的主要操作链路是：选择底图新建空间 → 点击物件库添加物件（自动寻找空位）→ 在画布上点选并拖动、放大/缩小、左转/右转、置顶、删除 → 实时看到旋转矩形（OBB）精确重叠面积与边界贴边提示 → 用撤销/重做修正 → 命名保存、另存副本 → 在方案库查看缩略预览并重新打开继续编辑。全部方案与当前草稿以单份 JSON 快照保存在本机 Preferences，强制结束进程后重新打开可完整恢复，并显示恢复摘要与保存时间。作品完全本地运行，不依赖真实硬件、网络或云服务，也不使用 AI 生成内容。本项目由本人独立完成，需求、领域引擎、界面交互、持久化、测试、运行证据与文档全部由本人设计与实现。""",

    # 1 需求完成情况
    """对照主题二硬性指标逐项核对：提供 3 种空间底图（要求 ≥2）、8 种可用物件（要求 ≥6）；支持点击添加、点选（四角控制点）、按住拖动、等比缩放（0.3m~4.0m 且不越界）、旋转（±15°，越界自动贴边或拒绝并保持原角度）、置顶与删除；撤销/重做栈深 40，状态栏常驻入口；画布边界拖出四面墙都会钳制并显示「xx 已贴边：左墙，已停在 (x, y)」，任意两物件用 Sutherland–Hodgman 裁剪求 OBB 精确交集，重叠 ≥0.02㎡ 判为冲突，冲突物件红色高亮、顶部徽标显示「冲突 N 处」、冲突条给出具体名称与面积；方案库上限 20 份，支持命名保存、另存副本、缩略预览、打开继续编辑（修订号 v1→v2）、删除二次确认；草稿在每次拖动抬手、按钮操作、输入名称（350ms 防抖）后自动写入 Preferences，强杀进程重启显示「已恢复上次编辑：草稿「宿舍改造方案」6 个物件，方案库 3 份（保存于 12-24 15:13）」。运行证据：在 DevEco Studio 的 Huawei_Phone 模拟器（HarmonyOS 5.0.5 / API 17）上以 hvigor 命令行编译出未签名 HAP，安装启动后由 scripts/demo.py 通过 uitest dumpLayout 读取控件树文本定位、uiInput 真实点击/滑动/输入，完整 16 步全部断言通过，采集 21 张 1260×2720 原生截图（screenshots/01~21，日志见 docs/运行日志.md）；演示视频 recordings/demo-recording.mp4 为 540×1166、19.84 fps、3737 帧、188.4 秒，覆盖冷启动→添加物件→拖动制造重叠→贴边与撤销→保存→切换两种底图各存一份→方案库预览与打开→自检 21/21→追加物件后强杀重启恢复。自动化测试方面，Node 侧 50 条全部通过（正常 20 / 边界 17 / 异常 13），应用内自检 21 条全部通过（7/7/7），设备侧 Hypium 26 条编译通过。需要如实说明：本机模拟器镜像缺少可用 testRunner，`aa test` 返回 App died，Hypium 未取得设备侧报告，对外证据以 Node 与自检为准；模拟器不含系统录屏应用，视频由设备端 snapshot_display 连续截帧后经 ffmpeg 合成，不是系统级录屏；撤销历史属于会话态，重启后清空（设计决定，避免撤销到跨会话的未知状态）。""",

    # 2 整体架构
    """应用采用「表现层—业务与状态层—数据持久层」三层结构加一个测试与证据层，全部模块均由本人独立完成，架构图右上角标注本人负责范围 100%。表现层是单个 EntryAbility 下的 Index 页面，用 Tabs 组织造物台、方案库、自检实验室三个页签：造物台用 Canvas 2D 绘制底图、网格、门窗、旋转后的物件与选中控制点，用 onTouch 接收触摸事件；方案库用 Stack 按真实坐标与旋转角绘制缩略图；自检实验室渲染 21 条断言的期望/实际对照。业务与状态层分两部分：Index.ets 内的 @State 持有 items、plans、planId、baseId、draftDirty、selectedId、conflicts、undoCount、redoCount、banner、report* 等界面状态并负责编排；domain/SpaceEngine.ts 是不 import 任何 HarmonyOS API 的纯逻辑引擎，承担底图与物件目录、OBB 几何、编辑操作、撤销重做、方案规则、存档编解码净化和自检断言，同一份源码同时被 ArkTS 编译、被 Node 22 直接加载做 50 条测试、被应用内自检调用。数据持久层是 repository/StorageService.ets，封装 Preferences 的初始化、单 JSON 快照写入与读取。以「把绿植拖到书桌上」为例：Canvas.onTouch 的 Move 事件把触点 vp 坐标除以 canvasW/底图宽度换算成米，调用 moveItem(items, dragId, tx-dragStartX, ty-dragStartY, map)；引擎内 clampItemToMap 先把越界位置钳制回画布，返回全新的 items 数组与贴边提示；Index 把返回值赋给 @State items、置 draftDirty=true，再调用 refreshDerived() 用 findConflicts() 两两求交得到 Conflict[] 与高亮 id 集；drawCanvas() 读取最新 items、conflictIds、selectedId 重绘 Canvas，冲突物件变为红色描边与红色填充，状态行和冲突条同步显示文字；抬手 Up 时 historyPush 记录修改前快照，saveNow() 把 {plans, draft, savedAt} 序列化为 JSON 交给 StorageService.save() 执行 put + flush。冷启动方向相反：aboutToAppear → StorageService.init/load → deserializeStore 净化 → applySnapshot 回填全部 @State → 横幅显示恢复摘要 → 延时重绘 Canvas。""",

    # 3 模块划分
    """模块之间始终传递 SpaceItem[]、Plan[]、DraftState、Conflict[] 这几个明确的数据结构，页面不另存一份业务状态，避免出现「画布显示 5 个物件、方案库存的却是 4 个」的分歧。表 2.1 中 M1 领域引擎是唯一的规则来源：M3 造物台、M4 方案库、M5 自检实验室都只调用它的导出函数；M2 存储服务只认字符串与时间戳，不懂业务字段；M6 是测试与证据脚本。一个实际的模块衔接例子是「方案库点打开继续编辑」：PlanTab 的「打开」按钮调用 Index.onOpenPlan(p) → 引擎 openPlan(p) 深拷贝 items 生成 DraftState（dirty=false）→ Index 把草稿字段逐项写入 @State，重置撤销栈与选中态，调用 tabsController.changeIndex(0) 把 Tabs 从方案库切回造物台 → onChange 回调触发当前页签更新与延时 drawCanvas → 同时 saveNow() 把草稿落盘，横幅清空，状态行提示「已打开「宿舍改造方案」· 修订 v1，可继续编辑」。用户追加一个绿植后点保存，upsertPlan 发现草稿 planId 命中已有方案，于是覆盖更新并把 revision 从 1 提到 2，返回的新 plans 数组整体赋给 @State plans，列表卡片随之刷新为 v2。这条链路里没有为「打开」另写一套加载逻辑，也没有绕开 upsertPlan 的校验，因此打开的方案与新建方案的后续行为完全一致。测试模块 tests/node 同样直接 import 引擎源码，Node 22 的 type-stripping 不需要额外编译步骤。""",

    # 4 本人职责
    """本项目为独立完成，本人承担从需求到交付的全部工作，可归为五块。其一，领域引擎：设计坐标系与数据模型，实现 OBB 角点计算、命中检测、Sutherland–Hodgman 多边形裁剪与鞋带公式求交（而不是 AABB 近似），实现自动寻空位、四向边界钳制、缩放三重约束、旋转自动贴边与越界拒绝、置顶/删除、快照式撤销重做、方案命名校验与新建/更新/另存/删除/打开、存档序列化与脏数据净化，并内置 21 条自检断言。其二，界面交互：三页签信息架构，Canvas 绘制（底图网格、墙体、门洞弧线、窗/背景墙、旋转物件、单字标识、选中四角控制点、冲突红色高亮），onTouch 拖拽状态机，选中操作条（缩小/放大/左转/右转/置顶/删除），常驻撤销/重做，状态反馈行，底图选择面板，方案库缩略预览与删除确认，自检报告页。其三，持久化：Preferences 单 JSON 快照、自动保存与 350ms 防抖、写入串行化（写入期间的新改动置 pendingSave，本轮结束后自动再写最新快照）、启动恢复摘要与异常降级。其四，测试与证据：50 条 Node 用例、26 条 Hypium 用例、21 条应用内断言；用 hdc + uitest 编写 16 步验收脚本采 21 张原生截图；用设备端连续截帧 + ffmpeg 合成 188.4 秒演示视频；生成架构图、流程图与报告配图。其五，文档与交付：软件需求说明书、README、运行/测试/录屏日志与个人报告。关键设计决定有：业务逻辑与 UI 彻底分离，使同一份引擎可在三端运行；重叠判定用精确多边形裁剪而不用包围盒，避免旋转物件误报；保存以「草稿 planId 是否命中」区分新建与更新，配合「另存」副本；用单 JSON 快照而非多键写入保证原子性；撤销历史不持久化并如实说明。对应源码位于 entry/src/main/ets/domain/SpaceEngine.ts、pages/Index.ets、repository/StorageService.ets，测试位于 tests/node 与 entry/src/ohosTest，脚本位于 scripts 与 tools。""",

    # 5 功能设计
    """选择造物台「添加物件 → 编辑 → 校验 → 保存 → 恢复」这条核心业务展开，流程图见图 3.1。用户点击物件库某个物件，进入 Index.onAddKind(kind)：先调用 addItem(items, kind, map)，引擎以 0.25m 网格枚举所有能容纳该物件规格的中心候选点，按到画布中心距离升序试放，返回第一个与所有现有物件重叠面积小于 0.02㎡ 的位置；若所有候选点都冲突，则把物件放在画布中央并返回 free=false，界面用黄色状态提示「画布已无空位，「xx」暂放在中央，请手动调整」。放置成功后先 historyPush 记录修改前快照，再整体替换 @State items、置 draftDirty、refresh 冲突并重绘、saveNow 落盘。第二步是编辑：onTouch 在 Down 时用 hitTest(items, tx, ty) 取逆旋转后包含该点的最上层物件，记录拖拽偏移与修改前快照；Move 时调用 moveItem，引擎把目标中心四舍五入到 0.01m，再按旋转后的包围盒计算越出哪面墙与越出距离，能放下就向外取整平移回画布内（保证四舍五入后仍在界内），返回新的物件与「已贴边：左墙」信息，界面在状态行用黄色显示并在 Up 后保留为「书桌 已贴边：左墙，已停在 (0.93, 1.30)」；Up 时把修改前快照压入撤销栈并保存。选中后操作条提供缩小（×0.85）、放大（×1.18）、左转/右转（±15°）、置顶、删除，每个操作都走「记录快照 → 调引擎 → 替换状态 → 刷新派生 → 重绘 → 保存」。第三步是校验：每次修改后 refreshDerived() 用 findConflicts 两两求交，达到阈值即红色高亮、徽标计数、冲突条展示第一条标签；全部消解后显示绿色「布局整洁」。第四步保存：upsertPlan 校验名称 1~18 字、画布非空、库未满 20 份；通过后按 planId 新建或更新，revision 递增，横幅清空，状态「已保存为新方案「宿舍改造方案」，方案库共 1 份」。边界情况包括：缩放同时受最短边 0.3m、最长边 4.0m 与旋转后不越界三重约束，到限时返回原因；旋转后包围盒大于底图直接拒绝并保持原角度；角落物件旋转 45° 先旋转再自动平移回画布；草稿有未保存改动时切换底图被拒绝并提示先保存。""",

    # 6 接口设计
    """表 3.2 的接口按业务环节调用：造物台触摸层调用 hitTest / moveItem，选中操作条调用 scaleItem / rotateItem / bringToFront / removeItem，撤销重做调用 historyUndo / historyRedo，物件库调用 addItem，保存按钮调用 upsertPlan，方案库调用 openPlan / deletePlan，启动时调用 deserializeStore，落盘前调用 serializeStore，自检页调用 runSelfTest。这些函数的共同约定是「不可变更新」：不修改传入数组与物件，返回新数组与新物件，UI 通过整体赋值让 @State 感知变化；同时统一返回结构（EditResult 含 ok、changed、items、item、message，SaveResult 含 ok、plans、plan、created、error），调用方先看 ok 再决定是否替换状态，失败时只展示 message 而不破坏现有数据。异常与边界处理在接口内部完成：id 不存在返回「未找到要移动/缩放/旋转/删除的物件」；坐标为 NaN/Infinity 返回「位置数据无效，已忽略本次移动」；缩放倍率 ≤0 返回「缩放倍数必须大于 0」；角度非法返回「旋转角度无效」；未知物件类型返回「未知的物件类型：xx」；空名称、超长名称、空画布、库满分别返回可读错误；反序列化对空串、损坏 JSON、数组结构、版本不符返回 ok=false 与空白快照，对脏数据逐项丢弃或修正。UI 侧接口如 onCanvasTouch、onSave、onSaveAs、onOpenPlan、askDeletePlan、saveNow、refreshDerived、drawCanvas 均不抛异常，失败以状态行或横幅告知用户。""",

    # 7 核心代码（说明 + 代码）
    None,

    # 8 技术应用
    """状态管理上，全部界面状态集中在 Index 的 @State：items、plans、draftDirty、selectedId、conflicts、conflictIds、undoCount、redoCount、savedAt、banner、report*；由于引擎采用不可变更新，每次操作后整体赋值即可触发依赖这些状态的节点重建。列表类 UI（方案库卡片、自检用例）用 ForEach，并刻意把状态字段拼进 key（如 p.id + '_' + p.revision + '_' + p.updatedAt、用例下标与 pass），避免复用旧节点导致修订号或通过状态不刷新。Canvas 不是响应式的，因此本人在每次状态替换后显式调用 drawCanvas()，并通过 onAreaChange 取得实际宽度后自适应高度与比例；触摸坐标以 canvasW/底图宽度换算，保证不同底图与屏幕下点位一致。选择 ArkTS / ArkUI 的原因是其声明式状态驱动与类型约束能在编译期拦截隐式 any 与错误字段；代价是写状态更新必须显式构造新对象，不能原地改数组元素。开发中真正遇到的限制有三个：其一，最初给自定义 TabBar 的 TabItem 加了 onClick 想手动切换页签，结果点击页签完全没有反应，排查后确认 Tabs 自身处理页签触摸，builder 上的 onClick 消费了事件，去掉后原生切换恢复；其二，去掉 onClick 后，方案库「打开」里直接写 this.currentTab = 0 并不会切换页签，因为 Tabs 有自己的内部索引状态，@State 只用于高亮样式，必须绑定 TabsController 并调用 changeIndex(0)；其三，方案库删除后的提示原本只写进 statusMsg，而状态行只在造物台显示，用户在方案库看不到任何反馈，于是新增 planNotice 在方案库顶部渲染操作结果。持久化选用 @kit.ArkData 的 Preferences 而不是关系型数据库：本作品数据量小（最多 20 份方案，单份数 KB），整体读写的单 JSON 快照一次 put + flush 原子、路径短、异常面小；代价是不支持复杂查询，数据量增大后需要换 RDB。测试方面利用引擎不依赖系统 API 的特点，用 Node 22 的 type-stripping 直接加载 .ts 源码执行，与设备侧 Hypium、应用内自检共用同一份逻辑，避免「测试通过但应用另一套实现」。""",

    # 9 Mock 测试设计
    """测试希望验证三件事：几何与规则在正常、边界、异常输入下都返回可预期的确定结果；方案与存档在合法与脏数据下既不误伤也不崩溃；这些规则与设备上实际运行的代码完全一致。做法是把所有 HarmonyOS 依赖挡在引擎之外：SpaceEngine.ts 只有纯函数与常量，测试用 makeItem(id, kind, x, y, w, h, rotation, z) 直接构造最小物件（1×1 方块、0.5×0.5 座椅、3.8×0.2 展板）精确控制数值，用固定 now=1000/2000 让 plan_1000 这类 id 可预测，用字符串模板注入损坏 JSON、未知 kind、重复 id、NaN 坐标等异常数据，不依赖设备、网络或存储，也不需要 mock 掉被测函数本身。输入选取的理由：正常用例覆盖主流程（轴对齐/旋转重叠面积、包含关系、四物件连续添加零冲突、保存/打开/往返）；边界用例针对最容易写错的「≥ 与 >」与端点（重叠 0.015㎡ 不报、0.03㎡ 报、边对边紧贴为 0、缩放 0.3m/4.0m 上下限、贴墙放大被拒、角落旋转 45° 自动贴边、18 字通过 19 字拒绝、方案库 20 份上限、撤销栈只留最近 2 步）；异常用例对应真实可能发生的问题（损坏 JSON、空串、版本 99、脏数据净化、未知物件、重复 id、NaN 坐标、0 倍缩放、旋转后放不下、空画布保存、名称全空格）。规模上：Node 侧 50 条（正常 20 / 边界 17 / 异常 13），文件为 tests/node/geometry.test.mjs（14 条）、editor.test.mjs（18 条）、store.test.mjs（18 条）；设备侧 Hypium 26 条（正常 10 / 边界 8 / 异常 7 / 自检汇总 1）位于 entry/src/ohosTest；应用内自检 21 条（7/7/7）由 runSelfTest() 返回逐条期望/实际。运行方式为 npm test（Node v22.23.4 直接执行 .ts 源码）、应用「自检」页点运行、DevEco 中运行 ohosTest。""",

    # 10 测试结果
    """Node 侧 50 条全部通过、失败 0，耗时约 0.2~0.3 秒，原始 TAP 输出与逐条清单见 docs/测试运行日志.md，表 5.1 摘录了十条代表性用例：正常类中轴对齐重叠面积精确为 0.50㎡、连续添加床/书桌/衣柜/展板编号 itm_1~itm_4 且 FindConflicts 为 0、序列化往返后方案名与物件数一致；边界类中向左拖出被钳制到 x=0.60 且提示「已贴边：左墙」、放大到 4.0×2.0 提示「已达最大尺寸 4.0 m」、缩小到 0.60×0.30 提示「已缩至最小尺寸 0.3 m」、45° 斜放长条按真实多边形裁剪得 0.2628㎡（AABB 近似会得到 0.6056㎡，说明不是包围盒估算）；异常类中「{not valid json」被安全降级为空白快照、混入 kind=ufo 与 x=-9 的脏存档净化后剩 1 个物件且书桌被拉回 x=0.60、3.8m 展板在 4×3m 展位旋转 90° 被拒绝并保持 0°、空画布保存返回「画布还是空的，至少添加 1 个物件再保存」。应用内自检 21/21 通过（正常 7 / 边界 7 / 异常 7，耗时约 3ms），界面显示统计卡与逐条「期望 → 实际」，对应截图 screenshots/18-selftest.jpeg。设备侧 26 条 Hypium 用例经 hvigor 编译通过（BUILD SUCCESSFUL），但本机模拟器 `hdc shell aa test` 返回 `TestFinished-ResultCode: -1 App died`，未能取得设备侧测试报告，这一点已在 README 中如实标注，不以编译通过冒充实机通过。回归方面：每次修改界面或引擎后重跑 npm test 与自检，50 条与 21 条始终全绿；修复「选中物件后无法撤销」「打开方案不切页签」两个问题后均重新跑通 16 步 UI 验收脚本并重录全部截图。""",

    # 11 问题与修复
    """开发中一个真实且有代表性的问题是「方案库点打开没有反应」。现象是：方案库列表渲染正常、卡片数据正确，点「打开」后界面纹丝不动，既不报错也不跳转；再回到造物台页签手动点，也发现点击页签本身不切换。定位分三步：第一步在 onOpenPlan 里加日志确认方法确实被执行、状态已赋值，排除数据与引擎问题；第二步观察现象「连页签本身都点不动」——因为最初为了高亮自定义 TabBar，在 TabItem 这个 @Builder 的根 Column 上加了 onClick 去改 currentTab，而 Tabs 的页签切换由组件自身处理，builder 上的 onClick 消费了触摸事件，导致原生切换失效，删除该 onClick 后页签点击恢复；第三步再测「打开」，发现 onOpenPlan 里只写了 this.currentTab = 0，而 Tabs 使用的是自己的内部索引，@State 仅用于样式高亮，赋值不会让容器切页，于是新增 private tabsController: TabsController = new TabsController()，在 Tabs({ barPosition, controller }) 上绑定，并在 onOpenPlan 与空态「去造物台」按钮中调用 tabsController.changeIndex(0)。同一轮还修复了两个反馈问题：删除副本后 statusMsg 只在造物台显示，方案库看不到任何结果，新增 planNotice 在方案库顶部渲染「已删除方案「宿舍改造方案·副本」，共剩余 3 份」；拖动时贴边提示在抬手瞬间被「已移动」覆盖，改为用 dragEdge 记录最后一次贴边信息并在 Up 时保留为「书桌 已贴边：左墙，已停在 (0.93, 1.30)」。修复后重新跑通 16 步脚本：打开方案后自动回到造物台并显示「已打开「宿舍改造方案」· 修订 v1，可继续编辑」，删除副本后提示剩余 3 份，对应提交为 7f3beab（撤销常驻）与 4e1424c（打开切页、删除提示、贴边提示保持），截图见 05-boundary、15-updated、17-library-three。""",

    # 12 运行效果
    """完整操作流程见图 6.1 与录屏 recordings/demo-recording.mp4。全新安装后冷启动，造物台顶部横幅显示「首次使用：已准备空白画布（宿舍四人间），摆好后点「保存」」，右上角状态为「尚未保存」，画布为空但已绘出网格、墙体、左下角开门弧线与上墙的窗。依次点击物件库的单人床、书桌、衣柜、绿植，四个物件被自动放到不重叠的空位，选中绿植出现四角控制点，占用率显示 13%，绿色提示「布局整洁：4 个物件互不明显重叠」。点选书桌，操作条出现缩小/放大/左转/右转/置顶/删除；连续两次放大后为 1.68×0.84m，右转两次再左转一次到 15°，旋转后的书桌保持矩形外观且仍被选中。把绿植从 (2.23,1.48) 拖到书桌中心，顶部徽标变为红色「冲突 2 处」，书桌、绿植与轻微搭边的单人床同时变红，冲突条写「单人床 与 书桌 重叠 0.06 ㎡ 等 2 处」。再按住书桌向左拖出画布，物件被钳制在左墙，状态行黄色显示「书桌 已贴边：左墙，已停在 (0.93, 1.30)」。点撤销回退，把绿植拖到右下角、把单人床左移，冲突归零并恢复绿色提示。清空方案名输入「宿舍改造方案」并保存，提示「已保存为新方案「宿舍改造方案」，方案库共 1 份」，状态变为「已保存 15:xx:xx」；点另存得到「宿舍改造方案·副本」。打开底图面板可看到三种底图，切到社团展位后名称自动建议为「社团展位方案」，添加展板/展示台/音箱/绿植并拖动展示台后保存为「社团招新展位」；再切到活动教室，添加书桌/座椅×2/绿植/音箱并保存为「活动教室沙龙」，方案库共 4 份，每张卡片都有缩略图、底图、物件数、修订号、更新时间和冲突徽标。进入方案库点第一张「打开」，自动回到造物台，追加绿植并保存后提示「已更新方案「宿舍改造方案」· 修订 v2」。删除副本时弹出二次确认，确认后提示「已删除方案「宿舍改造方案·副本」，共剩余 3 份」。最后到自检实验室点运行，显示「21 / 21 通过」、失败 0、耗时约 3ms 与逐条对照。全程每个操作都有徽标、状态行、横幅或弹窗反馈。""",

    # 13 数据恢复与集成
    """以「方案库 + 当前草稿」这组核心数据为例。产生与修改：每次添加、拖动抬手、缩放旋转删除、撤销重做、保存/另存、打开方案、切换底图、删除方案后，Index 都会调用 saveNow()；输入方案名时以 350ms 防抖写入；页面 onPageHide 与 aboutToDisappear 再兜底触发。保存路径是 buildSnapshot() 组装 {version:1, plans, draft:{planId, planName, baseId, items, dirty}, savedAt} → serializeStore() 生成 JSON 字符串 → StorageService.save(payload, savedAt) 执行 pref.put('snapshot_v1', payload)、put('saved_at', savedAt)、await flush()；写入采用串行化：正在写入时新改动只置 pendingSave=true，本轮结束后自动再写一次最新快照，避免旧快照覆盖新状态。恢复路径：冷启动 aboutToAppear → StorageService.init 取 Preferences → load() 读字符串 → deserializeStore() 校验版本并逐项净化（未知 kind 丢弃、重复 id 去重、越界坐标拉回、非法尺寸回退规格值、角度归一化、z 连续编号）→ applySnapshot 回填 plans、planId、baseId、items、draftDirty、savedAt → 横幅显示「已恢复上次编辑：草稿「宿舍改造方案」6 个物件，方案库 3 份（保存于 12-24 15:13）」。图 6.2 是强杀前后的对比：关闭前造物台显示刚追加的座椅，状态「有改动 · 自动保存中」，共 6 个物件；用 `aa force-stop com.xupeiyuan.spaceatelier` 结束进程后重新启动（不重装），顶部出现绿色恢复横幅，画布完整还原 6 个物件的位置、旋转、选中层叠关系（书桌 15° 斜放、床在左、衣柜在下、两盆绿植与扬声器等），方案库卡片显示 3/20 份且 3 份方案缩略图、修订号与更新时间均完好。此外测试覆盖了集成异常：deserializeStore 对空串、损坏 JSON、版本 99、数组结构都返回 ok=false 与空白快照；对脏数据存档净化后 1 个合法物件被拉回 x=0.60 并正常恢复。""",

    # 14 个人总结
    """这次开发中真正让我停下来查资料的，是「方案库点打开没反应」这个看似界面层的小问题。表面现象是按钮点了不动，但继续追问会发现两层原因：自定义 TabBar 的 @Builder 根节点上绑了 onClick，点击事件被它消费，Tabs 自己收不到触摸；删掉之后页签能切换了，可代码里写 this.currentTab = 0 仍然不会切页。为了确认这不是自己猜错，我查了三份资料：官方 API 参考《Tabs》（developer.huawei.com/consumer/cn/doc/harmonyos-references/ts-container-tabs）说明了 Tabs 的页签切换机制、custom tabBar 的用法以及通过 TabsController 控制切换的接口；配套的《TabsController》说明（同页 API 表格）明确 changeIndex(index: number) 才是代码驱动切换的入口；《ArkTS状态管理概述》（developer.huawei.com/consumer/cn/doc/harmonyos-guides/arkts-state-management-overview）则解释了声明式 UI 中状态与视图刷新的关系，让我明白 Tabs 的内部索引并不等同于我自己的 @State。三份资料指向同一个结论：@State 只负责样式高亮，不能代替组件内部状态；要让 Tabs 响应代码切换，必须通过 controller。按这个结论在 TabItem 上移除 onClick、给 Tabs 绑定 TabsController 并在 onOpenPlan 中调用 changeIndex(0) 后，问题解决。这件事让我形成两个习惯：看到一个「没反应」的按钮，先确认事件有没有真正到达目标组件；凡是「组件自带状态」与「自己维护的 @State」并存的地方，先查清楚谁才是真正的控制源。\n关于一项鸿蒙技术，我选的是本项目持久化真正用到的 @kit.ArkData 用户首选项（Preferences）。查证资料为官方 API 参考《@ohos.data.preferences（用户首选项）》（developer.huawei.com/consumer/cn/doc/harmonyos-references/js-apis-data-preferences）与开发指南《通过用户首选项实现数据持久化 (ArkTS)》（developer.huawei.com/consumer/cn/doc/harmonyos-guides/data-persistence-by-preferences）：它提供 Key-Value 型轻量持久化，支持 number、string、boolean、数组、Uint8Array、object、bigint 等值类型，通过 `import { preferences } from '@kit.ArkData'` 引入，getPreferences 获取实例后 put/flush 落盘；指南同时说明默认采用 XML 存储模式，并提示新存储模式随 API 版本演进、使用前需判断平台支持。它的用途是把配置、规则、小型状态快照这类「整体读写、按键取值」的数据留在本机，本项目最多 20 份方案、单份数 KB，正好落在这一区间，所以我选择它而不是引入关系型数据库，且把整个业务状态合成单个 snapshot_v1 键一次 flush，避免多键分别写入时中途退出造成不一致。它的局限也很清楚：只支持单应用内的轻量键值存储，不支持 SQL 式关系查询与大数据量；多键一致性、并发写入顺序要应用自己保证（本作品用写入串行化与 pendingSave 处理）；跨设备同步不在 Preferences 能力范围内，需要分布式数据管理；存储模式会随 API 版本变化，本机 DevEco Studio 5.0.5 对应 API 17，不能假定更高版本才有的能力可用。上述判断均来自官方文档与工程实测（强杀重启、损坏存档降级用例），不是泛泛印象。\n后续我计划完成一个具体的学习任务：把方案库从单 JSON 快照迁移到关系型数据库，并比较两种方案。具体目标是：用 relationalStore 建 plan 与 plan_item 两张表（按 planId 外键关联），实现从 v1 快照到表结构的迁移，并支持按名称搜索、按更新时间排序与分页；在 200 份方案规模下测量保存、列表加载与单份打开的耗时，与现有 Preferences 方案对比；同时保留现有 50 条引擎测试作为回归，并为迁移逻辑补写「旧快照缺字段」「外键孤儿行」两类异常用例。资料途径是官方文档中心（developer.huawei.com/consumer/cn/doc）中的《@ohos.data.relationalStore（关系型数据库）》API 参考与《通过关系型数据库实现数据持久化 (ArkTS)》开发指南，先核对 relationalStore 与 RdbPredicates 的接口签名与 API 版本，再在 DevEco Studio 中对照本机 SDK 的 d.ts 确认可用性；成效验证以实测耗时、回归测试全绿和模拟器重启恢复截图为依据，若耗时没有明显优势则保留 Preferences 并在 README 写明结论。以上文档均于 2026 年 12 月通过华为开发者官网文档中心按标题检索核对，API 版本以本机 DevEco Studio 5.0.5（API 17）为准，若链接随文档改版失效可按文档标题重新检索。""",
]

CODE_EXPLAIN = """本人最具代表性的代码有两段。第一段是领域引擎的旋转矩形重叠面积计算，位于 entry/src/main/ets/domain/SpaceEngine.ts 的 clipPolygon() 与 overlapArea()（提交 3d048fd）。它解决的问题是：两个矩形都可能旋转任意角度，用轴对齐包围盒（AABB）估面积会把斜放的长条误判成大面积重叠（例如 2.0×0.2 的长条转 45° 与 1×1 方块同心时，包围盒重叠约 0.6056㎡，真实重叠只有 0.2628㎡）。实现思路是把两个旋转矩形各自看作凸四边形，用 Sutherland–Hodgman 算法把 A 的四个顶点逐个按 B 的四条边裁剪，保留位于边内侧（叉积 ≥ -1e-9）的顶点与交点，得到交集多边形后用鞋带公式求面积；先做 AABB 快速排斥以提前返回 0。关键判断有三处：裁剪方向需按有向面积统一为逆时针；叉积为负说明点在边外侧，需要按 t = sp/(sp-sq) 求与当前裁剪边的交点并插入；面积小于 0.02㎡ 时不判冲突，避免轻微搭边打扰用户。
"""

CODE_BLOCK_1 = """// entry/src/main/ets/domain/SpaceEngine.ts —— clipPolygon() / overlapArea()
export function clipPolygon(subject: Point[], clip: Point[]): Point[] {
  if (subject.length < 3 || clip.length < 3) return [];
  let clipPoly: Point[] = [];
  for (let i = 0; i < clip.length; i++) clipPoly.push(clip[i]);
  if (polygonSignedArea(clipPoly) < 0) clipPoly.reverse();     // 统一裁剪边方向
  let output: Point[] = [];
  for (let i = 0; i < subject.length; i++) output.push(subject[i]);
  for (let e = 0; e < clipPoly.length; e++) {                // 逐条裁剪边
    if (output.length === 0) break;
    const a = clipPoly[e];
    const b = clipPoly[(e + 1) % clipPoly.length];
    const input: Point[] = output;
    output = [];
    for (let i = 0; i < input.length; i++) {
      const p = input[i];
      const q = input[(i + 1) % input.length];
      const sp = sideOf(a, b, p);
      const sq = sideOf(a, b, q);                             // 叉积：>=0 在边内侧
      const pIn = sp >= -1e-9;
      const qIn = sq >= -1e-9;
      if (pIn && qIn) output.push(q);
      else if (pIn && !qIn || !pIn && qIn) {
        const t = sp / (sp - sq);                             // 线段 pq 与边 ab 的交点
        output.push({ x: p.x + (q.x - p.x) * t, y: p.y + (q.y - p.y) * t });
        if (!pIn && qIn) output.push(q);
      }
    }
  }
  return output;
}

export function overlapArea(a: SpaceItem, b: SpaceItem): number {
  const boxA = itemAABB(a);
  const boxB = itemAABB(b);                                   // AABB 快速排斥
  if (boxA.maxX <= boxB.minX + 1e-9 || boxB.maxX <= boxA.minX + 1e-9) return 0;
  if (boxA.maxY <= boxB.minY + 1e-9 || boxB.maxY <= boxA.minY + 1e-9) return 0;
  const poly = clipPolygon(itemCorners(a), itemCorners(b));   // 两个 OBB 求交
  if (poly.length < 3) return 0;
  return polygonArea(poly);                                   // 鞋带公式
}"""

CODE_EXPLAIN_2 = """第二段是等比缩放的三重约束与画布拖拽状态机，分别位于 SpaceEngine.ts 的 scaleItem()（提交 3d048fd）与 Index.ets 的 onCanvasTouch()（提交 1219195）及修复提交 4e1424c。scaleItem 先按「最短边不小于 0.3m、最长边不大于 4.0m」算出允许的缩放倍数区间并夹住用户倍数，再把当前角度下的包围盒半宽/半高折算成「到四面墙还能放大多少」的上限，取更严者；若最终倍数与 1 的差小于 0.005，则不改数据并返回具体原因（已贴近画布边界 / 已达最大尺寸 / 已缩至最小尺寸）。onCanvasTouch 用 Down/Move/Up 三阶段维护拖拽：Down 命中取最上层物件并保存「修改前快照」，Move 实时调用 moveItem 并用 dragEdge 记住贴边信息、重绘与更新状态，Up 时才把快照压入撤销栈并 saveNow，保证一次拖动只产生一条撤销记录。"""
CODE_BLOCK_2 = """// entry/src/main/ets/domain/SpaceEngine.ts —— scaleItem() 约束计算（节选）
const minScale = Math.max(MIN_ITEM_SIZE / cur.w, MIN_ITEM_SIZE / cur.h);   // 最短边 0.3m
const maxScale = Math.min(MAX_ITEM_SIZE / cur.w, MAX_ITEM_SIZE / cur.h);   // 最长边 4.0m
let s = factor;
if (s > maxScale) s = maxScale;
if (s < minScale) s = minScale;
const rad = normalizeRotation(cur.rotation) * Math.PI / 180;
const unitHalfW = (Math.abs(Math.cos(rad)) * cur.w + Math.abs(Math.sin(rad)) * cur.h) / 2;
const unitHalfH = (Math.abs(Math.sin(rad)) * cur.w + Math.abs(Math.cos(rad)) * cur.h) / 2;
const allowedS = Math.min(Math.min(cur.x, map.width - cur.x) / unitHalfW,
                          Math.min(cur.y, map.height - cur.y) / unitHalfH); // 到四墙的放大上限
if (s > allowedS) { s = allowedS; limitedByBoundary = true; }
if (Math.abs(s - 1) < 0.005) { return result(cloneItems(items), cur, cur, false, false, why); }

// entry/src/main/ets/pages/Index.ets —— onCanvasTouch() 拖拽状态机（节选）
if (event.type === TouchType.Down) {
  const hit = hitTest(this.items, tx, ty);          // 取最上层命中物件
  this.dragMoved = false; this.dragEdge = '';
  if (hit) {
    this.selectedId = hit.id; this.dragId = hit.id;
    this.dragStartX = tx - hit.x; this.dragStartY = ty - hit.y;
    this.dragBefore = cloneItems(this.items);       // 记录修改前快照
  } else { this.selectedId = ''; this.dragId = ''; }
  this.drawCanvas(); return;
}
if (event.type === TouchType.Move && this.dragId.length > 0) {
  const res = moveItem(this.items, this.dragId, tx - this.dragStartX, ty - this.dragStartY, map);
  if (res.ok && res.item) {
    if (res.changed) this.dragMoved = true;
    this.items = res.items; this.draftDirty = true;
    this.refreshDerived();                          // 重新计算冲突
    if (res.message.length > 0) { this.dragEdge = res.message; this.setStatus(res.message, 'warn'); }
    this.drawCanvas();
  }
  return;
}
if ((event.type === TouchType.Up || event.type === TouchType.Cancel) && this.dragId.length > 0 && this.dragMoved) {
  historyPush(this.history, this.dragBefore);       // 一次拖动只记一条撤销
  this.syncHistory();
  this.setStatus(this.dragEdge.length > 0 ? this.dragEdge + '，已停在 (' + this.posOf(this.dragId) + ')'
                 : '已移动「' + this.nameOf(this.dragId) + '」到 (' + this.posOf(this.dragId) + ')',
                 this.dragEdge.length > 0 ? 'warn' : 'ok');
  this.saveNow();                                   // 串行写入 Preferences
}"""

TABLE_ROWS = {
    0: [  # 表1.1 项目基本信息
        ['作品名称', '空间造物局（SpaceAtelier）'],
        ['指定主题', '主题二：空间造物局——交互式空间布置与方案编辑 App'],
        ['姓名（学号）', '徐培源（20230313121）'],
        ['GitHub账号', 'xupeiyuan-create'],
        ['GitHub仓库链接', 'https://github.com/xupeiyuan-create/spaceatelier-harmony'],
        ['小组成员', '无（独立完成：需求、领域引擎、界面交互、持久化、测试、运行证据与文档均由本人承担）'],
        ['开发环境', 'DevEco Studio 5.0.5 Release（HarmonyOS 5.0.5 / API 17）、ArkTS + ArkUI（Stage 模型）、@kit.ArkData Preferences；Node.js 22 用于纯逻辑测试；Huawei_Phone 模拟器（1260×2720）'],
    ],
    1: [  # 表2.1 系统模块及接口关系
        ['M1 领域引擎\nSpaceEngine.ts', '底图/物件目录、OBB 几何与碰撞、编辑操作、撤销重做、方案规则、存档编解码与净化、21 条自检', '物件数组/参数/底图 → 新物件数组、Conflict[]、EditResult / SaveResult / DecodeResult', '徐培源'],
        ['M2 存储服务\nStorageService.ets', 'Preferences 初始化、单 JSON 快照写入与读取、异常吞并', '(payload, savedAt) → Promise<boolean>；load() → Promise<string>', '徐培源'],
        ['M3 造物台\nIndex.ets（EditorTab）', 'Canvas 绘制、onTouch 拖拽与选中、选中操作条、物件库、底图面板、状态反馈、自动保存触发', '手势/按钮事件 → @State 更新 → 重绘 + 落盘', '徐培源'],
        ['M4 方案库\nIndex.ets（PlanTab）', '缩略预览、打开继续编辑、另存入口、删除二次确认、操作提示条', 'Plan[] → 卡片列表；点击 → 打开 / 删除', '徐培源'],
        ['M5 自检实验室\nIndex.ets（LabTab）', '调用 runSelfTest() 并渲染统计卡与逐条期望/实际', '无 → TestReport 明细', '徐培源'],
        ['M6 测试与证据\n tests / scripts / tools', 'Node 50 条、Hypium 26 条、UI 自动化 16 步、截图与录屏、示意图与报告生成', '源码/模拟器 → TAP 日志、21 张截图、mp4、文档', '徐培源'],
    ],
    2: [  # 表3.1 主要数据模型
        ['BaseMap / ItemSpec', 'id: BaseMapId；name；width/height/grid: number；doorX/Y/W；windowX/Y/W；kind: ItemKind；w/h；color/tint', '3 种底图尺寸与固定设施；8 种物件默认规格与配色', '引擎常量表，按 id/kind 引用，不持久化'],
        ['SpaceItem', 'id: string；kind: ItemKind；name: string；x/y: number（中心，米）；w/h: number；rotation: number（0~359°）；z: number', '画布上一个可旋转、可层叠的物件实例', '随草稿与方案存入 JSON 快照'],
        ['Conflict', 'aId/bId/aName/bName: string；area: number（㎡）；ratio: number；label: string', '一处达到 0.02㎡ 阈值的明显重叠及其可读描述', '运行时由 findConflicts 派生，不持久化'],
        ['Plan / DraftState', 'Plan：id/name/baseId/items/createdAt/updatedAt/revision；Draft：planId/planName/baseId/items/dirty', '已命名保存的方案；当前编辑中的草稿（planId 为空表示未保存新方案）', 'plans[] 与 draft 随快照持久化，任何改动自动写入'],
        ['StoreSnapshot / HistoryState', 'version: 1；plans；draft；savedAt；past/future: SpaceItem[][]；limit: 40', '持久化根对象；会话内撤销/重做栈', 'Preferences 键 snapshot_v1；撤销栈仅内存，重启清空'],
        ['TestCase / TestReport', 'group/name/input/expected/actual/pass；total/passed/failed/normal/boundary/exception/durationMs', '自检实验室单条断言与汇总报告', '运行时生成，不持久化'],
    ],
    3: [  # 表3.2 模块接口
        ['addItem(items, kind, map)', 'items: SpaceItem[]；kind: string；map: BaseMap', 'AddResult{ok, items, item, free, message}', '未知 kind 返回「未知的物件类型」；无空位放中央并 free=false 提示'],
        ['hitTest(items, px, py)', 'items: SpaceItem[]；px/py: number（米）', 'SpaceItem | null', '逆旋转局部坐标判定；多点命中取 z 最大；空白返回 null'],
        ['moveItem(items, id, nx, ny, map)', 'id: string；nx/ny: number', 'EditResult{ok, changed, items, item, message}', 'id 不存在/坐标非有限数返回 ok=false；越界按旋转后 AABB 钳制并给出贴边墙名'],
        ['scaleItem(items, id, factor, map)', 'factor: number', 'EditResult', 'factor≤0 拒绝；受 0.3m/4.0m 与到墙距离三重约束，s≈1 时不改数据并说明原因'],
        ['rotateItem(items, id, delta, map)', 'delta: number（±15）', 'EditResult', '旋转后包围盒大于底图拒绝并保持原角度；越界先自动平移贴边'],
        ['upsertPlan(plans, draft, now)', 'plans: Plan[]；draft: DraftState；now: number', 'SaveResult{ok, plans, plan, created, error}', '名称 1~18 字、非空画布、≤20 份；planId 命中则更新并 revision+1，否则新建 plan_<ts>'],
        ['deletePlan / openPlan', '(plans, planId, draft)；plan', 'DeleteResult；DraftState（深拷贝）', '删除不存在返回 deleted=false；删当前草稿对应方案时 planId 清空、dirty=true'],
        ['serializeStore / deserializeStore', 'StoreSnapshot；text: string', 'string；DecodeResult{ok, snapshot, error}', '空串/损坏 JSON/数组/版本不符返回空白快照；脏数据丢弃或修正后恢复'],
    ],
    4: [  # 表4.1 本人 Git 提交记录
        ['4aa9cb6', 'chore: 初始化 HarmonyOS 5.0.5(API 17) 工程脚手架', 'build-profile.json5、AppScope、entry 配置、resources、EntryAbility.ets、scripts/env.sh'],
        ['3d048fd', 'feat(engine): 新增纯逻辑空间布置引擎 SpaceEngine', 'domain/SpaceEngine.ts（模型、底图与物件、OBB 几何、编辑操作、撤销重做、方案规则、存档编解码、21 条自检）'],
        ['1219195', 'feat(ui): 造物台 Canvas 交互、方案库与自检页', 'pages/Index.ets、repository/StorageService.ets'],
        ['5361ec4', 'test: 新增 50 条 Node 自动化测试', 'tests/node/geometry.test.mjs、editor.test.mjs、store.test.mjs、package.json'],
        ['bb4e5b1', 'chore(scripts): 新增 hdc+uitest 界面自动化驱动脚本', 'scripts/ui.py'],
        ['7f3beab', 'fix(ui): 撤销/重做常驻状态栏', 'Index.ets：选中物件后仍可撤销/重做'],
        ['299c8f4', 'test(hypium): 新增 26 条设备侧 ohosTest 用例', 'entry/src/ohosTest 模块、SpaceEngine.test.ets、List.test.ets'],
        ['4e1424c', 'fix(ui): 打开方案切回造物台、方案库删除提示与贴边提示保持', 'Index.ets：TabsController、planNotice、dragEdge'],
        ['d3b4f78', 'test(evidence): 新增验收自动化、录屏与报告配图脚本', 'scripts/demo.py、record.py、ui.py，tools/make_diagrams.py、make_report_assets.py'],
        ['339dd10', 'docs: 补充 README、软件需求说明书与测试/运行/录屏日志', 'README.md、docs/*.md、docs/*.png'],
        ['b4328b8', 'test(evidence): 入库 21 张原生截图与 3 分 08 秒演示视频', 'screenshots/01~21、recordings/demo-recording.mp4'],
    ],
    5: [  # 表5.1 模块测试记录
        ['正常', '两 1×1 方块中心距 0.5m；重叠面积计算', '0.50㎡', '通过：`【正常】轴对齐两个 1×1 方块错位 0.5m，重叠面积应为 0.5㎡` ok，实际 0.5000'],
        ['正常', '空画布依次添加 bed/desk/wardrobe/board', '编号 itm_1~itm_4，零冲突', '通过：`【正常】连续添加床、书桌、衣柜、展板…` ok，findConflicts=0'],
        ['正常', '命名为「宿舍方案一」，2 物件，now=1000', '新建 plan_1000，revision=1，序列化往返一致', '通过：store.test.mjs 与自检 `【正常】新方案保存入方案库` ok'],
        ['边界', '书桌 1.2×0.6 从 (3,2.1) 拖到 x=-5', '钳制 x=0.60，提示「已贴边：左墙」', '通过：`【边界】拖向四面墙都会被钳制…` ok；截图 05-boundary 实拍'],
        ['边界', '书桌居中 ×10 倍 / ×0.01 倍；3.8×0.2 展板在 4×3m 展位旋转 90°', '4.0×2.0 提示已达最大尺寸；0.60×0.30 提示已缩至最小；旋转被拒并保持 0°', '通过：editor.test.mjs 三条边界用例 ok；自检对应 3 条 pass'],
        ['边界', '重叠 0.015㎡ 与 0.03㎡；边对边紧贴', '0.015 不报冲突；0.03 报 1 处面积 0.03；紧贴面积为 0', '通过：geometry.test.mjs 三条阈值用例 ok'],
        ['边界', '方案名 18 字与 19 字；纯空格；库内 20 份再新建', '18 字通过、19 字拒绝；空格提示起名；20 份时新建被拒、更新已有仍成功', '通过：store.test.mjs 四条边界用例 ok'],
        ['异常', '存档文本「{not valid json」；空串；version=99；数组结构', '不抛异常，返回可读错误与空白快照', '通过：`【异常】损坏的 JSON 不会抛异常…` ok；应用内自检 `【异常】损坏存档安全降级` pass'],
        ['异常', '脏存档：kind=ufo、重复 id、x=-9、w=-5、rotation=400、x="NaN"', '丢弃 3 条非法项，剩 2 条；书桌 x 拉回 0.60；非法宽度回退 0.45；角度归一化为 40°', '通过：`【异常】脏数据净化…` ok；自检 `【异常】未知物件被丢弃、越界物件被拉回` pass'],
        ['异常', '空画布保存；0 倍缩放；NaN 坐标；未知类型 ufo；不存在 id itm_999', '分别返回「画布还是空的…」「缩放倍数必须大于 0」「位置数据无效…」「未知的物件类型」「未找到…」', '通过：editor/store 异常用例 ok；截图 18-selftest 显示 21/21 通过'],
    ],
}


# ============================================================ 排版
def apply_format(doc):
    body = doc.element.body
    cover_elems = set()
    for el in list(body)[:16]:
        if el.tag.endswith('}p'):
            cover_elems.add(id(el))

    for p in doc.paragraphs:
        if id(p._p) in cover_elems:
            continue
        st = p.style.name
        pf = p.paragraph_format
        has_img = 'graphic' in p._p.xml
        txt = p.text.strip()
        if has_img:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_before = Pt(6)
            pf.space_after = Pt(3)
            pf.first_line_indent = Cm(0)
            continue
        if st == 'Heading 1':
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_before = Pt(18)
            pf.space_after = Pt(12)
            pf.first_line_indent = Cm(0)
            pf.keep_with_next = True
            for r in p.runs:
                set_run_font(r, CN_HEAD, EN_HEAD, HEAD1_SIZE, False)
            continue
        if st == 'Heading 2':
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_before = Pt(12)
            pf.space_after = Pt(6)
            pf.first_line_indent = Cm(0)
            pf.left_indent = Cm(0)
            pf.keep_with_next = True
            for r in p.runs:
                set_run_font(r, CN_HEAD, EN_HEAD, HEAD2_SIZE, False)
            continue
        if st == '图表标题五号':
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_before = Pt(6)
            pf.space_after = Pt(3)
            pf.first_line_indent = Cm(0)
            pf.keep_with_next = True
            for r in p.runs:
                set_run_font(r, CN_BODY, EN_BODY, 10.5, False)
            continue
        if st in ('填写提示蓝色', '学生正文规范') and txt:
            has_code = any(r.font.name == EN_CODE for r in p.runs)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ('http' in txt or 'developer.huawei' in txt) else WD_ALIGN_PARAGRAPH.JUSTIFY
            if has_code:
                pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
                pf.first_line_indent = Cm(0)
                pf.space_before = Pt(3)
                pf.space_after = Pt(3)
            else:
                pf.line_spacing = Pt(BODY_LINE)
                pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                pf.first_line_indent = Cm(0.74)
                pf.space_before = Pt(0)
                pf.space_after = Pt(0)
            for r in p.runs:
                if r.font.name == EN_CODE:
                    set_run_font(r, EN_CODE, EN_CODE, 8, False)
                else:
                    set_run_font(r, CN_BODY, EN_BODY, BODY_SIZE, False)

    for ti, t in enumerate(doc.tables):
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        size = 8.5 if ti in (2, 3, 5) else 9
        for ri, row in enumerate(t.rows):
            trPr = row._tr.get_or_add_trPr()
            if ri == 0:
                trPr.append(OxmlElement('w:tblHeader'))
            trPr.append(OxmlElement('w:cantSplit'))
            for cell in row.cells:
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if ri == 0:
                    shade_cell(cell, 'F2F2F2')
                for cp in cell.paragraphs:
                    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER if ri == 0 else WD_ALIGN_PARAGRAPH.LEFT
                    cpf = cp.paragraph_format
                    cpf.line_spacing_rule = WD_LINE_SPACING.SINGLE
                    cpf.space_before = Pt(1)
                    cpf.space_after = Pt(1)
                    cpf.first_line_indent = Cm(0)
                    for r in cp.runs:
                        set_run_font(r, CN_BODY, EN_BODY, size, ri == 0)

    children = list(body)
    keep_prefix = 16
    for i, el in enumerate(children):
        if i < keep_prefix:
            continue
        if not el.tag.endswith('}p'):
            continue
        xml = etree.tostring(el, encoding='unicode')
        has_img = 'graphic' in xml
        txt = ''.join(n.text or '' for n in el.iter(qn('w:t'))).strip()
        if has_img or txt:
            continue
        if 'page' in xml and 'w:br' in xml:
            p = Paragraph(el, doc)
            pf = p.paragraph_format
            pf.line_spacing = Pt(1)
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            for r in p.runs:
                r.font.size = Pt(1)
            continue
        if 'w:sectPr' in xml:
            # 目录与正文之间的分节符段落：必须保留，否则目录与正文挤在同一页
            p = Paragraph(el, doc)
            pf = p.paragraph_format
            pf.line_spacing = Pt(1)
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            for r in p.runs:
                r.font.size = Pt(1)
            continue
        body.remove(el)

    # 页码：封面与目录沿用模板（无页码）；仅正文所在最后一节写入 PAGE 域，页码从 1 开始
    secs = doc.sections
    for idx, sec in enumerate(secs):
        if idx == len(secs) - 1:
            add_page_number(sec)
            sectPr = sec._sectPr
            pg = sectPr.find(qn('w:pgNumType'))
            if pg is None:
                pg = OxmlElement('w:pgNumType')
                sectPr.append(pg)
            pg.set(qn('w:fmt'), 'decimal')
            pg.set(qn('w:start'), '1')


def add_page_number(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    set_run_font(p.add_run('- '), CN_BODY, EN_BODY, 9)
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), ' PAGE ')
    inner_r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    rFonts = OxmlElement('w:rFonts')
    rFonts.set(qn('w:ascii'), EN_BODY)
    rFonts.set(qn('w:hAnsi'), EN_BODY)
    rFonts.set(qn('w:eastAsia'), CN_BODY)
    rPr.append(rFonts)
    sz = OxmlElement('w:sz')
    sz.set(qn('w:val'), '18')
    rPr.append(sz)
    inner_r.append(rPr)
    t = OxmlElement('w:t')
    t.text = '1'
    inner_r.append(t)
    fld.append(inner_r)
    p._p.append(fld)
    set_run_font(p.add_run(' -'), CN_BODY, EN_BODY, 9)



def set_cover_underlined(p, text):
    """封面填空统一格式：与模板一致的黑体 15pt + 下划线，仅保留「标签 run + 带下划线的填空 run」。"""
    for r in list(p.runs)[1:]:
        r._element.getparent().remove(r._element)
    r = p.add_run(text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(15)
    r.font.underline = True
    rPr = r._element.get_or_add_rPr()
    rf = rPr.get_or_add_rFonts()
    rf.set(qn('w:eastAsia'), '黑体')
    rf.set(qn('w:ascii'), 'Times New Roman')
    rf.set(qn('w:hAnsi'), 'Times New Roman')



def main():
    tpl = Document(TPL)
    doc = Document(TPL)
    remove_scoring_section(doc)

    # 1) 封面：姓名 / 学号 / 班级
    for p in doc.paragraphs:
        t = p.text
        if '班    级' in t and '__23物联1/2' in t:
            for r in p.runs:
                if '__23物联1/2' in r.text:
                    r.text = r.text.replace('__23物联1/2_____', '23物联1         ')
        elif t.strip().startswith('学生姓名') and len(p.runs) >= 2:
            # 与「班级 / 指导教师」同样式：黑体 15pt、带下划线；值从第 10 个空格处开始，下划线总宽约 139pt
            set_cover_underlined(p, ' ' * 10 + '徐培源' + ' ' * 15)
        elif t.strip().startswith('学    号') and len(p.runs) >= 2:
            set_cover_underlined(p, ' ' * 10 + '20230313121' + ' ' * 5)

    # 2) 正文 15 个填写提示
    hints = [p for p in doc.paragraphs if p.text.strip().startswith('【填写提示】')]
    assert len(hints) == 15, '模板填写提示段落数应为 15，实际 %d' % len(hints)
    for i, p in enumerate(hints):
        if i == 7:
            replace_parts(p, [
                (CODE_EXPLAIN, '宋体', 10.5, None),
                (CODE_BLOCK_1, 'Consolas', 8.0, None),
                (CODE_EXPLAIN_2, '宋体', 10.5, None),
                (CODE_BLOCK_2, 'Consolas', 8.0, None),
            ])
        elif i == 14:
            split_into_paragraphs(p, HINTS[14].split('\n'))
        else:
            replace(p, HINTS[i])

    # 3) 表格
    for idx, rows in TABLE_ROWS.items():
        fill_rows_flexible(doc.tables[idx], rows, size=8.5 if idx in (2, 3, 5) else 9)

    # 4) 图题后插图
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith('图2.1'):
            insert_picture_after(p, ARCH, 14.4)
        elif t.startswith('图3.1'):
            insert_picture_after(p, FLOW, 12.8)
        elif t.startswith('图6.1'):
            insert_picture_after(p, SHOT_MAIN, 14.4)
        elif t.startswith('图6.2'):
            insert_picture_after(p, SHOT_RESTORE, 12.0)

    # 5) Git 表后说明
    for p in doc.paragraphs:
        if p.text.strip().startswith('个人贡献以GitHub实际代码变更'):
            replace(p, '上表列出 11 条代表性提交，按真实开发顺序覆盖「脚手架 → 引擎 → 界面 → 测试 → 脚本 → 修复 → 文档 → 证据」。'
                       '本人账号 xupeiyuan-create 在本仓库的提交均可按作者筛选核验：4aa9cb6 工程脚手架 → 3d048fd 领域引擎 → '
                       '1219195 造物台/方案库/自检页 → 5361ec4 50 条 Node 测试 → bb4e5b1 uitest 驱动脚本 → 7f3beab 撤销常驻修复 → '
                       '299c8f4 26 条 Hypium 用例 → 4e1424c 打开方案切页/删除提示/贴边提示修复 → d3b4f78 验收自动化与录屏脚本 → '
                       '339dd10 README 与需求/测试/运行文档 → b4328b8 21 张截图与演示视频。本报告成稿后另有收尾提交（入库报告与提交记录表更新），'
                       '以仓库提交历史为准。个人贡献以 GitHub 实际代码变更及提交记录为准。')

    apply_format(doc)
    doc.save(OUT)

    # 6) 校验
    out = Document(OUT)
    assert not any(p.text.strip() == '评分标准' for p in out.paragraphs), '评分标准段落仍然存在'
    assert len(out.tables) == 6, '应剩 6 张正文表，实际 %d' % len(out.tables)
    for i in range(6):
        assert len(out.tables[i].columns) == len(tpl.tables[i + 4].columns), '表 %d 列数被改动' % i
        head_a = [c.text for c in tpl.tables[i + 4].rows[0].cells]
        head_b = [c.text for c in out.tables[i].rows[0].cells]
        assert head_a == head_b, '表 %d 表头被改动：%r -> %r' % (i, head_a, head_b)
    print('校验通过：评分标准已删除；6 张正文表表头与列数与模板一致；封面已填姓名/学号/班级。')
    print('saved', OUT)
    # 仓库内同步副本
    rep_dir = os.path.join(REPO, 'report')
    os.makedirs(rep_dir, exist_ok=True)
    shutil.copyfile(OUT, os.path.join(rep_dir, OUT_NAME))
    print('copied to report/')


if __name__ == '__main__':
    main()
