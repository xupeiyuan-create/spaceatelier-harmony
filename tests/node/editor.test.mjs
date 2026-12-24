/**
 * 编辑器操作测试（Node 环境，加载真实业务源码 SpaceEngine.ts）
 * 覆盖：添加 / 移动 / 缩放 / 旋转 / 删除 / 置顶 / 撤销重做 / 边界与异常
 */
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  addItem, moveItem, scaleItem, rotateItem, removeItem, bringToFront,
  createHistory, historyPush, historyUndo, historyRedo,
  findConflicts, isWithinBounds, findBaseMap, cloneItems, MAX_ITEM_SIZE, MIN_ITEM_SIZE
} from '../../entry/src/main/ets/domain/SpaceEngine.ts';

const DORM = findBaseMap('dorm');
const BOOTH = findBaseMap('booth');
const STUDIO = findBaseMap('studio');

function item(id, kind, x, y, w, h, rotation = 0, z = 1) {
  return { id, kind, name: kind === 'desk' ? '书桌' : kind, x, y, w, h, rotation, z };
}

// ------------------------------------------------------------ 正常

test('【正常】空画布添加书桌：自动编号 itm_1、规格正确且位于底图内', () => {
  const res = addItem([], 'desk', DORM);
  assert.equal(res.ok, true);
  assert.equal(res.free, true);
  assert.ok(res.item);
  assert.equal(res.item.id, 'itm_1');
  assert.equal(res.item.w, 1.2);
  assert.equal(res.item.h, 0.6);
  assert.equal(res.item.rotation, 0);
  assert.equal(isWithinBounds(res.item, DORM), true);
  assert.equal(res.items.length, 1);
});

test('【正常】连续添加床、书桌、衣柜、展板：编号递增且自动避开已有物件（零冲突）', () => {
  let items = [];
  const kinds = ['bed', 'desk', 'wardrobe', 'board'];
  for (const k of kinds) {
    const res = addItem(items, k, DORM);
    assert.equal(res.ok, true);
    assert.equal(res.free, true);
    items = res.items;
  }
  assert.deepEqual(items.map((it) => it.id), ['itm_1', 'itm_2', 'itm_3', 'itm_4']);
  assert.equal(findConflicts(items).length, 0);
  for (const it of items) assert.equal(isWithinBounds(it, DORM), true);
});

test('【正常】移动物件更新坐标并返回新对象，原数组不被修改', () => {
  const before = [item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)];
  const snapshot = JSON.stringify(before);
  const res = moveItem(before, 'itm_1', 4.0, 3.0, DORM);
  assert.equal(res.ok, true);
  assert.equal(res.changed, true);
  assert.equal(res.item.x, 4.0);
  assert.equal(res.item.y, 3.0);
  assert.equal(res.message, '');
  assert.equal(JSON.stringify(before), snapshot, '原数组应保持不变（不可变更新）');
});

test('【正常】书桌放大 1.5 倍：1.2×0.6 → 1.8×0.9 且保持宽高比', () => {
  const items = [item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)];
  const res = scaleItem(items, 'itm_1', 1.5, DORM);
  assert.equal(res.ok, true);
  assert.equal(res.item.w, 1.8);
  assert.equal(res.item.h, 0.9);
  assert.equal(Number((res.item.w / res.item.h).toFixed(4)), 2);
  assert.equal(res.message, '');
});

test('【正常】书桌旋转 90°：角度归一化且不越界', () => {
  const items = [item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)];
  const res = rotateItem(items, 'itm_1', 90, DORM);
  assert.equal(res.ok, true);
  assert.equal(res.item.rotation, 90);
  assert.equal(isWithinBounds(res.item, DORM), true);
  // 再逆时针转 100° → 350°
  const res2 = rotateItem(res.items, 'itm_1', -100, DORM);
  assert.equal(res2.item.rotation, 350);
});

test('【正常】删除物件与置顶物件', () => {
  const items = [
    item('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
    item('itm_2', 'chair', 3.0, 3.0, 0.5, 0.5, 0, 2)
  ];
  const top = bringToFront(items, 'itm_1');
  assert.equal(top.ok, true);
  assert.equal(top.item.z, 3);
  assert.match(top.message, /置顶/);
  const removed = removeItem(items, 'itm_1');
  assert.equal(removed.ok, true);
  assert.equal(removed.items.length, 1);
  assert.equal(removed.items[0].id, 'itm_2');
  assert.match(removed.message, /已删除「书桌」/);
});

test('【正常】多步撤销与重做：位置按 1 → 2 → 3 → 2 → 1 正确回放', () => {
  const h = createHistory(40);
  let items = [item('itm_1', 'desk', 1.0, 2.1, 1.2, 0.6)];
  historyPush(h, items);
  items = moveItem(items, 'itm_1', 2.0, 2.1, DORM).items;
  historyPush(h, items);
  items = moveItem(items, 'itm_1', 3.0, 2.1, DORM).items;

  items = historyUndo(h, items);
  assert.equal(items[0].x, 2.0);
  items = historyUndo(h, items);
  assert.equal(items[0].x, 1.0);
  assert.equal(historyUndo(h, items), null, '撤销栈为空时返回 null');
  items = historyRedo(h, items);
  assert.equal(items[0].x, 2.0);
  items = historyRedo(h, items);
  assert.equal(items[0].x, 3.0);
  assert.equal(historyRedo(h, items), null, '重做栈为空时返回 null');
});

// ------------------------------------------------------------ 边界

test('【边界】拖向四面墙都会被钳制在底图内，并给出对应贴边提示', () => {
  const base = [item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)];
  const left = moveItem(base, 'itm_1', -5, 2.1, DORM);
  assert.equal(left.item.x, 0.6);
  assert.equal(left.message, '书桌 已贴边：左墙');
  const right = moveItem(base, 'itm_1', 99, 2.1, DORM);
  assert.equal(right.item.x, 5.4);
  assert.equal(right.message, '书桌 已贴边：右墙');
  const top = moveItem(base, 'itm_1', 3.0, -9, DORM);
  assert.equal(top.item.y, 0.3);
  assert.equal(top.message, '书桌 已贴边：上墙');
  const bottom = moveItem(base, 'itm_1', 3.0, 99, DORM);
  assert.equal(bottom.item.y, 3.9);
  assert.equal(bottom.message, '书桌 已贴边：下墙');
});

test('【边界】已贴墙的物件放大时受画布边界限制，保持原尺寸并提示原因', () => {
  const items = [item('itm_1', 'desk', 0.6, 2.1, 1.2, 0.6)];
  const res = scaleItem(items, 'itm_1', 2, DORM);
  assert.equal(res.ok, false);
  assert.equal(res.changed, false);
  assert.equal(res.item.w, 1.2);
  assert.equal(res.message, '已贴近画布边界，无法继续放大');
});

test('【边界】放大到上限被限制为 4.0m，缩小到下限被限制为最短边 0.3m', () => {
  assert.equal(MAX_ITEM_SIZE, 4.0);
  assert.equal(MIN_ITEM_SIZE, 0.3);
  const big = scaleItem([item('itm_1', 'desk', 4.0, 2.5, 1.2, 0.6)], 'itm_1', 10, STUDIO);
  assert.equal(big.ok, true);
  assert.equal(big.item.w, 4.0);
  assert.equal(big.item.h, 2.0);
  assert.equal(big.message, '已达最大尺寸 4.0 m');
  const small = scaleItem([item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)], 'itm_1', 0.01, DORM);
  assert.equal(small.ok, true);
  assert.equal(small.item.w, 0.6);
  assert.equal(small.item.h, 0.3);
  assert.equal(small.message, '已缩至最小尺寸 0.3 m');
});

test('【边界】角落的座椅旋转 45° 越界后会自动平移回画布内', () => {
  const items = [item('itm_1', 'chair', 0.25, 0.25, 0.5, 0.5)];
  const res = rotateItem(items, 'itm_1', 45, DORM);
  assert.equal(res.ok, true);
  assert.equal(res.item.rotation, 45);
  assert.equal(res.item.x, 0.36);
  assert.equal(res.item.y, 0.36);
  assert.match(res.message, /旋转后已自动贴边/);
  assert.equal(isWithinBounds(res.item, DORM), true);
});

test('【边界】旋转 180° 与 -180° 结果一致，角度始终落在 0~359', () => {
  const items = [item('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6)];
  const r1 = rotateItem(items, 'itm_1', 180, DORM);
  const r2 = rotateItem(items, 'itm_1', -180, DORM);
  assert.equal(r1.item.rotation, 180);
  assert.equal(r2.item.rotation, 180);
  const r3 = rotateItem(items, 'itm_1', 720, DORM);
  assert.equal(r3.item.rotation, 0);
  assert.equal(r3.changed, false);
});

test('【边界】撤销栈超过上限时丢弃最早记录（只保留最近 2 步）', () => {
  const h = createHistory(2);
  const s0 = [item('itm_1', 'desk', 1, 1, 1.2, 0.6)];
  historyPush(h, s0);
  historyPush(h, s0);
  historyPush(h, s0);
  assert.equal(h.past.length, 2);
  assert.ok(historyUndo(h, s0));
  assert.ok(historyUndo(h, s0));
  assert.equal(historyUndo(h, s0), null);
});

// ------------------------------------------------------------ 异常

test('【异常】添加未知类型物件被拒绝，画布保持不变', () => {
  const res = addItem([item('itm_1', 'desk', 3, 2.1, 1.2, 0.6)], 'ufo', DORM);
  assert.equal(res.ok, false);
  assert.equal(res.items.length, 1);
  assert.equal(res.message, '未知的物件类型：ufo');
});

test('【异常】操作不存在的物件编号返回失败而不是抛异常', () => {
  const items = [item('itm_1', 'desk', 3, 2.1, 1.2, 0.6)];
  assert.equal(moveItem(items, 'itm_999', 1, 1, DORM).message, '未找到要移动的物件');
  assert.equal(scaleItem(items, 'itm_999', 1.2, DORM).message, '未找到要缩放的物件');
  assert.equal(rotateItem(items, 'itm_999', 90, DORM).message, '未找到要旋转的物件');
  assert.equal(removeItem(items, 'itm_999').message, '未找到要删除的物件');
  assert.equal(bringToFront(items, 'itm_999').message, '未找到该物件');
});

test('【异常】非法数值输入（NaN 坐标 / 0 倍缩放 / NaN 角度）被拦截', () => {
  const items = [item('itm_1', 'desk', 3, 2.1, 1.2, 0.6)];
  const move = moveItem(items, 'itm_1', Number.NaN, 2, DORM);
  assert.equal(move.ok, false);
  assert.equal(move.message, '位置数据无效，已忽略本次移动');
  assert.equal(scaleItem(items, 'itm_1', 0, DORM).message, '缩放倍数必须大于 0');
  assert.equal(scaleItem(items, 'itm_1', -2, DORM).message, '缩放倍数必须大于 0');
  assert.equal(rotateItem(items, 'itm_1', Number.NaN, DORM).message, '旋转角度无效');
});

test('【异常】3.8m 展板在 4×3m 展位旋转 90° 超出画布：拒绝旋转并保持原角度', () => {
  const items = [item('itm_1', 'board', 2.0, 1.5, 3.8, 0.2, 0, 1)];
  const res = rotateItem(items, 'itm_1', 90, BOOTH);
  assert.equal(res.ok, false);
  assert.equal(res.changed, false);
  assert.equal(res.item.rotation, 0);
  assert.equal(res.message, '旋转到 90° 后超出画布，已保持原角度');
});

test('【异常】已在最上层的物件再次置顶返回提示且不改变层级', () => {
  const items = [
    item('itm_1', 'desk', 1, 1, 1.2, 0.6, 0, 1),
    item('itm_2', 'chair', 3, 3, 0.5, 0.5, 0, 2)
  ];
  const res = bringToFront(items, 'itm_2');
  assert.equal(res.ok, false);
  assert.equal(res.message, '「chair」已经在最上层');
  assert.deepEqual(cloneItems(items).map((it) => it.z), [1, 2]);
});
