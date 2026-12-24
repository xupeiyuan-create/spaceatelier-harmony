/**
 * 空间造物局（SpaceAtelier）—— 空间布置与方案编辑核心引擎（纯业务逻辑）
 *
 * 设计约定：
 * 1. 本文件不 import 任何 HarmonyOS / ArkUI API，只使用可被类型擦除的 TypeScript 语法
 *    （interface / type / 普通函数 / 普通类），不使用 enum、namespace、装饰器。
 * 2. 因此同一份源码既被 DevEco Studio 的 ArkTS 工程编译，也能被 Node 22 的
 *    type-stripping 直接加载，用于真实单元测试；应用内「自检实验室」调用的也是这一份逻辑。
 * 3. 坐标系：以米为单位，原点在画布左上角，x 向右、y 向下；物件以中心点 (x, y) 定位，
 *    w/h 为未旋转时的宽高，rotation 为顺时针角度（0~359 整数度）。
 */

export const STORE_VERSION: number = 1;
export const MAX_PLANS: number = 20;
export const OVERLAP_EPS: number = 0.02;   // 重叠面积阈值（㎡），小于该值视为「轻微搭边」不报冲突
export const MIN_ITEM_SIZE: number = 0.3;  // 物件最短边下限（米）
export const MAX_ITEM_SIZE: number = 4.0;  // 物件最长边上限（米）
export const PLAN_NAME_MAX: number = 18;   // 方案名称最大字数
export const HISTORY_LIMIT: number = 40;   // 撤销栈深度

export type BaseMapId = 'dorm' | 'booth' | 'studio';
export type ItemKind = 'bed' | 'desk' | 'wardrobe' | 'chair' | 'board' | 'stand' | 'plant' | 'speaker';

/** 空间底图：定义画布尺寸、网格与固定设施（门、窗、背景墙）位置 */
export interface BaseMap {
  id: BaseMapId;
  name: string;
  tagline: string;
  width: number;
  height: number;
  grid: number;
  doorX: number;      // 门洞左端 x
  doorY: number;      // 门所在墙：0 = 上墙，height = 下墙
  doorW: number;
  windowX: number;    // 窗（或背景墙）左端 x
  windowY: number;
  windowW: number;
  wallLabel: string;
}

/** 可用物件规格（8 种，题目要求 ≥6 种） */
export interface ItemSpec {
  kind: ItemKind;
  name: string;
  short: string;     // 单字徽标
  w: number;
  h: number;
  color: string;
  tint: string;
  category: string;
}

/** 画布上的一个物件实例 */
export interface SpaceItem {
  id: string;
  kind: ItemKind;
  name: string;
  x: number;
  y: number;
  w: number;
  h: number;
  rotation: number;
  z: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface Box {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

/** 一处明显重叠（冲突） */
export interface Conflict {
  aId: string;
  bId: string;
  aName: string;
  bName: string;
  area: number;
  ratio: number;     // 重叠面积 / 较小物件面积
  label: string;
}

/** 边界贴边信息 */
export interface BoundaryInfo {
  hit: boolean;
  sides: string[];
  overflow: number;  // 最大越界距离（米）
  message: string;
}

/** 编辑操作统一返回值 */
export interface EditResult {
  ok: boolean;
  changed: boolean;
  items: SpaceItem[];
  item: SpaceItem | null;
  message: string;
}

export interface AddResult {
  ok: boolean;
  items: SpaceItem[];
  item: SpaceItem | null;
  free: boolean;
  message: string;
}

export interface HistoryState {
  past: SpaceItem[][];
  future: SpaceItem[][];
  limit: number;
}

export interface Plan {
  id: string;
  name: string;
  baseId: BaseMapId;
  items: SpaceItem[];
  createdAt: number;
  updatedAt: number;
  revision: number;
}

export interface DraftState {
  planId: string;     // 当前草稿对应的已存方案 id；空字符串表示尚未保存的新方案
  planName: string;
  baseId: BaseMapId;
  items: SpaceItem[];
  dirty: boolean;
}

export interface StoreSnapshot {
  version: number;
  plans: Plan[];
  draft: DraftState;
  savedAt: number;
}

export interface DecodeResult {
  ok: boolean;
  snapshot: StoreSnapshot;
  error: string;
}

export interface Validation {
  ok: boolean;
  message: string;
}

export interface SaveResult {
  ok: boolean;
  plans: Plan[];
  plan: Plan | null;
  created: boolean;
  error: string;
}

export interface DeleteResult {
  plans: Plan[];
  draft: DraftState;
  deleted: boolean;
  message: string;
}

export interface TestCase {
  group: string;
  name: string;
  input: string;
  expected: string;
  actual: string;
  pass: boolean;
}

export interface TestReport {
  total: number;
  passed: number;
  failed: number;
  normal: number;
  boundary: number;
  exception: number;
  cases: TestCase[];
  durationMs: number;
}

// ------------------------------------------------------------------ 底图与物件目录

const BASE_MAPS: BaseMap[] = [
  {
    id: 'dorm', name: '宿舍四人间', tagline: '6.0 × 4.2 m · 上床下桌与过道',
    width: 6.0, height: 4.2, grid: 0.5,
    doorX: 0.4, doorY: 4.2, doorW: 0.9,
    windowX: 3.2, windowY: 0, windowW: 1.8, wallLabel: '窗'
  },
  {
    id: 'booth', name: '社团展位', tagline: '4.0 × 3.0 m · 三面围合展台',
    width: 4.0, height: 3.0, grid: 0.5,
    doorX: 1.55, doorY: 3.0, doorW: 0.9,
    windowX: 0.6, windowY: 0, windowW: 2.8, wallLabel: '背景墙'
  },
  {
    id: 'studio', name: '活动教室', tagline: '8.0 × 5.0 m · 可分区布置',
    width: 8.0, height: 5.0, grid: 0.5,
    doorX: 0.5, doorY: 5.0, doorW: 1.0,
    windowX: 2.0, windowY: 0, windowW: 4.0, wallLabel: '窗'
  }
];

const ITEM_SPECS: ItemSpec[] = [
  { kind: 'bed', name: '单人床', short: '床', w: 2.0, h: 0.9, color: '#C0764F', tint: '#F3E1D6', category: '家具' },
  { kind: 'desk', name: '书桌', short: '桌', w: 1.2, h: 0.6, color: '#4F7F6B', tint: '#DCEAE3', category: '家具' },
  { kind: 'wardrobe', name: '衣柜', short: '柜', w: 1.0, h: 0.6, color: '#6F64A0', tint: '#E3E0F0', category: '家具' },
  { kind: 'chair', name: '座椅', short: '椅', w: 0.5, h: 0.5, color: '#C8952B', tint: '#F5E9CD', category: '家具' },
  { kind: 'board', name: '展板', short: '板', w: 1.8, h: 0.2, color: '#3D6C99', tint: '#D9E5F1', category: '陈列' },
  { kind: 'stand', name: '展示台', short: '台', w: 1.0, h: 0.6, color: '#A2546B', tint: '#F0DDE3', category: '陈列' },
  { kind: 'plant', name: '绿植', short: '植', w: 0.45, h: 0.45, color: '#5E8F4E', tint: '#DFEDD9', category: '氛围' },
  { kind: 'speaker', name: '音箱', short: '音', w: 0.35, h: 0.35, color: '#5E6B7A', tint: '#DEE3E9', category: '氛围' }
];

export function getBaseMaps(): BaseMap[] {
  const list: BaseMap[] = [];
  for (let i = 0; i < BASE_MAPS.length; i++) list.push(BASE_MAPS[i]);
  return list;
}

export function getItemSpecs(): ItemSpec[] {
  const list: ItemSpec[] = [];
  for (let i = 0; i < ITEM_SPECS.length; i++) list.push(ITEM_SPECS[i]);
  return list;
}

export function findBaseMap(id: string): BaseMap {
  for (let i = 0; i < BASE_MAPS.length; i++) {
    if (BASE_MAPS[i].id === id) return BASE_MAPS[i];
  }
  return BASE_MAPS[0];
}

export function findItemSpec(kind: string): ItemSpec | null {
  for (let i = 0; i < ITEM_SPECS.length; i++) {
    if (ITEM_SPECS[i].kind === kind) return ITEM_SPECS[i];
  }
  return null;
}

export function isValidBaseId(id: string): boolean {
  for (let i = 0; i < BASE_MAPS.length; i++) {
    if (BASE_MAPS[i].id === id) return true;
  }
  return false;
}

// ------------------------------------------------------------------ 基础工具

export function round2(v: number): number {
  return Math.round(v * 100) / 100;
}

export function round1(v: number): number {
  return Math.round(v * 10) / 10;
}

/** 向远离 0 的方向取 2 位小数（贴边钳制用，保证四舍五入后仍在画布内） */
function ceil2(v: number): number {
  return Math.ceil(v * 100 - 1e-9) / 100;
}

/** 向靠近 0 的方向取 2 位小数 */
function floor2(v: number): number {
  return Math.floor(v * 100 + 1e-9) / 100;
}

export function normalizeRotation(deg: number): number {
  if (!Number.isFinite(deg)) return 0;
  const r = Math.round(deg) % 360;
  return r < 0 ? r + 360 : r;
}

export function cloneItem(it: SpaceItem): SpaceItem {
  return {
    id: it.id, kind: it.kind, name: it.name, x: it.x, y: it.y,
    w: it.w, h: it.h, rotation: it.rotation, z: it.z
  };
}

export function cloneItems(items: SpaceItem[]): SpaceItem[] {
  const out: SpaceItem[] = [];
  for (let i = 0; i < items.length; i++) out.push(cloneItem(items[i]));
  return out;
}

export function sortByZ(items: SpaceItem[]): SpaceItem[] {
  const out: SpaceItem[] = [];
  for (let i = 0; i < items.length; i++) out.push(items[i]);
  out.sort((a: SpaceItem, b: SpaceItem) => {
    if (a.z !== b.z) return a.z - b.z;
    return a.id < b.id ? -1 : (a.id > b.id ? 1 : 0);
  });
  return out;
}

export function clonePlan(p: Plan): Plan {
  return {
    id: p.id, name: p.name, baseId: p.baseId, items: cloneItems(p.items),
    createdAt: p.createdAt, updatedAt: p.updatedAt, revision: p.revision
  };
}

export function cloneDraft(d: DraftState): DraftState {
  return {
    planId: d.planId, planName: d.planName, baseId: d.baseId,
    items: cloneItems(d.items), dirty: d.dirty
  };
}

// ------------------------------------------------------------------ 几何计算（OBB）

/** 物件旋转后的四个角点：左上、右上、右下、左下（局部坐标顺时针旋转 rotation 度） */
export function itemCorners(it: SpaceItem): Point[] {
  const hw = it.w / 2;
  const hh = it.h / 2;
  const rad = normalizeRotation(it.rotation) * Math.PI / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const lx: number[] = [-hw, hw, hw, -hw];
  const ly: number[] = [-hh, -hh, hh, hh];
  const pts: Point[] = [];
  for (let i = 0; i < 4; i++) {
    pts.push({
      x: it.x + lx[i] * cos - ly[i] * sin,
      y: it.y + lx[i] * sin + ly[i] * cos
    });
  }
  return pts;
}

export function pointsBounds(pts: Point[]): Box {
  let minX = pts[0].x;
  let maxX = pts[0].x;
  let minY = pts[0].y;
  let maxY = pts[0].y;
  for (let i = 1; i < pts.length; i++) {
    if (pts[i].x < minX) minX = pts[i].x;
    if (pts[i].x > maxX) maxX = pts[i].x;
    if (pts[i].y < minY) minY = pts[i].y;
    if (pts[i].y > maxY) maxY = pts[i].y;
  }
  return { minX: minX, minY: minY, maxX: maxX, maxY: maxY };
}

export function itemAABB(it: SpaceItem): Box {
  return pointsBounds(itemCorners(it));
}

/** 点是否落在旋转矩形内（把点逆旋转回物件局部坐标再判断） */
export function pointInItem(it: SpaceItem, px: number, py: number): boolean {
  const rad = normalizeRotation(it.rotation) * Math.PI / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const dx = px - it.x;
  const dy = py - it.y;
  const lx = dx * cos + dy * sin;
  const ly = -dx * sin + dy * cos;
  return Math.abs(lx) <= it.w / 2 + 1e-9 && Math.abs(ly) <= it.h / 2 + 1e-9;
}

/** 命中检测：返回最上层（z 最大）且包含该点的物件 */
export function hitTest(items: SpaceItem[], px: number, py: number): SpaceItem | null {
  const ordered = sortByZ(items);
  for (let i = ordered.length - 1; i >= 0; i--) {
    if (pointInItem(ordered[i], px, py)) return ordered[i];
  }
  return null;
}

export function polygonSignedArea(pts: Point[]): number {
  let sum = 0;
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const p = pts[i];
    const q = pts[(i + 1) % n];
    sum += p.x * q.y - q.x * p.y;
  }
  return sum / 2;
}

export function polygonArea(pts: Point[]): number {
  return Math.abs(polygonSignedArea(pts));
}

function sideOf(a: Point, b: Point, p: Point): number {
  return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
}

/**
 * 凸多边形裁剪（Sutherland–Hodgman）：求 subject ∩ clip。
 * 物件的 OBB 都是凸四边形，因此可用它精确计算两个旋转矩形的重叠多边形。
 */
export function clipPolygon(subject: Point[], clip: Point[]): Point[] {
  if (subject.length < 3 || clip.length < 3) return [];
  let clipPoly: Point[] = [];
  for (let i = 0; i < clip.length; i++) clipPoly.push(clip[i]);
  if (polygonSignedArea(clipPoly) < 0) {
    clipPoly.reverse();
  }
  let output: Point[] = [];
  for (let i = 0; i < subject.length; i++) output.push(subject[i]);

  for (let e = 0; e < clipPoly.length; e++) {
    if (output.length === 0) break;
    const a = clipPoly[e];
    const b = clipPoly[(e + 1) % clipPoly.length];
    const input: Point[] = output;
    output = [];
    for (let i = 0; i < input.length; i++) {
      const p = input[i];
      const q = input[(i + 1) % input.length];
      const sp = sideOf(a, b, p);
      const sq = sideOf(a, b, q);
      const pIn = sp >= -1e-9;
      const qIn = sq >= -1e-9;
      if (pIn && qIn) {
        output.push(q);
      } else if (pIn && !qIn) {
        const t = sp / (sp - sq);
        output.push({ x: p.x + (q.x - p.x) * t, y: p.y + (q.y - p.y) * t });
      } else if (!pIn && qIn) {
        const t = sp / (sp - sq);
        output.push({ x: p.x + (q.x - p.x) * t, y: p.y + (q.y - p.y) * t });
        output.push(q);
      }
    }
  }
  return output;
}

/** 两个物件（任意旋转）的重叠面积（㎡），不相交返回 0 */
export function overlapArea(a: SpaceItem, b: SpaceItem): number {
  const boxA = itemAABB(a);
  const boxB = itemAABB(b);
  if (boxA.maxX <= boxB.minX + 1e-9 || boxB.maxX <= boxA.minX + 1e-9) return 0;
  if (boxA.maxY <= boxB.minY + 1e-9 || boxB.maxY <= boxA.minY + 1e-9) return 0;
  const poly = clipPolygon(itemCorners(a), itemCorners(b));
  if (poly.length < 3) return 0;
  return polygonArea(poly);
}

/** 查找所有达到阈值（OVERLAP_EPS）的重叠冲突 */
export function findConflicts(items: SpaceItem[]): Conflict[] {
  const list: Conflict[] = [];
  const ordered = sortByZ(items);
  for (let i = 0; i < ordered.length; i++) {
    for (let j = i + 1; j < ordered.length; j++) {
      const a = ordered[i];
      const b = ordered[j];
      const area = overlapArea(a, b);
      if (area >= OVERLAP_EPS) {
        const small = Math.min(a.w * a.h, b.w * b.h);
        const ratio = small > 0 ? Math.min(1, area / small) : 0;
        list.push({
          aId: a.id, bId: b.id, aName: a.name, bName: b.name,
          area: round2(area), ratio: round2(ratio),
          label: a.name + ' 与 ' + b.name + ' 重叠 ' + round2(area).toFixed(2) + ' ㎡'
        });
      }
    }
  }
  return list;
}

/** 冲突索引集合（"idA|idB"），Canvas 高亮用 */
export function conflictIdSet(conflicts: Conflict[]): string[] {
  const ids: string[] = [];
  for (let i = 0; i < conflicts.length; i++) {
    const c = conflicts[i];
    if (ids.indexOf(c.aId) < 0) ids.push(c.aId);
    if (ids.indexOf(c.bId) < 0) ids.push(c.bId);
  }
  return ids;
}

/** 物件是否完全位于底图内 */
export function isWithinBounds(it: SpaceItem, map: BaseMap): boolean {
  const box = itemAABB(it);
  return box.minX >= -1e-6 && box.minY >= -1e-6 && box.maxX <= map.width + 1e-6 && box.maxY <= map.height + 1e-6;
}

/** 计算物件越界情况（哪面墙、越出多少米） */
export function boundaryOverflow(it: SpaceItem, map: BaseMap): BoundaryInfo {
  const box = itemAABB(it);
  const sides: string[] = [];
  let overflow = 0;
  if (box.minX < -1e-6) {
    sides.push('左墙');
    overflow = Math.max(overflow, -box.minX);
  }
  if (box.maxX > map.width + 1e-6) {
    sides.push('右墙');
    overflow = Math.max(overflow, box.maxX - map.width);
  }
  if (box.minY < -1e-6) {
    sides.push('上墙');
    overflow = Math.max(overflow, -box.minY);
  }
  if (box.maxY > map.height + 1e-6) {
    sides.push('下墙');
    overflow = Math.max(overflow, box.maxY - map.height);
  }
  const hit = sides.length > 0;
  return {
    hit: hit, sides: sides, overflow: round2(overflow),
    message: hit ? '已贴边：' + sides.join('、') : ''
  };
}

export interface ClampResult {
  item: SpaceItem;
  clamped: boolean;
  info: BoundaryInfo;
}

/** 把物件钳制回底图内（按旋转后包围盒计算）；任一方向放不下则居中 */
export function clampItemToMap(it: SpaceItem, map: BaseMap): ClampResult {
  const before = boundaryOverflow(it, map);
  const out = cloneItem(it);
  if (!before.hit) {
    return { item: out, clamped: false, info: before };
  }
  const box = itemAABB(it);
  const width = box.maxX - box.minX;
  const height = box.maxY - box.minY;
  if (width >= map.width) {
    out.x = round2(map.width / 2);
  } else if (box.minX < 0) {
    out.x = ceil2(out.x - box.minX);
  } else if (box.maxX > map.width) {
    out.x = floor2(out.x - (box.maxX - map.width));
  }
  if (height >= map.height) {
    out.y = round2(map.height / 2);
  } else if (box.minY < 0) {
    out.y = ceil2(out.y - box.minY);
  } else if (box.maxY > map.height) {
    out.y = floor2(out.y - (box.maxY - map.height));
  }
  const after = boundaryOverflow(out, map);
  return { item: out, clamped: true, info: before };
}

/** 单项编辑结果封装 */
function result(items: SpaceItem[], before: SpaceItem | null, after: SpaceItem | null,
  ok: boolean, changed: boolean, message: string): EditResult {
  return { ok: ok, changed: changed, items: items, item: after, message: message };
}

function indexOfItem(items: SpaceItem[], id: string): number {
  for (let i = 0; i < items.length; i++) {
    if (items[i].id === id) return i;
  }
  return -1;
}

function replaceAt(items: SpaceItem[], index: number, it: SpaceItem): SpaceItem[] {
  const out: SpaceItem[] = [];
  for (let i = 0; i < items.length; i++) out.push(i === index ? cloneItem(it) : cloneItem(items[i]));
  return out;
}

// ------------------------------------------------------------------ 编辑操作

/** 生成下一个物件编号：itm_1、itm_2 ……（取现有最大序号 +1，删掉最后一个后不会与现存编号冲突） */
export function nextItemId(items: SpaceItem[]): string {
  let max = 0;
  for (let i = 0; i < items.length; i++) {
    const id = items[i].id;
    if (id.indexOf('itm_') === 0) {
      const n = Number(id.substring(4));
      if (Number.isFinite(n) && n > max) max = Math.floor(n);
    }
  }
  return 'itm_' + (max + 1).toString();
}

/**
 * 添加物件：按 0.25m 网格生成候选中心点，按到画布中心的距离由近到远尝试，
 * 找到第一个「完全在底图内且与现有物件重叠面积 < 阈值」的空位；找不到则放在画布中心并如实告知。
 */
export function addItem(items: SpaceItem[], kind: string, map: BaseMap): AddResult {
  const spec = findItemSpec(kind);
  if (!spec) {
    return { ok: false, items: cloneItems(items), item: null, free: false, message: '未知的物件类型：' + kind };
  }
  const id = nextItemId(items);
  let maxZ = 0;
  for (let i = 0; i < items.length; i++) {
    if (items[i].z > maxZ) maxZ = items[i].z;
  }
  const base: SpaceItem = {
    id: id, kind: spec.kind, name: spec.name,
    x: map.width / 2, y: map.height / 2,
    w: spec.w, h: spec.h, rotation: 0, z: maxZ + 1
  };

  const step = 0.25;
  const cx = map.width / 2;
  const cy = map.height / 2;
  const candidates: Point[] = [];
  const nx = Math.floor((map.width - spec.w) / step);
  const ny = Math.floor((map.height - spec.h) / step);
  for (let iy = 0; iy <= ny; iy++) {
    for (let ix = 0; ix <= nx; ix++) {
      const px = round2(spec.w / 2 + ix * step);
      const py = round2(spec.h / 2 + iy * step);
      if (px > map.width - spec.w / 2 + 1e-9 || py > map.height - spec.h / 2 + 1e-9) continue;
      candidates.push({ x: px, y: py });
    }
  }
  candidates.sort((a: Point, b: Point) => {
    const da = (a.x - cx) * (a.x - cx) + (a.y - cy) * (a.y - cy);
    const db = (b.x - cx) * (b.x - cx) + (b.y - cy) * (b.y - cy);
    if (da !== db) return da - db;
    if (a.y !== b.y) return a.y - b.y;
    return a.x - b.x;
  });

  for (let i = 0; i < candidates.length; i++) {
    const probe = cloneItem(base);
    probe.x = candidates[i].x;
    probe.y = candidates[i].y;
    let free = true;
    for (let j = 0; j < items.length; j++) {
      if (overlapArea(probe, items[j]) >= OVERLAP_EPS) {
        free = false;
        break;
      }
    }
    if (free) {
      const out = cloneItems(items);
      out.push(probe);
      return { ok: true, items: out, item: probe, free: true, message: '已添加「' + spec.name + '」并自动避开已有物件' };
    }
  }

  const fallback = clampItemToMap(base, map).item;
  const out = cloneItems(items);
  out.push(fallback);
  return {
    ok: true, items: out, item: fallback, free: false,
    message: '画布已无空位，「' + spec.name + '」暂放在中央，请手动调整'
  };
}

/** 移动物件到 (nx, ny)，自动钳制在底图内并给出贴边提示 */
export function moveItem(items: SpaceItem[], id: string, nx: number, ny: number, map: BaseMap): EditResult {
  const idx = indexOfItem(items, id);
  if (idx < 0) return result(cloneItems(items), null, null, false, false, '未找到要移动的物件');
  if (!Number.isFinite(nx) || !Number.isFinite(ny)) {
    return result(cloneItems(items), null, items[idx], false, false, '位置数据无效，已忽略本次移动');
  }
  const target = cloneItem(items[idx]);
  target.x = round2(nx);
  target.y = round2(ny);
  const clampRes = clampItemToMap(target, map);
  const moved = clampRes.item;
  const changed = moved.x !== items[idx].x || moved.y !== items[idx].y;
  const out = replaceAt(items, idx, moved);
  let msg = '';
  if (clampRes.clamped && clampRes.info.hit) {
    msg = moved.name + ' ' + clampRes.info.message;
  }
  return result(out, items[idx], moved, true, changed, msg);
}

/**
 * 缩放物件（等比）：受三重约束——最小 0.3m、最大 4.0m、以及旋转后不得超出底图边界。
 * 已经贴到约束上限时保持原状并返回原因。
 */
export function scaleItem(items: SpaceItem[], id: string, factor: number, map: BaseMap): EditResult {
  const idx = indexOfItem(items, id);
  if (idx < 0) return result(cloneItems(items), null, null, false, false, '未找到要缩放的物件');
  if (!Number.isFinite(factor) || factor <= 0) {
    return result(cloneItems(items), null, items[idx], false, false, '缩放倍数必须大于 0');
  }
  const cur = items[idx];
  // 等比缩放：最短边不小于 0.3m、最长边不大于 4.0m（两个方向同时满足，保证不变形）
  const minScale = Math.max(MIN_ITEM_SIZE / cur.w, MIN_ITEM_SIZE / cur.h);
  const maxScale = Math.min(MAX_ITEM_SIZE / cur.w, MAX_ITEM_SIZE / cur.h);
  let s = factor;
  if (s > maxScale) s = maxScale;
  if (s < minScale) s = minScale;

  // 边界约束：旋转后的包围盒半宽/半高不得超过物件中心到对应墙的距离
  const rad = normalizeRotation(cur.rotation) * Math.PI / 180;
  const absCos = Math.abs(Math.cos(rad));
  const absSin = Math.abs(Math.sin(rad));
  const unitHalfW = (absCos * cur.w + absSin * cur.h) / 2;
  const unitHalfH = (absSin * cur.w + absCos * cur.h) / 2;
  const allowW = Math.min(cur.x, map.width - cur.x) / unitHalfW;
  const allowH = Math.min(cur.y, map.height - cur.y) / unitHalfH;
  const allowedS = Math.min(allowW, allowH);
  let limitedByBoundary = false;
  if (s > allowedS) {
    s = allowedS;
    limitedByBoundary = true;
  }

  if (Math.abs(s - 1) < 0.005) {
    let why = '已到最小尺寸 ' + MIN_ITEM_SIZE.toFixed(1) + ' m';
    if (factor > 1) {
      why = limitedByBoundary ? '已贴近画布边界，无法继续放大' : '已达最大尺寸 ' + MAX_ITEM_SIZE.toFixed(1) + ' m';
    }
    return result(cloneItems(items), cur, cur, false, false, why);
  }

  const next = cloneItem(cur);
  next.w = round2(cur.w * s);
  next.h = round2(cur.h * s);
  if (next.w < MIN_ITEM_SIZE) next.w = MIN_ITEM_SIZE;
  if (next.h < MIN_ITEM_SIZE) next.h = MIN_ITEM_SIZE;
  if (next.w > MAX_ITEM_SIZE) next.w = MAX_ITEM_SIZE;
  if (next.h > MAX_ITEM_SIZE) next.h = MAX_ITEM_SIZE;
  const clamped = clampItemToMap(next, map);
  let msg = '';
  if (s >= maxScale - 1e-9) msg = '已达最大尺寸 ' + MAX_ITEM_SIZE.toFixed(1) + ' m';
  else if (s <= minScale + 1e-9) msg = '已缩至最小尺寸 ' + MIN_ITEM_SIZE.toFixed(1) + ' m';
  else if (limitedByBoundary) msg = '受画布边界限制，已缩放到最大可用尺寸';
  const out = replaceAt(items, idx, clamped.item);
  return result(out, cur, clamped.item, true, true, msg);
}

/** 旋转物件（delta 为角度增量）：旋转后若越界，先尝试平移回画布内；仍放不下则拒绝并保持原角度 */
export function rotateItem(items: SpaceItem[], id: string, delta: number, map: BaseMap): EditResult {
  const idx = indexOfItem(items, id);
  if (idx < 0) return result(cloneItems(items), null, null, false, false, '未找到要旋转的物件');
  if (!Number.isFinite(delta)) {
    return result(cloneItems(items), null, items[idx], false, false, '旋转角度无效');
  }
  const cur = items[idx];
  const next = cloneItem(cur);
  next.rotation = normalizeRotation(cur.rotation + delta);
  if (next.rotation === cur.rotation) {
    return result(cloneItems(items), cur, cur, true, false, '角度没有变化');
  }
  const box = itemAABB(next);
  const width = box.maxX - box.minX;
  const height = box.maxY - box.minY;
  if (width > map.width + 1e-6 || height > map.height + 1e-6) {
    return result(cloneItems(items), cur, cur, false, false,
      '旋转到 ' + next.rotation + '° 后超出画布，已保持原角度');
  }
  const clamped = clampItemToMap(next, map);
  const out = replaceAt(items, idx, clamped.item);
  const msg = clamped.clamped ? '旋转后已自动贴边：' + clamped.info.sides.join('、') : '';
  return result(out, cur, clamped.item, true, true, msg);
}

export function removeItem(items: SpaceItem[], id: string): EditResult {
  const idx = indexOfItem(items, id);
  if (idx < 0) return result(cloneItems(items), null, null, false, false, '未找到要删除的物件');
  const removed = items[idx];
  const out: SpaceItem[] = [];
  for (let i = 0; i < items.length; i++) {
    if (i !== idx) out.push(cloneItem(items[i]));
  }
  return result(out, removed, null, true, true, '已删除「' + removed.name + '」');
}

/** 置顶：z 设为最大 +1 */
export function bringToFront(items: SpaceItem[], id: string): EditResult {
  const idx = indexOfItem(items, id);
  if (idx < 0) return result(cloneItems(items), null, null, false, false, '未找到该物件');
  let maxZ = 0;
  for (let i = 0; i < items.length; i++) {
    if (items[i].z > maxZ) maxZ = items[i].z;
  }
  if (items[idx].z === maxZ) {
    return result(cloneItems(items), items[idx], items[idx], false, false, '「' + items[idx].name + '」已经在最上层');
  }
  const moved = cloneItem(items[idx]);
  moved.z = maxZ + 1;
  return result(replaceAt(items, idx, moved), items[idx], moved, true, true, '已将「' + moved.name + '」置顶');
}

/** 占用的底图面积（㎡，按未旋转面积求和）与占用率 */
export function occupiedArea(items: SpaceItem[]): number {
  let sum = 0;
  for (let i = 0; i < items.length; i++) sum += items[i].w * items[i].h;
  return round2(sum);
}

export function occupiedRatio(items: SpaceItem[], map: BaseMap): number {
  const total = map.width * map.height;
  if (total <= 0) return 0;
  return Math.min(1, occupiedArea(items) / total);
}

// ------------------------------------------------------------------ 撤销 / 重做

export function createHistory(limit: number): HistoryState {
  return { past: [], future: [], limit: limit > 0 ? limit : HISTORY_LIMIT };
}

/** 在修改前调用：把修改前的物件列表压入撤销栈，并清空重做栈 */
export function historyPush(h: HistoryState, before: SpaceItem[]): void {
  h.past.push(cloneItems(before));
  if (h.past.length > h.limit) h.past.shift();
  h.future = [];
}

/** 撤销：返回上一个状态；无可撤销时返回 null */
export function historyUndo(h: HistoryState, current: SpaceItem[]): SpaceItem[] | null {
  if (h.past.length === 0) return null;
  const prev = h.past.pop();
  if (!prev) return null;
  h.future.push(cloneItems(current));
  if (h.future.length > h.limit) h.future.shift();
  return cloneItems(prev);
}

/** 重做：返回被撤销的状态；无可重做时返回 null */
export function historyRedo(h: HistoryState, current: SpaceItem[]): SpaceItem[] | null {
  if (h.future.length === 0) return null;
  const next = h.future.pop();
  if (!next) return null;
  h.past.push(cloneItems(current));
  if (h.past.length > h.limit) h.past.shift();
  return cloneItems(next);
}

// ------------------------------------------------------------------ 方案与持久化

export function emptyDraft(baseId: BaseMapId): DraftState {
  return { planId: '', planName: '', baseId: baseId, items: [], dirty: false };
}

export function defaultSnapshot(): StoreSnapshot {
  return { version: STORE_VERSION, plans: [], draft: emptyDraft('dorm'), savedAt: 0 };
}

export function validatePlanName(raw: string): Validation {
  const name = (raw === null || raw === undefined) ? '' : raw.trim();
  if (name.length === 0) return { ok: false, message: '请先给方案起个名字' };
  if (name.length > PLAN_NAME_MAX) return { ok: false, message: '方案名称不能超过 ' + PLAN_NAME_MAX + ' 个字' };
  return { ok: true, message: name };
}

/**
 * 保存（或更新）当前草稿：
 * - 草稿 planId 命中已有方案 → 覆盖更新并 revision+1；
 * - 否则新建方案（id 形如 plan_<时间戳>，重复时追加序号）。
 */
export function upsertPlan(plans: Plan[], draft: DraftState, now: number): SaveResult {
  const v = validatePlanName(draft.planName);
  if (!v.ok) return { ok: false, plans: plans, plan: null, created: false, error: v.message };
  if (draft.items.length === 0) {
    return { ok: false, plans: plans, plan: null, created: false, error: '画布还是空的，至少添加 1 个物件再保存' };
  }
  const name = v.message;
  let idx = -1;
  for (let i = 0; i < plans.length; i++) {
    if (plans[i].id === draft.planId && draft.planId.length > 0) idx = i;
  }
  const out: Plan[] = [];
  for (let i = 0; i < plans.length; i++) out.push(clonePlan(plans[i]));

  if (idx >= 0) {
    const old = out[idx];
    const updated: Plan = {
      id: old.id, name: name, baseId: draft.baseId, items: cloneItems(draft.items),
      createdAt: old.createdAt, updatedAt: now, revision: old.revision + 1
    };
    out[idx] = updated;
    return { ok: true, plans: out, plan: updated, created: false, error: '' };
  }

  if (out.length >= MAX_PLANS) {
    return { ok: false, plans: plans, plan: null, created: false, error: '方案库已满（最多 ' + MAX_PLANS + ' 份），请先删除旧方案' };
  }
  let id = 'plan_' + now.toString();
  let exists = true;
  let k = 2;
  while (exists) {
    exists = false;
    for (let i = 0; i < out.length; i++) {
      if (out[i].id === id) {
        exists = true;
        break;
      }
    }
    if (exists) {
      id = 'plan_' + now.toString() + '_' + k.toString();
      k++;
    }
  }
  const created: Plan = {
    id: id, name: name, baseId: draft.baseId, items: cloneItems(draft.items),
    createdAt: now, updatedAt: now, revision: 1
  };
  out.push(created);
  return { ok: true, plans: out, plan: created, created: true, error: '' };
}

/** 删除方案；若删的是当前草稿对应的方案，草稿转为未保存状态（物件保留，可另存为新方案） */
export function deletePlan(plans: Plan[], planId: string, draft: DraftState): DeleteResult {
  const out: Plan[] = [];
  let removed: Plan | null = null;
  for (let i = 0; i < plans.length; i++) {
    if (plans[i].id === planId) removed = plans[i];
    else out.push(clonePlan(plans[i]));
  }
  if (!removed) return { plans: out, draft: cloneDraft(draft), deleted: false, message: '方案不存在或已被删除' };
  const nextDraft = cloneDraft(draft);
  if (nextDraft.planId === planId) {
    nextDraft.planId = '';
    nextDraft.dirty = true;
  }
  return { plans: out, draft: nextDraft, deleted: true, message: '已删除方案「' + removed.name + '」' };
}

/** 打开方案继续编辑：拷贝一份进入草稿，后续修改不影响库中存档直到再次保存 */
export function openPlan(plan: Plan): DraftState {
  return {
    planId: plan.id, planName: plan.name, baseId: plan.baseId,
    items: cloneItems(plan.items), dirty: false
  };
}

/** 按底图与名称生成「未命名方案」建议名 */
export function suggestPlanName(map: BaseMap, plans: Plan[]): string {
  const base = map.name;
  let n = 1;
  while (n < 100) {
    const candidate = base + '方案' + (n === 1 ? '' : n.toString());
    let used = false;
    for (let i = 0; i < plans.length; i++) {
      if (plans[i].name === candidate) used = true;
    }
    if (!used && candidate.length <= PLAN_NAME_MAX) return candidate;
    n++;
  }
  return '新方案';
}

export function serializeStore(snapshot: StoreSnapshot): string {
  return JSON.stringify(snapshot);
}

function sanitizeItem(raw: SpaceItem, index: number): SpaceItem | null {
  if (!raw || typeof raw !== 'object') return null;
  const spec = findItemSpec(typeof raw.kind === 'string' ? raw.kind : '');
  if (!spec) return null;
  const x = Number(raw.x);
  const y = Number(raw.y);
  let w = Number(raw.w);
  let h = Number(raw.h);
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
  if (!Number.isFinite(w) || w <= 0) w = spec.w;
  if (!Number.isFinite(h) || h <= 0) h = spec.h;
  w = Math.min(MAX_ITEM_SIZE, Math.max(MIN_ITEM_SIZE, w));
  h = Math.min(MAX_ITEM_SIZE, Math.max(MIN_ITEM_SIZE, h));
  const rot = Number.isFinite(Number(raw.rotation)) ? normalizeRotation(Number(raw.rotation)) : 0;
  const z = Number.isFinite(Number(raw.z)) ? Number(raw.z) : index + 1;
  const id = (typeof raw.id === 'string' && raw.id.length > 0) ? raw.id : 'itm_' + (index + 1).toString();
  return {
    id: id, kind: spec.kind, name: spec.name,
    x: round2(Math.max(0, x)), y: round2(Math.max(0, y)),
    w: round2(w), h: round2(h), rotation: rot, z: Math.floor(z)
  };
}

function sanitizeItems(raw: SpaceItem[], map: BaseMap): SpaceItem[] {
  const out: SpaceItem[] = [];
  if (!Array.isArray(raw)) return out;
  const seen: string[] = [];
  for (let i = 0; i < raw.length; i++) {
    const it = sanitizeItem(raw[i], i);
    if (!it) continue;
    if (seen.indexOf(it.id) >= 0) continue;
    seen.push(it.id);
    out.push(clampItemToMap(it, map).item);
  }
  out.sort((a: SpaceItem, b: SpaceItem) => {
    if (a.z !== b.z) return a.z - b.z;
    return a.id < b.id ? -1 : (a.id > b.id ? 1 : 0);
  });
  for (let i = 0; i < out.length; i++) out[i].z = i + 1;
  return out;
}

function sanitizePlan(raw: Plan, index: number): Plan | null {
  if (!raw || typeof raw !== 'object') return null;
  const baseId: BaseMapId = isValidBaseId(String(raw.baseId)) ? (raw.baseId as BaseMapId) : 'dorm';
  const map = findBaseMap(baseId);
  const name = (typeof raw.name === 'string' && raw.name.trim().length > 0) ? raw.name.trim() : '未命名方案';
  const id = (typeof raw.id === 'string' && raw.id.length > 0) ? raw.id : 'plan_recovered_' + index.toString();
  const created = Number.isFinite(Number(raw.createdAt)) ? Number(raw.createdAt) : 0;
  const updated = Number.isFinite(Number(raw.updatedAt)) ? Number(raw.updatedAt) : created;
  const rev = Number.isFinite(Number(raw.revision)) ? Math.max(1, Math.floor(Number(raw.revision))) : 1;
  return {
    id: id, name: name, baseId: baseId, items: sanitizeItems(raw.items, map),
    createdAt: created, updatedAt: updated, revision: rev
  };
}

function sanitizeDraft(raw: DraftState | null): DraftState {
  if (!raw || typeof raw !== 'object') return emptyDraft('dorm');
  const baseId: BaseMapId = isValidBaseId(String(raw.baseId)) ? (raw.baseId as BaseMapId) : 'dorm';
  const map = findBaseMap(baseId);
  return {
    planId: (typeof raw.planId === 'string') ? raw.planId : '',
    planName: (typeof raw.planName === 'string') ? raw.planName : '',
    baseId: baseId,
    items: sanitizeItems(raw.items, map),
    dirty: raw.dirty === true
  };
}

/**
 * 反序列化并净化存档：
 * - 空串 / 非 JSON / 结构不对 / 版本不符 → ok=false 且返回可用的空白快照（应用不崩溃）；
 * - 未知类型的物件、重复 id、越界坐标、非法尺寸 → 逐项丢弃或修正。
 */
export function deserializeStore(text: string): DecodeResult {
  const fallback = defaultSnapshot();
  if (!text || text.length === 0) {
    return { ok: false, snapshot: fallback, error: '本地还没有存档' };
  }
  let parsed: StoreSnapshot;
  try {
    parsed = JSON.parse(text) as StoreSnapshot;
  } catch (e) {
    return { ok: false, snapshot: fallback, error: '存档内容已损坏，已加载空白画布' };
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    return { ok: false, snapshot: fallback, error: '存档结构无效，已加载空白画布' };
  }
  if (Number(parsed.version) !== STORE_VERSION) {
    return { ok: false, snapshot: fallback, error: '存档版本不受支持（v' + String(parsed.version) + '）' };
  }
  const plans: Plan[] = [];
  if (Array.isArray(parsed.plans)) {
    for (let i = 0; i < parsed.plans.length && plans.length < MAX_PLANS; i++) {
      const p = sanitizePlan(parsed.plans[i], i);
      if (p) plans.push(p);
    }
  }
  const draft = sanitizeDraft(parsed.draft);
  const savedAt = Number.isFinite(Number(parsed.savedAt)) ? Number(parsed.savedAt) : 0;
  return {
    ok: true,
    snapshot: { version: STORE_VERSION, plans: plans, draft: draft, savedAt: savedAt },
    error: ''
  };
}

// ------------------------------------------------------------------ 展示辅助

function pad2(n: number): string {
  return n < 10 ? '0' + n.toString() : n.toString();
}

export function formatTime(ts: number): string {
  if (!Number.isFinite(ts) || ts <= 0) return '—';
  const d = new Date(ts);
  return pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) + ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
}

export function clockTime(ts: number): string {
  if (!Number.isFinite(ts) || ts <= 0) return '—';
  const d = new Date(ts);
  return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
}

/** 草稿状态摘要（顶部状态条与恢复提示使用） */
export function draftSummary(draft: DraftState): string {
  const map = findBaseMap(draft.baseId);
  return map.name + ' · ' + draft.items.length.toString() + ' 个物件';
}

// ------------------------------------------------------------------ 应用内自检

function fmtNum(v: number): string {
  return round2(v).toFixed(2);
}

function testItem(id: string, kind: string, x: number, y: number, w: number, h: number, rotation: number, z: number): SpaceItem {
  const spec = findItemSpec(kind);
  const name = spec ? spec.name : kind;
  return { id: id, kind: kind as ItemKind, name: name, x: x, y: y, w: w, h: h, rotation: rotation, z: z };
}

/**
 * 应用内自检：对同一份引擎函数做断言，返回逐条结果供「自检实验室」页面展示。
 * 覆盖正常、边界、异常三类，与 tests/node 下的自动化测试互为交叉验证。
 */
export function runSelfTest(): TestReport {
  const start = Date.now();
  const cases: TestCase[] = [];
  const add = (group: string, name: string, input: string, expected: string, actual: string): void => {
    cases.push({ group: group, name: name, input: input, expected: expected, actual: actual, pass: expected === actual });
  };
  const map = findBaseMap('dorm');
  const booth = findBaseMap('booth');

  // ---- 正常
  let items: SpaceItem[] = [
    testItem('itm_1', 'desk', 1.0, 1.0, 1.2, 0.6, 0, 1),
    testItem('itm_2', 'chair', 1.3, 1.1, 0.5, 0.5, 0, 2)
  ];
  const hit = hitTest(items, 1.25, 1.05);
  add('正常', '命中检测取最上层物件', '点击 (1.25,1.05)，两物件重叠', 'itm_2', hit ? hit.id : 'null');

  const added = addItem([], 'desk', map);
  const addedOk = added.item !== null && added.item.id === 'itm_1' && isWithinBounds(added.item, map);
  add('正常', '空画布添加书桌自动生成编号', 'addItem([], desk, 宿舍)', 'itm_1 / true', added.item ? added.item.id + ' / ' + addedOk.toString() : 'null');

  const a1 = testItem('a', 'desk', 1.0, 1.0, 1.0, 1.0, 0, 1);
  const a2 = testItem('b', 'desk', 1.5, 1.0, 1.0, 1.0, 0, 2);
  add('正常', '两矩形重叠面积精确计算', '1×1 方块错位 0.5m', '0.50', fmtNum(overlapArea(a1, a2)));

  const conf = findConflicts(items);
  add('正常', '重叠达到阈值判定为冲突', '书桌 1.2×0.6 与座椅 0.5×0.5', '1 处', conf.length.toString() + ' 处');

  const h = createHistory(HISTORY_LIMIT);
  const before: SpaceItem[] = cloneItems(items);
  historyPush(h, before);
  items = moveItem(items, 'itm_1', 3.0, 2.0, map).items;
  const undone = historyUndo(h, items);
  const redone = historyRedo(h, undone ? undone : []);
  add('正常', '撤销与重做还原移动前后位置', '移动书桌到 (3.0,2.0) 后撤销再重做', '1.00→3.00', undone ? fmtNum(undone[0].x) + '→' + (redone ? fmtNum(redone[0].x) : 'null') : 'null');

  const draft: DraftState = { planId: '', planName: '宿舍方案一', baseId: 'dorm', items: cloneItems(items), dirty: true };
  const saved = upsertPlan([], draft, 1000);
  add('正常', '新方案保存入方案库', '命名为「宿舍方案一」，含 2 个物件', '2 / true', saved.ok ? draft.items.length.toString() + ' / ' + saved.created.toString() : saved.error);

  const text = serializeStore({ version: STORE_VERSION, plans: saved.plans, draft: draft, savedAt: 1000 });
  const decoded = deserializeStore(text);
  add('正常', '存档序列化后完整恢复', '序列化 1 份方案后反序列化', 'true/1/宿舍方案一', decoded.ok.toString() + '/' + decoded.snapshot.plans.length.toString() + '/' + decoded.snapshot.plans[0].name);

  // ---- 边界
  const movedLeft = moveItem(cloneItems(items), 'itm_1', -5, 1.0, map);
  add('边界', '向左拖出画布自动贴边', 'moveItem x=-5（书桌宽 1.2）', '0.60 / 已贴边：左墙', movedLeft.item ? fmtNum(movedLeft.item.x) + ' / ' + movedLeft.message.replace('书桌 ', '') : 'null');

  const atEdge = moveItem([testItem('a', 'chair', 0.25, 0.25, 0.5, 0.5, 0, 1)], 'a', 0.25, 0.25, map);
  add('边界', '恰好贴墙不算越界', '座椅 0.5×0.5 中心 (0.25,0.25)', 'false', boundaryOverflow(atEdge.item ? atEdge.item : testItem('a', 'chair', 0.25, 0.25, 0.5, 0.5, 0, 1), map).hit.toString());

  const big = scaleItem([testItem('a', 'desk', 4.0, 2.5, 1.2, 0.6, 0, 1)], 'a', 10, findBaseMap('studio'));
  add('边界', '放大受最大尺寸 4.0m 约束', '书桌 1.2m ×10 倍（活动教室中心）', '4.00', big.item ? fmtNum(big.item.w) : 'null');

  const small = scaleItem([testItem('a', 'desk', 3, 2, 1.2, 0.6, 0, 1)], 'a', 0.01, map);
  add('边界', '缩小受最短边 0.3m 约束', '书桌 1.2×0.6 ×0.01 倍', '0.60×0.30', small.item ? fmtNum(small.item.w) + '×' + fmtNum(small.item.h) : 'null');

  const tinyA = testItem('a', 'desk', 1.0, 1.0, 1.0, 1.0, 0, 1);
  const tinyB = testItem('b', 'desk', 1.985, 1.0, 1.0, 1.0, 0, 2);
  add('边界', '轻微搭边 0.015㎡ 不计冲突', '重叠 0.015m × 1.0m < 阈值 0.02', '0', findConflicts([tinyA, tinyB]).length.toString());

  const touchA = testItem('a', 'desk', 0.5, 0.5, 1.0, 1.0, 0, 1);
  const touchB = testItem('b', 'desk', 1.5, 0.5, 1.0, 1.0, 0, 2);
  add('边界', '边对边紧贴面积为零不冲突', '两 1×1 方块中心距 1.0', '0.00 / 0', fmtNum(overlapArea(touchA, touchB)) + ' / ' + findConflicts([touchA, touchB]).length.toString());

  const longName = validatePlanName('一二三四五六七八九十一二三四五六七八九');
  add('边界', '方案名 19 字超限被拒', '19 个汉字', 'false / 方案名称不能超过 18 个字', longName.ok.toString() + ' / ' + longName.message);

  // ---- 异常
  const bad = deserializeStore('{not valid json');
  add('异常', '损坏存档安全降级', '"{not valid json"', 'false / 1 份空白', bad.ok.toString() + ' / ' + (bad.snapshot.plans.length === 0 ? '1 份空白' : '残留'));

  const dirtyJson = '{"version":1,"plans":[{"id":"p1","name":"脏数据","baseId":"dorm","createdAt":1,"updatedAt":1,"revision":1,"items":[{"id":"x1","kind":"ufo","x":1,"y":1,"w":1,"h":1,"rotation":0,"z":1},{"id":"x2","kind":"desk","x":-9,"y":1.5,"w":1.2,"h":0.6,"rotation":0,"z":2}]}],"draft":null,"savedAt":1}';
  const cleaned = deserializeStore(dirtyJson);
  add('异常', '未知物件被丢弃、越界物件被拉回', '混入 kind=ufo 与 x=-9 的书桌', '1 / 0.60', cleaned.snapshot.plans.length > 0 && cleaned.snapshot.plans[0].items.length === 1 ? cleaned.snapshot.plans[0].items.length.toString() + ' / ' + fmtNum(cleaned.snapshot.plans[0].items[0].x) : 'null');

  const missing = moveItem(items, 'itm_999', 1, 1, map);
  add('异常', '移动不存在的物件返回失败', 'moveItem id=itm_999', 'false / 未找到要移动的物件', missing.ok.toString() + ' / ' + missing.message);

  const emptySave = upsertPlan([], { planId: '', planName: '空方案', baseId: 'dorm', items: [], dirty: true }, 2000);
  add('异常', '空画布保存被拦截', 'items=[]，名称合法', '画布还是空的，至少添加 1 个物件再保存', emptySave.error);

  const tooWide = rotateItem([testItem('a', 'board', 2.0, 1.5, 3.8, 0.2, 0, 1)], 'a', 90, booth);
  add('异常', '旋转后超出画布则保持原角度', '3.8×0.2 展板在 4×3 展位旋转 90°', 'false / 0', tooWide.ok.toString() + ' / ' + (tooWide.item ? tooWide.item.rotation.toString() : 'null'));

  const zero = scaleItem([testItem('a', 'desk', 3, 2, 1.2, 0.6, 0, 1)], 'a', 0, map);
  add('异常', '缩放倍率为 0 被拒绝', 'factor=0', '缩放倍数必须大于 0', zero.message);

  let full: Plan[] = [];
  for (let i = 0; i < MAX_PLANS; i++) {
    full.push({ id: 'p' + i.toString(), name: '方案' + i.toString(), baseId: 'dorm', items: [testItem('a', 'chair', 1, 1, 0.5, 0.5, 0, 1)], createdAt: i, updatedAt: i, revision: 1 });
  }
  const overflow = upsertPlan(full, { planId: '', planName: '第21份', baseId: 'dorm', items: [testItem('b', 'chair', 2, 2, 0.5, 0.5, 0, 1)], dirty: true }, 3000);
  add('异常', '方案库满 20 份拒绝新增', '已有 20 份再保存新方案', 'false / 方案库已满（最多 20 份），请先删除旧方案', overflow.ok.toString() + ' / ' + overflow.error);

  let passed = 0;
  let normal = 0;
  let boundary = 0;
  let exception = 0;
  for (let i = 0; i < cases.length; i++) {
    if (cases[i].pass) passed++;
    if (cases[i].group === '正常') normal++;
    else if (cases[i].group === '边界') boundary++;
    else exception++;
  }
  return {
    total: cases.length, passed: passed, failed: cases.length - passed,
    normal: normal, boundary: boundary, exception: exception,
    cases: cases, durationMs: Date.now() - start
  };
}
