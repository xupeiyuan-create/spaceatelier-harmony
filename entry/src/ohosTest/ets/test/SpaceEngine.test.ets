import { describe, it, expect } from '@ohos/hypium';
import {
  SpaceItem, Plan, DraftState, HistoryState, BaseMap, ItemKind,
  findBaseMap, addItem, moveItem, scaleItem, rotateItem, removeItem, bringToFront,
  hitTest, overlapArea, findConflicts, isWithinBounds, boundaryOverflow, itemAABB,
  createHistory, historyPush, historyUndo, historyRedo, cloneItems,
  validatePlanName, upsertPlan, deletePlan, openPlan, serializeStore, deserializeStore,
  runSelfTest, STORE_VERSION, MAX_PLANS, PLAN_NAME_MAX, OVERLAP_EPS
} from '../../../main/ets/domain/SpaceEngine';

function makeItem(id: string, kind: string, x: number, y: number, w: number, h: number, rot: number, z: number): SpaceItem {
  return { id: id, kind: kind as ItemKind, name: kind, x: x, y: y, w: w, h: h, rotation: rot, z: z };
}

function chair(id: string, x: number, y: number, z: number): SpaceItem {
  return { id: id, kind: 'chair', name: '座椅', x: x, y: y, w: 0.5, h: 0.5, rotation: 0, z: z };
}

function makeDraft(name: string, items: SpaceItem[], planId: string): DraftState {
  return { planId: planId, planName: name, baseId: 'dorm', items: items, dirty: true };
}

/** 与 tests/node 下 50 条自动化测试对应的设备侧 Hypium 用例（26 条） */
export default function spaceEngineTest() {
  describe('SpaceAtelier_SpaceEngine', () => {
    // ------------------------------------------------ 正常
    it('normal_axis_aligned_overlap_area', 0, () => {
      const a = makeItem('a', 'desk', 1.0, 1.0, 1.0, 1.0, 0, 1);
      const b = makeItem('b', 'desk', 1.5, 1.0, 1.0, 1.0, 0, 2);
      expect(overlapArea(a, b).toFixed(2)).assertEqual('0.50');
    });

    it('normal_rotated_45_same_square_area_one', 0, () => {
      const a = makeItem('a', 'desk', 1.0, 1.0, 1.0, 1.0, 45, 1);
      const b = makeItem('b', 'desk', 1.0, 1.0, 1.0, 1.0, 45, 2);
      expect(overlapArea(a, b).toFixed(2)).assertEqual('1.00');
    });

    it('normal_rotated_strip_uses_real_clipping', 0, () => {
      const strip = makeItem('s', 'board', 3.0, 2.0, 2.0, 0.2, 45, 1);
      const sq = makeItem('q', 'desk', 3.0, 2.0, 1.0, 1.0, 0, 2);
      const area = overlapArea(strip, sq);
      expect(area > 0.25 && area < 0.28).assertTrue();
    });

    it('normal_hit_test_returns_topmost', 0, () => {
      const items: SpaceItem[] = [
        makeItem('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
        makeItem('itm_2', 'chair', 1.3, 1.1, 0.5, 0.5, 0, 2)
      ];
      const hit = hitTest(items, 1.25, 1.06);
      expect(hit !== null).assertTrue();
      if (hit) expect(hit.id).assertEqual('itm_2');
    });

    it('normal_find_conflicts_reports_area_and_label', 0, () => {
      const items: SpaceItem[] = [
        makeItem('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
        makeItem('itm_2', 'chair', 1.3, 1.1, 0.5, 0.5, 0, 2)
      ];
      const cs = findConflicts(items);
      expect(cs.length).assertEqual(1);
      expect(cs[0].area).assertEqual(0.23);
      expect(cs[0].label.indexOf('重叠 0.23 ㎡') >= 0).assertTrue();
    });

    it('normal_add_to_empty_canvas_generates_itm_1', 0, () => {
      const map = findBaseMap('dorm');
      const res = addItem([], 'desk', map);
      expect(res.ok).assertTrue();
      expect(res.free).assertTrue();
      if (res.item) {
        expect(res.item.id).assertEqual('itm_1');
        expect(res.item.w).assertEqual(1.2);
        expect(isWithinBounds(res.item, map)).assertTrue();
      }
    });

    it('normal_add_four_kinds_free_of_conflict', 0, () => {
      const map = findBaseMap('dorm');
      let items: SpaceItem[] = [];
      const kinds: string[] = ['bed', 'desk', 'wardrobe', 'board'];
      for (let i = 0; i < kinds.length; i++) {
        const res = addItem(items, kinds[i], map);
        expect(res.free).assertTrue();
        items = res.items;
      }
      expect(items.length).assertEqual(4);
      expect(findConflicts(items).length).assertEqual(0);
    });

    it('normal_move_item_updates_position_immutably', 0, () => {
      const map = findBaseMap('dorm');
      const before: SpaceItem[] = [makeItem('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6, 0, 1)];
      const res = moveItem(before, 'itm_1', 4.0, 3.0, map);
      expect(res.ok).assertTrue();
      if (res.item) {
        expect(res.item.x).assertEqual(4.0);
        expect(res.item.y).assertEqual(3.0);
      }
      expect(before[0].x).assertEqual(3.0);
    });

    it('normal_scale_desk_by_1_5_keeps_ratio', 0, () => {
      const map = findBaseMap('dorm');
      const res = scaleItem([makeItem('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6, 0, 1)], 'itm_1', 1.5, map);
      expect(res.ok).assertTrue();
      if (res.item) {
        expect(res.item.w).assertEqual(1.8);
        expect(res.item.h).assertEqual(0.9);
      }
    });

    it('normal_rotate_90_and_negative_delta', 0, () => {
      const map = findBaseMap('dorm');
      const items: SpaceItem[] = [makeItem('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6, 0, 1)];
      const r1 = rotateItem(items, 'itm_1', 90, map);
      expect(r1.ok).assertTrue();
      if (r1.item) expect(r1.item.rotation).assertEqual(90);
      const r2 = rotateItem(items, 'itm_1', -100, map);
      if (r2.item) expect(r2.item.rotation).assertEqual(260);
    });

    it('normal_undo_redo_replay_positions', 0, () => {
      const map = findBaseMap('dorm');
      const h: HistoryState = createHistory(40);
      let items: SpaceItem[] = [makeItem('itm_1', 'desk', 1.0, 2.1, 1.2, 0.6, 0, 1)];
      historyPush(h, items);
      items = moveItem(items, 'itm_1', 2.0, 2.1, map).items;
      historyPush(h, items);
      items = moveItem(items, 'itm_1', 3.0, 2.1, map).items;
      const u1 = historyUndo(h, items);
      expect(u1 !== null).assertTrue();
      if (u1) expect(u1[0].x).assertEqual(2.0);
      const r1 = historyRedo(h, u1 ? u1 : []);
      expect(r1 !== null).assertTrue();
      if (r1) expect(r1[0].x).assertEqual(3.0);
    });

    it('normal_plan_create_update_and_open_copy', 0, () => {
      const created = upsertPlan([], makeDraft('宿舍方案', [chair('itm_1', 1.0, 1.0, 1)], ''), 1000);
      expect(created.ok).assertTrue();
      expect(created.created).assertTrue();
      if (created.plan) {
        expect(created.plan.id).assertEqual('plan_1000');
        expect(created.plan.revision).assertEqual(1);
        const d = openPlan(created.plan);
        d.items[0].x = 99;
        expect(created.plan.items[0].x).assertEqual(1.0);
      }
      const updated = upsertPlan(created.plans, makeDraft('宿舍方案·改', [chair('itm_1', 1.0, 1.0, 1)], 'plan_1000'), 2000);
      expect(updated.created).assertFalse();
      if (updated.plan) {
        expect(updated.plan.revision).assertEqual(2);
        expect(updated.plan.createdAt).assertEqual(1000);
      }
    });

    it('normal_serialize_roundtrip_and_delete_current_plan', 0, () => {
      const created = upsertPlan([], makeDraft('展位方案', [chair('itm_1', 1.0, 1.0, 1)], ''), 1000);
      const snap = { version: STORE_VERSION, plans: created.plans, draft: makeDraft('草稿', [chair('itm_1', 1.0, 1.0, 1)], 'plan_1000'), savedAt: 1000 };
      const decoded = deserializeStore(serializeStore(snap));
      expect(decoded.ok).assertTrue();
      expect(decoded.snapshot.plans.length).assertEqual(1);
      expect(decoded.snapshot.plans[0].name).assertEqual('展位方案');
      const del = deletePlan(created.plans, 'plan_1000', makeDraft('展位方案', [chair('itm_1', 1.0, 1.0, 1)], 'plan_1000'));
      expect(del.deleted).assertTrue();
      expect(del.plans.length).assertEqual(0);
      expect(del.draft.planId).assertEqual('');
      expect(del.draft.dirty).assertTrue();
    });

    it('normal_bring_front_and_remove', 0, () => {
      const items: SpaceItem[] = [chair('itm_1', 1, 1, 1), chair('itm_2', 3, 3, 2)];
      const front = bringToFront(items, 'itm_1');
      expect(front.ok).assertTrue();
      if (front.item) expect(front.item.z).assertEqual(3);
      const removed = removeItem(items, 'itm_1');
      expect(removed.ok).assertTrue();
      expect(removed.items.length).assertEqual(1);
    });

    // ------------------------------------------------ 边界
    it('boundary_clamp_to_four_walls_with_message', 0, () => {
      const map = findBaseMap('dorm');
      const base: SpaceItem[] = [makeItem('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6, 0, 1)];
      const left = moveItem(base, 'itm_1', -5, 2.1, map);
      if (left.item) expect(left.item.x).assertEqual(0.6);
      expect(left.message).assertEqual('desk 已贴边：左墙');
      const bottom = moveItem(base, 'itm_1', 3.0, 99, map);
      if (bottom.item) expect(bottom.item.y).assertEqual(3.9);
      expect(bottom.message.indexOf('下墙') > 0).assertTrue();
    });

    it('boundary_scale_limited_by_wall', 0, () => {
      const map = findBaseMap('dorm');
      const res = scaleItem([makeItem('itm_1', 'desk', 0.6, 2.1, 1.2, 0.6, 0, 1)], 'itm_1', 2, map);
      expect(res.ok).assertFalse();
      expect(res.message).assertEqual('已贴近画布边界，无法继续放大');
    });

    it('boundary_scale_min_and_max', 0, () => {
      const studio = findBaseMap('studio');
      const dorm = findBaseMap('dorm');
      const big = scaleItem([makeItem('itm_1', 'desk', 4.0, 2.5, 1.2, 0.6, 0, 1)], 'itm_1', 10, studio);
      if (big.item) {
        expect(big.item.w).assertEqual(4.0);
        expect(big.message).assertEqual('已达最大尺寸 4.0 m');
      }
      const small = scaleItem([makeItem('itm_1', 'desk', 3.0, 2.1, 1.2, 0.6, 0, 1)], 'itm_1', 0.01, dorm);
      if (small.item) {
        expect(small.item.w).assertEqual(0.6);
        expect(small.item.h).assertEqual(0.3);
        expect(small.message).assertEqual('已缩至最小尺寸 0.3 m');
      }
    });

    it('boundary_corner_rotate_auto_clamps_inside', 0, () => {
      const map = findBaseMap('dorm');
      const res = rotateItem([chair('itm_1', 0.25, 0.25, 1)], 'itm_1', 45, map);
      expect(res.ok).assertTrue();
      if (res.item) {
        expect(res.item.x).assertEqual(0.36);
        expect(isWithinBounds(res.item, map)).assertTrue();
      }
      expect(res.message.indexOf('自动贴边') >= 0).assertTrue();
    });

    it('boundary_overlap_threshold_eps', 0, () => {
      expect(OVERLAP_EPS).assertEqual(0.02);
      const a = makeItem('a', 'desk', 1.0, 1.0, 1.0, 1.0, 0, 1);
      const below = makeItem('b', 'desk', 1.985, 1.0, 1.0, 1.0, 0, 2);
      expect(findConflicts([a, below]).length).assertEqual(0);
      const above = makeItem('c', 'desk', 1.97, 1.0, 1.0, 1.0, 0, 2);
      expect(findConflicts([a, above]).length).assertEqual(1);
    });

    it('boundary_touch_edge_overlap_zero', 0, () => {
      const a = makeItem('a', 'desk', 0.5, 0.5, 1.0, 1.0, 0, 1);
      const b = makeItem('b', 'desk', 1.5, 0.5, 1.0, 1.0, 0, 2);
      expect(overlapArea(a, b)).assertEqual(0);
      expect(findConflicts([a, b]).length).assertEqual(0);
    });

    it('boundary_plan_name_18_ok_19_rejected', 0, () => {
      expect(PLAN_NAME_MAX).assertEqual(18);
      expect(validatePlanName('一二三四五六七八九十一二三四五六七八').ok).assertTrue();
      const v = validatePlanName('一二三四五六七八九十一二三四五六七八九');
      expect(v.ok).assertFalse();
      expect(v.message).assertEqual('方案名称不能超过 18 个字');
      expect(validatePlanName('   ').message).assertEqual('请先给方案起个名字');
    });

    it('boundary_plan_limit_20_and_exact_fit', 0, () => {
      expect(MAX_PLANS).assertEqual(20);
      const full: Plan[] = [];
      for (let i = 0; i < MAX_PLANS; i++) {
        full.push({ id: 'p' + i, name: '方案' + i, baseId: 'dorm', items: [chair('itm_1', 1, 1, 1)], createdAt: i, updatedAt: i, revision: 1 });
      }
      const rejected = upsertPlan(full, makeDraft('第21份', [chair('itm_1', 1, 1, 1)], ''), 5000);
      expect(rejected.ok).assertFalse();
      expect(rejected.error).assertEqual('方案库已满（最多 20 份），请先删除旧方案');
      const updated = upsertPlan(full, makeDraft('方案0改名', [chair('itm_1', 1, 1, 1)], 'p0'), 5000);
      expect(updated.ok).assertTrue();
      const cand = chair('itm_2', 0.25, 0.25, 1);
      expect(boundaryOverflow(cand, findBaseMap('dorm')).hit).assertFalse();
      const box = itemAABB(cand);
      expect(box.minX).assertEqual(0);
    });

    // ------------------------------------------------ 异常
    it('exception_corrupt_json_fallback', 0, () => {
      const d = deserializeStore('{not valid json');
      expect(d.ok).assertFalse();
      expect(d.error.indexOf('损坏') >= 0).assertTrue();
      expect(d.snapshot.plans.length).assertEqual(0);
      expect(d.snapshot.version).assertEqual(STORE_VERSION);
    });

    it('exception_empty_and_unsupported_version', 0, () => {
      const e = deserializeStore('');
      expect(e.ok).assertFalse();
      expect(e.error).assertEqual('本地还没有存档');
      const v = deserializeStore('{"version":99,"plans":[],"draft":null,"savedAt":0}');
      expect(v.ok).assertFalse();
      expect(v.error).assertEqual('存档版本不受支持（v99）');
    });

    it('exception_sanitize_dirty_snapshot', 0, () => {
      const raw = '{"version":1,"savedAt":1,"draft":null,"plans":[{"id":"p1","name":"脏数据","baseId":"x","createdAt":1,"updatedAt":1,"revision":1,"items":[{"id":"a","kind":"ufo","x":1,"y":1,"w":1,"h":1,"rotation":0,"z":1},{"id":"b","kind":"desk","x":-9,"y":1.5,"w":1.2,"h":0.6,"rotation":0,"z":2},{"id":"b","kind":"desk","x":3,"y":2,"w":1.2,"h":0.6,"rotation":0,"z":3}]}]}';
      const res = deserializeStore(raw);
      expect(res.ok).assertTrue();
      expect(res.snapshot.plans[0].baseId).assertEqual('dorm');
      expect(res.snapshot.plans[0].items.length).assertEqual(1);
      expect(res.snapshot.plans[0].items[0].x).assertEqual(0.6);
    });

    it('exception_missing_item_and_invalid_args', 0, () => {
      const map = findBaseMap('dorm');
      const items: SpaceItem[] = [makeItem('itm_1', 'desk', 3, 2.1, 1.2, 0.6, 0, 1)];
      expect(moveItem(items, 'itm_999', 1, 1, map).message).assertEqual('未找到要移动的物件');
      const nan = moveItem(items, 'itm_1', Number.NaN, 2, map);
      expect(nan.ok).assertFalse();
      expect(scaleItem(items, 'itm_1', 0, map).message).assertEqual('缩放倍数必须大于 0');
      expect(rotateItem(items, 'itm_1', Number.NaN, map).message).assertEqual('旋转角度无效');
      expect(addItem(items, 'ufo', map).ok).assertFalse();
      expect(removeItem(items, 'itm_999').ok).assertFalse();
    });

    it('exception_rotate_out_of_canvas_keeps_angle', 0, () => {
      const booth = findBaseMap('booth');
      const res = rotateItem([makeItem('itm_1', 'board', 2.0, 1.5, 3.8, 0.2, 0, 1)], 'itm_1', 90, booth);
      expect(res.ok).assertFalse();
      expect(res.message).assertEqual('旋转到 90° 后超出画布，已保持原角度');
      if (res.item) expect(res.item.rotation).assertEqual(0);
    });

    it('exception_empty_canvas_save_rejected', 0, () => {
      const res = upsertPlan([], makeDraft('空方案', [], ''), 1000);
      expect(res.ok).assertFalse();
      expect(res.error).assertEqual('画布还是空的，至少添加 1 个物件再保存');
    });

    it('exception_plan_name_validation_blocks_save', 0, () => {
      const res = upsertPlan([], makeDraft('   ', [chair('itm_1', 1, 1, 1)], ''), 1000);
      expect(res.ok).assertFalse();
      expect(res.error).assertEqual('请先给方案起个名字');
    });

    it('selfcheck_engine_all_pass', 0, () => {
      const r = runSelfTest();
      expect(r.total).assertEqual(21);
      expect(r.failed).assertEqual(0);
      expect(r.passed).assertEqual(r.total);
    });
  });
}
