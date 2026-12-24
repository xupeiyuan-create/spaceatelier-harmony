# -*- coding: utf-8 -*-
"""空间造物局 —— 模拟器 UI 自动化驱动（hdc + uitest）

用于：
1. 按控件树文本定位并点击/滑动/输入，完成真实操作流程；
2. 通过 snapshot_display 采集 1260×2720 原生截图；
3. 记录每一步操作与界面反馈，产出运行日志。

用法：python scripts/ui.py <command>
"""
import json
import os
import re
import subprocess
import sys
import time

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(PROJ, '.tmp')
HDC = r'C:\Program Files\Huawei\DevEco Studio\sdk\default\openharmony\toolchains\hdc.exe'
BUNDLE = 'com.xupeiyuan.spaceatelier'
SHOTS = os.path.join(PROJ, 'screenshots')
os.makedirs(TMP, exist_ok=True)
os.makedirs(SHOTS, exist_ok=True)


def hdc(args, timeout=30, cwd=None):
    p = subprocess.run([HDC] + args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=timeout, cwd=cwd)
    return p.stdout + p.stderr


def shell(cmd, timeout=30):
    return hdc(['shell', cmd], timeout)


def app_start(cold=True):
    if cold:
        shell('aa force-stop ' + BUNDLE)
        time.sleep(1)
    out = shell('aa start -a EntryAbility -b ' + BUNDLE)
    time.sleep(6)
    return out


def install(hap=None):
    hap = hap or os.path.join(PROJ, 'entry', 'build', 'default', 'outputs', 'default', 'entry-default-unsigned.hap')
    return hdc(['install', '-r', hap], timeout=90)


def fresh_install(hap=None):
    shell('aa force-stop ' + BUNDLE)
    shell('bm uninstall -n ' + BUNDLE)
    time.sleep(2)
    return install(hap)


def dump(file_name='layout.json'):
    shell('uitest dumpLayout -p /data/local/tmp/layout.json')
    local = os.path.join(TMP, file_name)
    hdc(['file', 'recv', '/data/local/tmp/layout.json', file_name], cwd=TMP)
    with open(local, encoding='utf-8') as f:
        return json.load(f)


def parse_bounds(b):
    m = re.findall(r'\[(-?\d+),(-?\d+)\]', b)
    if len(m) < 2:
        return None
    return (int(m[0][0]), int(m[0][1]), int(m[1][0]), int(m[1][1]))


def iter_nodes(node):
    if not isinstance(node, dict):
        return
    yield node
    for c in node.get('children', []):
        if isinstance(c, dict):
            yield from iter_nodes(c)


def nodes(tree):
    out = []
    for n in iter_nodes(tree):
        a = n.get('attributes', {})
        if not isinstance(a, dict):
            continue
        b = parse_bounds(a.get('bounds', ''))
        if not b:
            continue
        out.append({
            'type': a.get('type', ''),
            'text': a.get('text', ''),
            'b': b,
            'clickable': str(a.get('clickable', '')).lower() == 'true',
        })
    return out


def find(tree, text, exact=True, index=0):
    hit = []
    for n in nodes(tree):
        t = n['text']
        if (exact and t == text) or (not exact and text in t):
            hit.append(n)
    if not hit:
        raise RuntimeError('未找到控件文本: %r' % text)
    return hit[min(index, len(hit) - 1)]


def center(n):
    l, t, r, b = n['b']
    return (l + r) // 2, (t + b) // 2


def click(x, y, wait=1.0):
    shell('uitest uiInput click %d %d' % (int(x), int(y)))
    time.sleep(wait)


def click_text(tree, text, exact=True, index=0, wait=1.0):
    n = find(tree, text, exact, index)
    click(*center(n), wait=wait)
    return n


def swipe(x1, y1, x2, y2, velocity=800, wait=1.0):
    shell('uitest uiInput swipe %d %d %d %d %d' % (int(x1), int(y1), int(x2), int(y2), velocity))
    time.sleep(wait)


def input_text(x, y, text, wait=1.0):
    shell('uitest uiInput inputText %d %d %s' % (int(x), int(y), text))
    time.sleep(wait)


def back(wait=1.0):
    shell('uitest uiInput keyEvent Back')
    time.sleep(wait)


def snap(name, sub='screenshots'):
    remote = '/data/local/tmp/%s.jpeg' % name
    shell('snapshot_display -f ' + remote)
    dest_dir = SHOTS if sub == 'screenshots' else os.path.join(PROJ, sub)
    os.makedirs(dest_dir, exist_ok=True)
    local = os.path.join(dest_dir, name + '.jpeg')
    hdc(['file', 'recv', remote, name + '.jpeg'], cwd=dest_dir)
    return local


def find_dialog_button(tree, text):
    """在 AlertDialog 子树内查找按钮文本，避免与页面卡片上的同名按钮混淆。"""
    def walk(node):
        if not isinstance(node, dict):
            return None
        a = node.get('attributes', {})
        if isinstance(a, dict) and a.get('type') == 'AlertDialog':
            for x in iter_nodes(node):
                ax = x.get('attributes', {})
                if isinstance(ax, dict) and ax.get('text') == text:
                    b = parse_bounds(ax.get('bounds', ''))
                    if b:
                        return {'type': 'Text', 'text': text, 'b': b, 'clickable': True}
            return None
        for c in node.get('children', []):
            r = walk(c)
            if r:
                return r
        return None
    r = walk(tree)
    if not r:
        raise RuntimeError('AlertDialog 内未找到按钮: %r' % text)
    return r


def texts(tree):
    return [n['text'] for n in nodes(tree) if n['text'].strip()]


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'smoke'
    if cmd == 'smoke':
        app_start()
        t = dump()
        for s in texts(t):
            print(s)
