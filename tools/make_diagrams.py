# -*- coding: utf-8 -*-
"""生成报告用示意图：系统架构图、模块业务流程图（PIL 绘制，非运行截图）。

用法：python tools/make_diagrams.py
输出：docs/系统架构图.png、docs/业务流程图.png
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
os.makedirs(DOCS, exist_ok=True)

INK = '#22272E'
SUB = '#5B6470'
LINE = '#CFC7B8'
PAPER = '#FBF8F2'
ACCENT = '#B5532F'
ACCENT_SOFT = '#F8E6DA'
SAGE = '#3F7A64'
SAGE_SOFT = '#E1EFE8'
AMBER = '#956515'
AMBER_SOFT = '#FBF0D9'
BLUE = '#3D6C99'
BLUE_SOFT = '#E1EBF4'


def F(size, bold=False):
    for p in (['C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/msyh.ttc'] if bold
              else ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf']):
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=0)
    return ImageFont.load_default()


def ctext(d, box, text, font, fill, spacing=6):
    """在矩形内居中绘制多行文本"""
    x1, y1, x2, y2 = box
    lines = text.split('\n')
    heights = [d.textbbox((0, 0), ln, font=font) for ln in lines]
    hs = [h[3] - h[1] for h in heights]
    total = sum(hs) + spacing * (len(lines) - 1)
    y = y1 + (y2 - y1 - total) / 2
    for ln, bb, hh in zip(lines, heights, hs):
        tw = bb[2] - bb[0]
        d.text((x1 + (x2 - x1 - tw) / 2 - bb[0], y - bb[1]), ln, font=font, fill=fill)
        y += hh + spacing


def box(d, box, fill, outline, radius=14, width=2):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def arrow(d, x1, y1, x2, y2, color=SUB, width=3, label=None, label_side='right'):
    d.line([(x1, y1), (x2, y2)], fill=color, width=width)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    L = 12
    for delta in (math.radians(26), -math.radians(26)):
        d.line([(x2, y2), (x2 - L * math.cos(ang - delta), y2 - L * math.sin(ang - delta))], fill=color, width=width)
    if label:
        f = F(17)
        if label_side == 'right':
            d.text((x1 + 10, (y1 + y2) / 2 - 22), label, font=f, fill=color)
        elif label_side == 'above':
            bb = d.textbbox((0, 0), label, font=f)
            d.text(((x1 + x2) / 2 - (bb[2] - bb[0]) / 2, min(y1, y2) - 26), label, font=f, fill=color)
        else:
            d.text(((x1 + x2) / 2 - 60, (y1 + y2) / 2 + 8), label, font=f, fill=color)


# ------------------------------------------------------------------ 系统架构图
def build_arch():
    W, H = 1600, 1200
    img = Image.new('RGB', (W, H), '#FFFFFF')
    d = ImageDraw.Draw(img)
    # 标题
    d.text((64, 34), '图2.1  空间造物局系统架构图', font=F(34, True), fill=INK)
    d.text((64, 86), '独立完成：以下全部模块均由本人设计与实现，右上角标注本人负责范围（100%）', font=F(20), fill=SUB)

    # 本人负责范围标注
    d.rounded_rectangle((1458, 26, 1566, 104), radius=12, fill=ACCENT_SOFT, outline=ACCENT, width=2)
    ctext(d, (1458, 26, 1566, 104), '本人负责\n（100%）', F(19, True), ACCENT)

    # 分层
    layers = [
        ('表现层\nArkUI', 148, 292, [
            ('造物台 EditorTab', 'Canvas 画布 · 触摸拖拽 · 选中控制点\n底图切换 · 选中操作条 · 状态反馈行', ACCENT_SOFT, ACCENT),
            ('方案库 PlanTab', '缩略预览 Stack 绘制 · 打开继续编辑\n删除二次确认 · 修订号 / 冲突徽标', SAGE_SOFT, SAGE),
            ('自检实验室 LabTab', '一键执行 21 条引擎断言\n统计卡 · 逐条期望/实际对照', BLUE_SOFT, BLUE),
        ]),
        ('业务与\n状态层\nArkTS', 486, 270, [
            ('页面状态与交互编排\nIndex.ets @State', 'items / plans / draftDirty / selectedId\nconflicts / undoCount / report* / banner', '#F1ECE1', INK),
            ('纯逻辑领域引擎\nSpaceEngine.ts', '几何与 OBB 碰撞 · 编辑操作 · 撤销重做\n方案规则 · 存档编解码与净化 · 自检', ACCENT_SOFT, ACCENT),
        ]),
        ('数据\n持久层', 826, 206, [
            ('StorageService.ets', 'Preferences 单例 · init / save / load\n整份 JSON 快照一次 put + flush', SAGE_SOFT, SAGE),
            ('Preferences 存储', '库名 space_atelier_store\n键 snapshot_v1（≤20 份方案，数 KB）', '#F1ECE1', INK),
        ]),
    ]
    y0 = 148
    for title, top, height, comps in layers:
        d.rounded_rectangle((64, top, 1536, top + height), radius=20, fill=PAPER, outline=LINE, width=2)
        d.rounded_rectangle((64, top, 232, top + height), radius=20, fill='#EFE9DD', outline=LINE, width=2)
        ctext(d, (64, top + 10, 232, top + height - 10), title, F(23, True), INK, spacing=8)
        n = len(comps)
        gap = 24
        cw = (1536 - 256 - gap * (n - 1)) / n
        for i, (name, desc, fill, outline) in enumerate(comps):
            x1 = 256 + i * (cw + gap)
            x2 = x1 + cw
            box(d, (x1, top + 24, x2, top + 86), fill, outline, radius=12, width=2)
            ctext(d, (x1, top + 24, x2, top + 86), name, F(21, True), outline)
            box(d, (x1, top + 98, x2, top + height - 22), '#FFFFFF', outline, radius=12, width=1)
            ctext(d, (x1 + 8, top + 98, x2 - 8, top + height - 22), desc, F(17), SUB, spacing=7)

    # 平台能力层
    top = 1096
    d.rounded_rectangle((64, top, 1536, top + 76), radius=16, fill='#EFE9DD', outline=LINE, width=2)
    ctext(d, (80, top + 6, 1520, top + 70),
          'HarmonyOS 5.0.5(API 17) 平台能力：ArkTS / ArkUI 声明式布局 · Canvas 2D · TouchEvent · @kit.ArkData Preferences · @kit.AbilityKit Ability · @kit.PerformanceAnalysisKit hilog',
          F(19), INK)

    # 调用箭头
    # 表现层 <-> 状态/引擎
    arrow(d, 500, 440, 500, 486, ACCENT, 3)
    arrow(d, 610, 486, 610, 440, SUB, 2)
    d.text((620, 448), '调用纯函数 / 读状态', font=F(16), fill=SUB)
    # 引擎 -> 存储
    arrow(d, 520, 756, 520, 826, SAGE, 3)
    d.text((534, 776), 'serializeStore / deserializeStore', font=F(16), fill=SAGE)
    arrow(d, 760, 826, 760, 756, SUB, 2)
    # 存储 -> Preferences
    arrow(d, 560, 1032, 560, 1096, SUB, 2)
    d.text((574, 1046), 'put / flush / get', font=F(16), fill=SUB)

    # 侧边数据流说明
    d.rounded_rectangle((64, 1010, 1536, 1052), radius=10, fill='#FFFFFF', outline='#FFFFFF')
    img.save(os.path.join(DOCS, '系统架构图.png'))
    print('saved arch')


# ------------------------------------------------------------------ 业务流程图
def build_flow():
    W, H = 1500, 2080
    img = Image.new('RGB', (W, H), '#FFFFFF')
    d = ImageDraw.Draw(img)
    d.text((60, 30), '图3.1  造物台核心业务流程图（添加 → 编辑 → 校验 → 保存 → 恢复）', font=F(32, True), fill=INK)
    d.text((60, 80), '矩形=处理步骤　菱形=条件判断　红色=本人实现的重点业务规则', font=F(19), fill=SUB)

    cx = 720

    def node(y, text, h=78, w=560, fill='#F7F2E8', outline=LINE, color=INK, bold=False, font=17):
        box(d, (cx - w / 2, y, cx + w / 2, y + h), fill, outline, radius=16, width=2)
        ctext(d, (cx - w / 2 + 12, y + 4, cx + w / 2 - 12, y + h - 4), text, F(font, bold), color, spacing=5)

    def diamond(y, text, h=112, w=520, fill=AMBER_SOFT, outline=AMBER):
        pts = [(cx, y), (cx + w / 2, y + h / 2), (cx, y + h), (cx - w / 2, y + h / 2)]
        d.polygon(pts, fill=fill)
        d.line(pts + [pts[0]], fill=outline, width=2)
        ctext(d, (cx - w / 2 + 40, y + 10, cx + w / 2 - 40, y + h - 10), text, F(17, True), outline)

    def down(y1, y2, label=None, color=SUB):
        arrow(d, cx, y1, cx, y2, color, 3)
        if label:
            d.text((cx + 10, (y1 + y2) / 2 - 22), label, font=F(16), fill=color)

    def side_box(y, text, x, w=380, h=92, fill=BLUE_SOFT, outline=BLUE, color=INK):
        box(d, (x, y, x + w, y + h), fill, outline, radius=14, width=2)
        ctext(d, (x + 10, y + 4, x + w - 10, y + h - 4), text, F(16), color, spacing=4)

    y = 118
    node(y, '启动应用 aboutToAppear：Preferences.init → load(snapshot_v1)', fill=SAGE_SOFT, outline=SAGE, color=INK)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    diamond(y, '存档存在且 JSON 合法？')
    # 否 -> 右侧
    side_box(y + 6, '否：首次使用 / 损坏 / 版本不符\ndeserializeStore 返回 ok=false\n→ 空白画布 + 横幅提示', 1010, 400)
    arrow(d, cx + 260, y + 56, 1010, y + 56, AMBER, 3)
    d.text((cx + 272, y + 26), '否', font=F(17, True), fill=AMBER)
    # 是 -> 下
    d.text((cx + 12, y + 118), '是', font=F(17, True), fill=SAGE)
    down(y + 112, y + 150)
    y = y + 150
    node(y, '恢复方案库 plans 与草稿 draft（items / baseId / planName）\n横幅「已恢复上次编辑：草稿…」', fill=SAGE_SOFT, outline=SAGE)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    node(y, '选择底图「切换」或直接编辑当前草稿', fill='#F1ECE1', outline=LINE)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    node(y, '点击物件库 → addItem()：按 0.25m 网格由中心向外找空位\n无空位则放中央并提示', w=640, fill=ACCENT_SOFT, outline=ACCENT)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    node(y, '画布 onTouch：hitTest 取最上层物件 → 选中（四角控制点）\n拖动 Move → moveItem() 实时更新；抬起 Up → historyPush 入栈', w=680)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    node(y, '选中操作条：放大/缩小 scaleItem · 左转/右转 rotateItem\n置顶 bringToFront · 删除 removeItem · 撤销/重做 historyUndo/Redo', w=680)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    diamond(y, '操作后是否越界 / 旋转放不下？')
    # 是 -> 右侧提示
    side_box(y - 6, '是：clampItemToMap 钳制回画布内并提示\n「已贴边：左墙」；旋转后仍放不下\n则拒绝并保持原角度', 1010, 400, h=104, fill=ACCENT_SOFT, outline=ACCENT)
    arrow(d, cx + 260, y + 56, 1010, y + 56, ACCENT, 3)
    d.text((cx + 272, y + 26), '是', font=F(17, True), fill=ACCENT)
    d.text((cx + 12, y + 118), '否', font=F(17, True), fill=SAGE)
    down(y + 112, y + 150)
    y = y + 150
    node(y, 'refreshDerived()：findConflicts() 用 Sutherland–Hodgman 裁剪求 OBB 精确重叠面积\n≥0.02㎡ 记为冲突 → 物件红色高亮 + 冲突条 + 徽标计数', w=700, fill=ACCENT_SOFT, outline=ACCENT)
    y1 = y + 86
    down(y1, y1 + 26)
    y = y1 + 26
    diamond(y, '点击「保存」：校验通过？\n（名称 1~18 字 · 非空画布 · ≤20 份）', h=124, w=540)
    side_box(y + 4, '否：拒绝保存并说明原因\n「请先给方案起个名字」/「画布还是空的」/\n「方案库已满（最多 20 份）」', 1010, 400, h=104, fill=ACCENT_SOFT, outline=ACCENT)
    arrow(d, cx + 270, y + 62, 1010, y + 62, ACCENT, 3)
    d.text((cx + 282, y + 30), '否', font=F(17, True), fill=ACCENT)
    d.text((cx + 12, y + 130), '是', font=F(17, True), fill=SAGE)
    down(y + 124, y + 164)
    y = y + 164
    node(y, 'upsertPlan()：新建（revision=1）或更新（revision+1）；「另存」生成命名副本', w=660, fill=SAGE_SOFT, outline=SAGE)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    node(y, 'saveNow() 串行化写入：serializeStore → Preferences.put + flush\n写入期间的新改动在下一轮合并写最新快照', w=660, fill=SAGE_SOFT, outline=SAGE)
    y1 = y + 78
    down(y1, y1 + 26)
    y = y1 + 26
    diamond(y, '结束进程 / 应用退到后台？', fill=SAGE_SOFT, outline=SAGE)
    arrow(d, cx - 250, y + 56, 170, y + 56, SAGE, 3)
    d.text((180, y + 24), '强制结束进程', font=F(17, True), fill=SAGE)
    side_box(y - 8, '下次启动回到流程起点：load 快照\n→ 草稿物件 / 方案库 / 最近写入时间全部恢复', 20, 440, h=112, fill=SAGE_SOFT, outline=SAGE)
    down(y + 112, y + 150)
    y = y + 150
    node(y, '继续编辑（自动保存草稿，无需手动点保存）', w=560, fill='#F1ECE1', outline=LINE)
    img.save(os.path.join(DOCS, '业务流程图.png'))
    print('saved flow')


if __name__ == '__main__':
    build_arch()
    build_flow()
