# -*- coding: utf-8 -*-
"""空间造物局 —— 演示录屏脚本

模拟器镜像不含系统录屏应用，`screenrecord` 也不可用（官方录屏链路仅支持真机）。
本脚本采用「设备端连续截帧 + 主机端 ffmpeg 合成」：
  1. 在模拟器内后台循环执行 `snapshot_display -w 540 -h 1166` 采集 JPEG 序列帧；
  2. 同时由 `uitest uiInput` 真实点击/滑动驱动应用完成一条完整验收流程；
  3. 结束后停止截帧、回传帧序列，按「帧数 ÷ 实际耗时」反算帧率，用 libx264 编码为 mp4。

运行：python scripts/record.py
输出：recordings/demo-recording.mp4、docs/录屏日志.md
"""
import math
import os
import re
import shutil
import sys
import tarfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui

PROJ = ui.PROJ
TMP = ui.TMP
REC_DIR = os.path.join(TMP, 'frames')
OUT_DIR = os.path.join(PROJ, 'recordings')
OUT_MP4 = os.path.join(OUT_DIR, 'demo-recording.mp4')
LOGS = []


def note(msg):
    LOGS.append(msg)
    print('[rec] ' + msg, flush=True)


def canvas_px(tree, map_w, mx, my):
    for n in ui.nodes(tree):
        if n['type'] == 'Canvas':
            l, t, r, b = n['b']
            s = (r - l) / map_w
            return l + mx * s, t + my * s
    raise RuntimeError('未找到 Canvas')


def click_text(tree, text, index=0, wait=1.0, exact=True):
    n = ui.find(tree, text, exact=exact, index=index)
    ui.click(*ui.center(n), wait=wait)


def drag(tree, map_w, a, b, wait=1.4):
    x1, y1 = canvas_px(tree, map_w, a[0], a[1])
    x2, y2 = canvas_px(tree, map_w, b[0], b[1])
    ui.swipe(x1, y1, x2, y2, velocity=300, wait=wait)


def expect(tree, sub):
    for s in ui.texts(tree):
        if sub in s:
            return s
    raise AssertionError('录屏流程断言失败，未找到 %r，当前=%r' % (sub, ui.texts(tree)[:12]))


def start_frames():
    ui.shell('rm -rf /data/local/tmp/frames /data/local/tmp/stop')
    ui.shell('mkdir -p /data/local/tmp/frames')
    cmd = ("nohup sh -c 'i=0; while [ ! -f /data/local/tmp/stop ]; do i=$((i+1)); "
           "snapshot_display -f /data/local/tmp/frames/$i.jpeg -w 540 -h 1166 >/dev/null 2>&1; done' "
           ">/dev/null 2>&1 &")
    ui.shell(cmd)


def stop_frames():
    ui.shell('touch /data/local/tmp/stop')
    time.sleep(2.0)
    ui.shell('cd /data/local/tmp && rm -f frames.tgz && tar czf frames.tgz frames')
    tgz = os.path.join(TMP, 'frames.tgz')
    if os.path.exists(tgz):
        os.remove(tgz)
    ui.hdc(['file', 'recv', '/data/local/tmp/frames.tgz', 'frames.tgz'], cwd=TMP, timeout=120)
    if os.path.exists(REC_DIR):
        shutil.rmtree(REC_DIR, ignore_errors=True)
    with tarfile.open(tgz, 'r:gz') as tf:
        tf.extractall(TMP)
    nums = []
    for f in os.listdir(REC_DIR):
        m = re.match(r'^(\d+)\.jpeg$', f)
        if m:
            nums.append(int(m.group(1)))
    nums.sort()
    return nums


def main():
    # ---- 全新安装并冷启动，保证录屏起点是「首次使用」状态
    ui.fresh_install()
    ui.app_start()
    time.sleep(2.5)
    t = ui.dump()
    expect(t, '首次使用')
    t0 = time.time()
    start_frames()
    time.sleep(2.5)
    note('00 冷启动：横幅「首次使用：已准备空白画布（宿舍四人间）」，状态「尚未保存」')

    # ---- 1 添加 4 件物件（自动寻空位）
    for name in ['单人床', '书桌', '衣柜', '绿植']:
        t = ui.dump()
        click_text(t, name, wait=1.4)
    expect(ui.dump(), '已添加「绿植」')
    time.sleep(1.6)
    note('01 点击物件库 单人床/书桌/衣柜/绿植 → 自动寻空位添加到画布，无冲突')

    # ---- 2 拖绿植压书桌 → 重叠告警
    t = ui.dump()
    drag(t, 6.0, (2.23, 1.48), (3.1, 1.3), wait=1.4)
    expect(ui.dump(), '重叠')
    time.sleep(2.4)
    note('02 拖动绿植压到书桌上 → 冲突徽标 + 红色高亮 + 冲突条「书桌 与 绿植 重叠 0.20 ㎡」')

    # ---- 3 拖绿植离开 → 冲突解除
    t = ui.dump()
    drag(t, 6.0, (3.1, 1.3), (5.55, 3.85), wait=1.4)
    expect(ui.dump(), '无冲突')
    time.sleep(1.8)
    note('03 把绿植拖到右下角 → 冲突归零「无冲突」「布局整洁」')

    # ---- 4 选中书桌：放大、旋转
    t = ui.dump()
    x, y = canvas_px(t, 6.0, 3.1, 1.3)
    ui.click(x, y, wait=1.4)
    expect(ui.dump(), '已选「书桌」')
    t = ui.dump()
    click_text(t, '放大', wait=1.0)
    click_text(ui.dump(), '放大', wait=1.2)
    click_text(ui.dump(), '右转', wait=1.0)
    click_text(ui.dump(), '右转', wait=1.0)
    click_text(ui.dump(), '左转', wait=1.6)
    expect(ui.dump(), '15°')
    note('04 点选书桌 → 放大 ×2（1.68×0.84m）→ 右转 ×2 → 左转 ×1（15°），选中角点控制柄高亮')

    # ---- 5 拖书桌出左墙 → 贴边反馈，再撤销
    t = ui.dump()
    rad = math.radians(15)
    sx, sy = 3.1 + 0.5 * math.cos(rad), 1.3 + 0.5 * math.sin(rad)
    drag(t, 6.0, (sx, sy), (-0.3, sy), wait=1.6)
    expect(ui.dump(), '已贴边：左墙')
    time.sleep(2.4)
    note('05 把书桌向左拖出画布 → 自动钳制在左墙，状态行黄色提示「书桌 已贴边：左墙，已停在 (0.93, 1.30)」')
    click_text(ui.dump(), '撤销', wait=1.8)
    expect(ui.dump(), '已撤销一步')
    note('06 点「撤销」→ 书桌回到原位')

    # ---- 6 移开单人床解除放大带来的轻微重叠
    t = ui.dump()
    drag(t, 6.0, (3.0, 2.3), (1.3, 2.3), wait=1.6)
    expect(ui.dump(), '无冲突')
    time.sleep(1.6)
    note('07 把单人床左移 → 布局重新无重叠（绿色「布局整洁」）')

    # ---- 7 保存第 1 份方案
    click_text(ui.dump(), '保存', wait=1.8)
    expect(ui.dump(), '方案库共 1 份')
    time.sleep(1.8)
    note('08 点「保存」→ 已保存为新方案「宿舍四人间方案」，方案库共 1 份')

    # ---- 8 切换底图：社团展位
    click_text(ui.dump(), '切换 ▾', wait=1.4)
    expect(ui.dump(), '选择空间底图')
    time.sleep(1.6)
    click_text(ui.dump(), '社团展位', wait=1.8)
    expect(ui.dump(), '已切换到「社团展位」')
    for name in ['展板', '展示台', '音箱']:
        click_text(ui.dump(), name, wait=1.3)
    time.sleep(1.2)
    t = ui.dump()
    drag(t, 4.0, (2.0, 1.05), (1.0, 2.35), wait=1.6)
    expect(ui.dump(), '无冲突')
    click_text(ui.dump(), '保存', wait=1.8)
    expect(ui.dump(), '方案库共 2 份')
    time.sleep(1.8)
    note('09 底图面板切换「社团展位」→ 添加 展板/展示台/音箱 → 拖动展示台 → 保存「社团展位方案」（2/20）')

    # ---- 9 切换底图：活动教室
    click_text(ui.dump(), '切换 ▾', wait=1.4)
    click_text(ui.dump(), '活动教室', wait=1.8)
    expect(ui.dump(), '已切换到「活动教室」')
    for name in ['书桌', '座椅', '绿植']:
        click_text(ui.dump(), name, wait=1.3)
    click_text(ui.dump(), '保存', wait=1.8)
    expect(ui.dump(), '方案库共 3 份')
    time.sleep(2.0)
    note('10 切换「活动教室」→ 添加 书桌/座椅/绿植 → 保存「活动教室方案」（3/20）')

    # ---- 10 方案库预览 + 打开继续编辑
    click_text(ui.dump(), '方案库', wait=1.6)
    expect(ui.dump(), '3 / 20 份')
    time.sleep(2.4)
    ui.swipe(630, 2150, 630, 1150, velocity=500, wait=2.0)
    ui.swipe(630, 1150, 630, 2150, velocity=700, wait=1.4)
    t = ui.dump()
    click_text(t, '打开', index=0, wait=2.2)
    expect(ui.dump(), '已打开「宿舍四人间方案」')
    time.sleep(2.4)
    note('11 方案库展示 3 份方案缩略预览 → 点第 1 份「打开」→ 自动回到造物台继续编辑')

    # ---- 11 自检 21 条
    click_text(ui.dump(), '自检', wait=1.4)
    click_text(ui.dump(), '运行自检', exact=False, wait=2.6)
    expect(ui.dump(), '21 / 21')
    time.sleep(2.2)
    ui.swipe(630, 2050, 630, 1250, velocity=500, wait=2.2)
    ui.swipe(630, 1250, 630, 2050, velocity=700, wait=1.2)
    time.sleep(1.0)
    note('12 自检实验室 → 运行 21 条断言：21/21 通过，正常 7 / 边界 7 / 异常 7，耗时约 3ms')

    # ---- 12 回到造物台追加物件（未保存改动）→ 强杀进程 → 重启恢复
    click_text(ui.dump(), '造物台', wait=1.6)
    click_text(ui.dump(), '座椅', wait=1.6)
    expect(ui.dump(), '已添加「座椅」')
    time.sleep(2.4)
    note('13 回到造物台追加「座椅」（未点保存，自动写入草稿）')
    ui.shell('aa force-stop ' + ui.BUNDLE)
    time.sleep(1.6)
    ui.app_start(cold=False)
    time.sleep(2.6)
    t = ui.dump()
    expect(t, '已恢复上次编辑')
    time.sleep(2.8)
    note('14 强杀进程后重启 → 横幅「已恢复上次编辑：草稿「宿舍四人间方案」5 个物件，方案库 3 份」')
    click_text(ui.dump(), '方案库', wait=1.6)
    expect(ui.dump(), '3 / 20 份')
    time.sleep(2.6)
    t1 = time.time()
    note('15 方案库 3 份方案完整保留，录屏结束')

    # ---- 停止截帧并合成
    frames = stop_frames()
    n = len(frames)
    elapsed = t1 - t0
    fps = n / elapsed if elapsed > 0 else 15
    os.makedirs(OUT_DIR, exist_ok=True)
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    pattern = os.path.join(REC_DIR, '%d.jpeg')
    cmd = [ffmpeg, '-y', '-framerate', '%.3f' % fps, '-start_number', str(frames[0]),
           '-i', pattern, '-c:v', 'libx264', '-preset', 'medium', '-crf', '25',
           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT_MP4]
    import subprocess
    p = subprocess.run(cmd, capture_output=True, text=True, errors='replace')
    if p.returncode != 0:
        print(p.stderr[-1500:])
        raise RuntimeError('ffmpeg 编码失败')
    size_mb = os.path.getsize(OUT_MP4) / 1024 / 1024
    info = dict(frames=n, elapsed=elapsed, fps=fps, size=size_mb, first=frames[0], last=frames[-1])
    note('合成完成：%d 帧 / 实际耗时 %.1fs / 帧率 %.2f fps / %.2f MB → recordings/demo-recording.mp4' % (n, elapsed, fps, size_mb))

    # ---- 写录屏日志
    with open(os.path.join(PROJ, 'docs', '录屏日志.md'), 'w', encoding='utf-8') as f:
        f.write('# 空间造物局 —— 演示录屏采集日志\n\n')
        f.write('- 采集时间：%s\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
        f.write('- 设备：Huawei_Phone 模拟器（HarmonyOS 5.0.5 / API 17，1260×2720）\n')
        f.write('- 方式：设备端 `snapshot_display -w 540 -h 1166` 连续截帧（%d 帧，首帧 %d、末帧 %d），主机端 ffmpeg libx264 按「帧数 ÷ 实际耗时」反算帧率 %.2f fps 合成\n' % (n, frames[0], frames[-1], fps))
        f.write('- 成片：`recordings/demo-recording.mp4`，%.1f 秒，%.2f MB，H.264 / yuv420p / 540×1166\n' % (elapsed, size_mb))
        f.write('- 说明：模拟器镜像不含系统录屏应用，`screenrecord` 不可用，官方录屏链路仅支持真机；本视频为真实运行画面的连续截帧合成，所有操作均由 `uitest uiInput` 真实触发。\n\n')
        f.write('## 分镜记录\n\n')
        for x in LOGS:
            f.write('- %s\n' % x)
    print('DONE', info)


if __name__ == '__main__':
    main()
