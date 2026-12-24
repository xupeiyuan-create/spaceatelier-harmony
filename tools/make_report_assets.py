# -*- coding: utf-8 -*-
"""用原生截图拼装报告配图：图6.1 运行效果、图6.2 数据恢复对比。

用法：python tools/make_report_assets.py
输出：docs/运行效果拼接图.png、docs/数据恢复对比图.png
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, 'screenshots')
DOCS = os.path.join(ROOT, 'docs')

TITLE = '#1A1A1A'
SUB = '#5F6670'
BORDER = '#DDD8CE'


def F(size, bold=False):
    for p in (['C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/msyh.ttc'] if bold
              else ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf']):
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=0)
    return ImageFont.load_default()


def ctext(d, xy, text, f, color):
    x1, y1, x2, y2 = xy
    bb = d.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((x1 + (x2 - x1 - tw) / 2 - bb[0], y1 + (y2 - y1 - th) / 2 - bb[1]), text, font=f, fill=color)


def compose(items, title, footer, out_name, cw=290, gap=22):
    ch = int(2720 * cw / 1260)
    top = 64
    W = 44 + cw * len(items) + gap * (len(items) - 1) + 44
    H = top + ch + 78
    img = Image.new('RGB', (W, H), '#FFFFFF')
    d = ImageDraw.Draw(img)
    ft = F(23, True)
    fc = F(13.5)
    d.text((44, 20), title, font=ft, fill=TITLE)
    x = 44
    for name, cap in items:
        im = Image.open(os.path.join(SHOTS, name)).convert('RGB').resize((cw, ch), Image.LANCZOS)
        img.paste(im, (x, top))
        d.rectangle([x, top, x + cw - 1, top + ch - 1], outline=BORDER, width=1)
        ctext(d, (x - 26, top + ch + 8, x + cw + 26, top + ch + 40), cap, fc, SUB)
        x += cw + gap
    d.text((44, H - 34), footer, font=fc, fill=SUB)
    path = os.path.join(DOCS, out_name)
    img.save(path)
    print('saved', path)


if __name__ == '__main__':
    compose([
        ('04-conflict.jpeg', '① 拖拽制造重叠：冲突 2 处 + 红色高亮'),
        ('05-boundary.jpeg', '② 拖出左墙：钳制并提示「已贴边：左墙」'),
        ('12-library.jpeg', '③ 方案库：4 份方案缩略预览与修订号'),
        ('18-selftest.jpeg', '④ 自检实验室：21/21 断言通过'),
    ], '图6.1  应用运行效果（Huawei_Phone 模拟器实拍，1260×2720 原生截图）',
        '设备：Huawei_Phone 模拟器（HarmonyOS 5.0.5 / API 17）；截图由 hdc snapshot_display 采集，操作由 scripts/demo.py 经 uitest 真实触发。',
        '运行效果拼接图.png')

    compose([
        ('19-before-restart.jpeg', '结束进程前：草稿 6 个物件，自动保存中'),
        ('20-restored.jpeg', '强杀重启后：已恢复草稿 6 个物件 + 方案库 3 份'),
    ], '图6.2  数据恢复与集成结果（aa force-stop 强杀进程前后对比）',
        '持久化：Preferences / space_atelier_store / snapshot_v1 单份 JSON 快照；重启由 deserializeStore 净化后回填，横幅显示恢复摘要与保存时间。',
        '数据恢复对比图.png', cw=330, gap=44)
