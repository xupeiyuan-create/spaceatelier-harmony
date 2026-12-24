/**
 * 几何与碰撞测试（Node 环境，加载真实业务源码 SpaceEngine.ts）
 * 运行：cd tests/node && node --test    或仓库根目录 npm test
 */
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  itemCorners, itemAABB, pointInItem, hitTest, overlapArea, findConflicts,
  clipPolygon, polygonArea, boundaryOverflow, isWithinBounds, findBaseMap, OVERLAP_EPS
} from '../../entry/src/main/ets/domain/SpaceEngine.ts';

const DORM = findBaseMap('dorm');

function item(id, kind, x, y, w, h, rotation = 0, z = 1) {
  return { id, kind, name: kind, x, y, w, h, rotation, z };
}

// ------------------------------------------------------------ 正常

test('【正常】轴对齐两个 1×1 方块错位 0.5m，重叠面积应为 0.5㎡', () => {
  const a = item('a', 'desk', 1.0, 1.0, 1.0, 1.0);
  const b = item('b', 'desk', 1.5, 1.0, 1.0, 1.0);
  assert.equal(Number(overlapArea(a, b).toFixed(4)), 0.5);
});

test('【正常】小矩形完全包含于大矩形时，重叠面积等于小矩形面积', () => {
  const big = item('big', 'bed', 2.0, 2.0, 2.0, 1.0);
  const small = item('small', 'chair', 2.2, 2.1, 0.5, 0.5);
  assert.equal(Number(overlapArea(big, small).toFixed(4)), 0.25);
});

test('【正常】两个同心 45° 旋转的 1×1 方块完全重合，面积仍为 1㎡', () => {
  const a = item('a', 'desk', 1.0, 1.0, 1.0, 1.0, 45);
  const b = item('b', 'desk', 1.0, 1.0, 1.0, 1.0, 45);
  assert.equal(Number(overlapArea(a, b).toFixed(4)), 1);
});

test('【正常】旋转 90° 后点命中按旋转后的 OBB 判定', () => {
  // 2.0×0.4 的书桌旋转 90° 后变为竖向 0.4 宽、2.0 高，中心 (3, 2)
  const desk = item('a', 'desk', 3.0, 2.0, 2.0, 0.4, 90);
  assert.equal(pointInItem(desk, 3.0, 2.8), true);   // 沿长边方向 0.8m：命中
  assert.equal(pointInItem(desk, 3.15, 2.0), true);  // 横向 0.15m < 半宽 0.2：命中
  assert.equal(pointInItem(desk, 3.6, 2.0), false);  // 横向 0.6m > 半宽 0.2：未命中
});

test('【正常】命中检测返回最上层（z 最大）的物件', () => {
  const items = [
    item('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
    item('itm_2', 'chair', 1.3, 1.1, 0.5, 0.5, 0, 2)
  ];
  const hit = hitTest(items, 1.25, 1.06);
  assert.ok(hit);
  assert.equal(hit.id, 'itm_2');
});

test('【正常】findConflicts 给出重叠面积、比例与可读标签', () => {
  const items = [
    item('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
    item('itm_2', 'chair', 1.3, 1.1, 0.5, 0.5, 0, 2)
  ];
  const conflicts = findConflicts(items);
  assert.equal(conflicts.length, 1);
  assert.equal(conflicts[0].aId, 'itm_1');
  assert.equal(conflicts[0].bId, 'itm_2');
  assert.equal(conflicts[0].area, 0.23);
  assert.equal(conflicts[0].ratio, 0.9);
  assert.match(conflicts[0].label, /重叠 0\.23 ㎡/);
});

// ------------------------------------------------------------ 边界

test('【边界】边对边紧贴时重叠面积为 0，不产生冲突', () => {
  const a = item('a', 'desk', 0.5, 0.5, 1.0, 1.0);
  const b = item('b', 'desk', 1.5, 0.5, 1.0, 1.0);
  assert.equal(overlapArea(a, b), 0);
  assert.equal(findConflicts([a, b]).length, 0);
});

test('【边界】重叠 0.015㎡ 低于阈值 0.02㎡，不判定为冲突', () => {
  const a = item('a', 'desk', 1.0, 1.0, 1.0, 1.0);
  const b = item('b', 'desk', 1.985, 1.0, 1.0, 1.0);
  assert.ok(Math.abs(overlapArea(a, b) - 0.015) < 1e-3);
  assert.equal(OVERLAP_EPS, 0.02);
  assert.equal(findConflicts([a, b]).length, 0);
});

test('【边界】重叠 0.03㎡ 达到阈值，判定为冲突并给出面积', () => {
  const a = item('a', 'desk', 1.0, 1.0, 1.0, 1.0);
  const b = item('b', 'desk', 1.97, 1.0, 1.0, 1.0);
  const conflicts = findConflicts([a, b]);
  assert.equal(conflicts.length, 1);
  assert.equal(conflicts[0].area, 0.03);
});

test('【边界】45° 斜放长条与方块：按真实多边形裁剪计算，而非包围盒近似', () => {
  // 2.0×0.2 的长条旋转 45° 与 1×1 方块同心：真实重叠约 0.2628㎡，而 AABB 重叠为 0.6056㎡
  const strip = item('strip', 'board', 3.0, 2.0, 2.0, 0.2, 45);
  const square = item('sq', 'table', 3.0, 2.0, 1.0, 1.0, 0);
  const area = overlapArea(strip, square);
  assert.ok(Math.abs(area - 0.2628) < 0.005, 'rotated overlap should be ~0.2628, got ' + area);
  const boxA = itemAABB(strip);
  assert.ok(area < (boxA.maxX - boxA.minX) * (boxA.maxY - boxA.minY) * 0.5);
});

test('【边界】物件恰好贴墙不算越界，越界 0.01m 可被检测', () => {
  const chair = item('a', 'chair', 0.25, 0.25, 0.5, 0.5);
  assert.equal(isWithinBounds(chair, DORM), true);
  assert.equal(boundaryOverflow(chair, DORM).hit, false);
  const pushed = item('a', 'chair', 0.24, 0.25, 0.5, 0.5);
  const info = boundaryOverflow(pushed, DORM);
  assert.equal(info.hit, true);
  assert.deepEqual(info.sides, ['左墙']);
  assert.equal(info.overflow, 0.01);
});

// ------------------------------------------------------------ 异常

test('【异常】相距很远的两个物件重叠面积为 0 且不冲突', () => {
  const a = item('a', 'bed', 1.0, 1.0, 2.0, 0.9);
  const b = item('b', 'wardrobe', 5.0, 3.5, 1.0, 0.6);
  assert.equal(overlapArea(a, b), 0);
  assert.equal(findConflicts([a, b]).length, 0);
});

test('【异常】点击空白区域命中检测返回 null', () => {
  const items = [item('a', 'bed', 1.0, 1.0, 2.0, 0.9)];
  assert.equal(hitTest(items, 5.0, 3.8), null);
  assert.equal(hitTest([], 1.0, 1.0), null);
});

test('【异常】退化多边形（少于 3 个顶点）裁剪返回空数组而不是报错', () => {
  assert.deepEqual(clipPolygon([{ x: 0, y: 0 }], itemCorners(item('a', 'desk', 1, 1, 1, 1))), []);
  assert.deepEqual(clipPolygon(itemCorners(item('a', 'desk', 1, 1, 1, 1)), [{ x: 0, y: 0 }]), []);
  assert.equal(polygonArea([]), 0);
});
