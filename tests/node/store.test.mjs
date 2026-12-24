/**
 * 方案管理与存档编解码测试（Node 环境，加载真实业务源码 SpaceEngine.ts）
 * 覆盖：方案命名校验、新建/更新/删除/打开、序列化往返、脏数据净化、版本与损坏存档
 */
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  validatePlanName, upsertPlan, deletePlan, openPlan, suggestPlanName,
  serializeStore, deserializeStore, emptyDraft, defaultSnapshot,
  findBaseMap, MAX_PLANS, PLAN_NAME_MAX, STORE_VERSION
} from '../../entry/src/main/ets/domain/SpaceEngine.ts';

const DORM = findBaseMap('dorm');

function item(id, kind, x, y, w, h, rotation = 0, z = 1) {
  return { id, kind, name: '书桌', x, y, w, h, rotation, z };
}

function draft(name, items, planId = '', baseId = 'dorm') {
  return { planId, planName: name, baseId, items, dirty: true };
}

const CHAIR = () => item('itm_1', 'chair', 1.0, 1.0, 0.5, 0.5);

// ------------------------------------------------------------ 正常

test('【正常】方案名称去除首尾空格后通过校验', () => {
  const v = validatePlanName('  宿舍改造方案  ');
  assert.equal(v.ok, true);
  assert.equal(v.message, '宿舍改造方案');
});

test('【正常】新建方案：生成 plan_<时间戳> 编号，版本号 1，不修改原 plans 数组', () => {
  const plans = [];
  const d = draft('宿舍方案', [CHAIR()]);
  const res = upsertPlan(plans, d, 1000);
  assert.equal(res.ok, true);
  assert.equal(res.created, true);
  assert.equal(res.plan.id, 'plan_1000');
  assert.equal(res.plan.revision, 1);
  assert.equal(res.plan.createdAt, 1000);
  assert.equal(res.plan.updatedAt, 1000);
  assert.equal(res.plan.baseId, 'dorm');
  assert.equal(res.plans.length, 1);
  assert.equal(plans.length, 0, '输入数组不可变');
  assert.equal(d.planId, '', 'upsertPlan 不直接改动草稿');
});

test('【正常】再次保存同一方案：覆盖更新、revision+1、createdAt 不变', () => {
  const first = upsertPlan([], draft('宿舍方案', [CHAIR()]), 1000);
  const d2 = draft('宿舍方案·改', [CHAIR(), item('itm_2', 'desk', 3.0, 2.1, 1.2, 0.6)], first.plan.id);
  const second = upsertPlan(first.plans, d2, 2000);
  assert.equal(second.ok, true);
  assert.equal(second.created, false);
  assert.equal(second.plans.length, 1);
  assert.equal(second.plan.id, 'plan_1000');
  assert.equal(second.plan.name, '宿舍方案·改');
  assert.equal(second.plan.revision, 2);
  assert.equal(second.plan.createdAt, 1000);
  assert.equal(second.plan.updatedAt, 2000);
  assert.equal(second.plan.items.length, 2);
});

test('【正常】打开方案继续编辑：草稿是深拷贝，修改草稿不影响库中方案', () => {
  const created = upsertPlan([], draft('宿舍方案', [CHAIR()]), 1000);
  const d = openPlan(created.plan);
  assert.equal(d.planId, 'plan_1000');
  assert.equal(d.planName, '宿舍方案');
  assert.equal(d.dirty, false);
  assert.equal(d.items.length, 1);
  d.items[0].x = 99;
  d.items[0].name = '被改坏';
  assert.equal(created.plan.items[0].x, 1.0);
  assert.equal(created.plan.items[0].name, '书桌');
});

test('【正常】删除当前草稿对应的方案：草稿转为未保存（planId 清空、物件保留）', () => {
  const created = upsertPlan([], draft('宿舍方案', [CHAIR()]), 1000);
  const d = openPlan(created.plan);
  const res = deletePlan(created.plans, 'plan_1000', d);
  assert.equal(res.deleted, true);
  assert.equal(res.plans.length, 0);
  assert.equal(res.draft.planId, '');
  assert.equal(res.draft.dirty, true);
  assert.equal(res.draft.items.length, 1);
  assert.match(res.message, /已删除方案「宿舍方案」/);
});

test('【正常】存档序列化与反序列化往返一致', () => {
  const created = upsertPlan([], draft('展位方案', [CHAIR()], '', 'booth'), 1000);
  const snapshot = {
    version: STORE_VERSION,
    plans: created.plans,
    draft: draft('草稿中的展位', [CHAIR(), item('itm_2', 'plant', 0.5, 0.5, 0.45, 0.45)], 'plan_1000', 'booth'),
    savedAt: 1234567890
  };
  const text = serializeStore(snapshot);
  const decoded = deserializeStore(text);
  assert.equal(decoded.ok, true);
  assert.equal(decoded.error, '');
  assert.equal(decoded.snapshot.savedAt, 1234567890);
  assert.equal(decoded.snapshot.plans.length, 1);
  assert.equal(decoded.snapshot.plans[0].name, '展位方案');
  assert.equal(decoded.snapshot.plans[0].baseId, 'booth');
  assert.equal(decoded.snapshot.plans[0].items.length, 1);
  assert.equal(decoded.snapshot.draft.planName, '草稿中的展位');
  assert.equal(decoded.snapshot.draft.items.length, 2);
  assert.equal(decoded.snapshot.draft.dirty, true);
});

test('【正常】建议方案名会避开已用名称', () => {
  assert.equal(suggestPlanName(DORM, []), '宿舍四人间方案');
  const existing = [{ id: 'p1', name: '宿舍四人间方案', baseId: 'dorm', items: [], createdAt: 0, updatedAt: 0, revision: 1 }];
  assert.equal(suggestPlanName(DORM, existing), '宿舍四人间方案2');
});

// ------------------------------------------------------------ 边界

test('【边界】方案名 18 字通过、19 字被拒绝', () => {
  assert.equal(PLAN_NAME_MAX, 18);
  assert.equal(validatePlanName('一二三四五六七八九十一二三四五六七八').ok, true);
  const v = validatePlanName('一二三四五六七八九十一二三四五六七八九');
  assert.equal(v.ok, false);
  assert.equal(v.message, '方案名称不能超过 18 个字');
});

test('【边界】空名称或纯空格不能保存，提示先命名', () => {
  assert.equal(validatePlanName('').message, '请先给方案起个名字');
  assert.equal(validatePlanName('    ').message, '请先给方案起个名字');
  const res = upsertPlan([], draft('   ', [CHAIR()]), 1000);
  assert.equal(res.ok, false);
  assert.equal(res.error, '请先给方案起个名字');
});

test('【边界】方案库已有 20 份时：新增被拒，但更新已有方案仍可成功', () => {
  assert.equal(MAX_PLANS, 20);
  const full = [];
  for (let i = 0; i < MAX_PLANS; i++) {
    full.push({ id: 'p' + i, name: '方案' + i, baseId: 'dorm', items: [CHAIR()], createdAt: i, updatedAt: i, revision: 1 });
  }
  const rejected = upsertPlan(full, draft('第 21 份', [CHAIR()]), 5000);
  assert.equal(rejected.ok, false);
  assert.equal(rejected.error, '方案库已满（最多 20 份），请先删除旧方案');
  assert.equal(rejected.plans.length, 20);

  const updated = upsertPlan(full, draft('方案 0 改名', [CHAIR()], 'p0'), 5000);
  assert.equal(updated.ok, true);
  assert.equal(updated.created, false);
  assert.equal(updated.plan.revision, 2);
  assert.equal(updated.plans.length, 20);
});

test('【边界】同一毫秒内连续新建两份方案，id 自动追加序号避免冲突', () => {
  const a = upsertPlan([], draft('方案 A', [CHAIR()]), 1000);
  const b = upsertPlan(a.plans, draft('方案 B', [CHAIR()]), 1000);
  assert.equal(b.ok, true);
  assert.equal(a.plan.id, 'plan_1000');
  assert.equal(b.plan.id, 'plan_1000_2');
  assert.equal(b.plans.length, 2);
});

test('【边界】草稿的 planId 指向已不存在的方案时，按新建处理', () => {
  const first = upsertPlan([], draft('方案 A', [CHAIR()]), 1000);
  const d = draft('方案 A 续', [CHAIR()], 'plan_deleted');
  const res = upsertPlan(first.plans, d, 3000);
  assert.equal(res.ok, true);
  assert.equal(res.created, true);
  assert.equal(res.plan.id, 'plan_3000');
  assert.equal(res.plans.length, 2);
});

test('【边界】删除不存在的方案返回 deleted=false 且不改变列表', () => {
  const first = upsertPlan([], draft('方案 A', [CHAIR()]), 1000);
  const res = deletePlan(first.plans, 'not_exist', emptyDraft('dorm'));
  assert.equal(res.deleted, false);
  assert.equal(res.plans.length, 1);
  assert.equal(res.message, '方案不存在或已被删除');
});

// ------------------------------------------------------------ 异常

test('【异常】空画布保存被拦截', () => {
  const res = upsertPlan([], draft('空方案', []), 1000);
  assert.equal(res.ok, false);
  assert.equal(res.error, '画布还是空的，至少添加 1 个物件再保存');
  assert.equal(res.plans.length, 0);
});

test('【异常】空存档返回「本地还没有存档」与空白快照', () => {
  const d = deserializeStore('');
  assert.equal(d.ok, false);
  assert.equal(d.error, '本地还没有存档');
  assert.equal(d.snapshot.plans.length, 0);
  assert.equal(d.snapshot.draft.baseId, 'dorm');
  assert.equal(d.snapshot.version, STORE_VERSION);
});

test('【异常】损坏的 JSON 不会抛异常，安全降级为空白快照', () => {
  const d = deserializeStore('{"version":1,"plans":[{oops');
  assert.equal(d.ok, false);
  assert.match(d.error, /损坏/);
  assert.equal(d.snapshot.plans.length, 0);
  assert.equal(defaultSnapshot().plans.length, 0);
});

test('【异常】结构无效（数组）与版本不兼容的存档被拒绝', () => {
  const arr = deserializeStore('[1,2,3]');
  assert.equal(arr.ok, false);
  assert.match(arr.error, /结构无效/);
  const old = deserializeStore('{"version":99,"plans":[],"draft":null,"savedAt":0}');
  assert.equal(old.ok, false);
  assert.equal(old.error, '存档版本不受支持（v99）');
});

test('【异常】脏数据净化：丢弃未知类型与重复 id，越界坐标拉回，非法尺寸回退到规格值', () => {
  const raw = JSON.stringify({
    version: 1,
    savedAt: 1,
    draft: null,
    plans: [{
      id: 'p1', name: '脏数据', baseId: 'unknown_base', createdAt: 1, updatedAt: 1, revision: 1,
      items: [
        { id: 'x1', kind: 'ufo', x: 1, y: 1, w: 1, h: 1, rotation: 0, z: 1 },
        { id: 'x2', kind: 'desk', x: -9, y: 1.5, w: 1.2, h: 0.6, rotation: 0, z: 2 },
        { id: 'x2', kind: 'desk', x: 3, y: 2, w: 1.2, h: 0.6, rotation: 0, z: 3 },
        { id: 'x4', kind: 'plant', x: 2, y: 2, w: -5, h: 'oops', rotation: 400, z: 9 },
        { id: 'x5', kind: 'chair', x: 'NaN', y: 1, w: 0.5, h: 0.5, rotation: 0, z: 2 }
      ]
    }]
  });
  const res = deserializeStore(raw);
  assert.equal(res.ok, true);
  assert.equal(res.snapshot.plans.length, 1);
  const plan = res.snapshot.plans[0];
  assert.equal(plan.baseId, 'dorm', '未知底图回退到宿舍');
  assert.equal(plan.items.length, 2, 'ufo、重复 id、非法坐标共丢弃 3 条');
  assert.equal(plan.items[0].kind, 'desk');
  assert.equal(plan.items[0].x, 0.6, '越界的书桌被拉回画布内');
  assert.equal(plan.items[1].kind, 'plant');
  assert.equal(plan.items[1].w, 0.45, '非法宽度回退为规格宽度');
  assert.equal(plan.items[1].h, 0.45);
  assert.equal(plan.items[1].rotation, 40, '400° 归一化为 40°');
  assert.deepEqual(plan.items.map((it) => it.z), [1, 2], 'z 重新连续编号');
  assert.equal(res.snapshot.draft.planId, '');
  assert.equal(res.snapshot.draft.baseId, 'dorm');
});
