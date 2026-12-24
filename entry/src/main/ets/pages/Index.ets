import { common } from '@kit.AbilityKit';
import {
  BaseMap, BaseMapId, ItemSpec, SpaceItem, Conflict, Plan, DraftState, StoreSnapshot,
  TestCase, HistoryState,
  getBaseMaps, findBaseMap, findItemSpec, getItemSpecs,
  addItem, moveItem, scaleItem, rotateItem, removeItem, bringToFront,
  cloneItems, sortByZ, itemCorners, hitTest, findConflicts, conflictIdSet,
  occupiedRatio,
  createHistory, historyPush, historyUndo, historyRedo, HISTORY_LIMIT,
  upsertPlan, deletePlan, openPlan,
  suggestPlanName, serializeStore, deserializeStore, runSelfTest,
  formatTime, clockTime,
  STORE_VERSION, MAX_PLANS, PLAN_NAME_MAX
} from '../domain/SpaceEngine';
import { StorageService } from '../repository/StorageService';

// ---- 视觉令牌：暖纸色底 + 墨色文字 + 陶土橙强调色 ----
const C_BG: string = '#F4F0E8';
const C_SURFACE: string = '#FFFDF8';
const C_INK: string = '#22272E';
const C_SUB: string = '#767C86';
const C_LINE: string = '#E6DFD2';
const C_ACCENT: string = '#B5532F';
const C_ACCENT_SOFT: string = '#F7E4D8';
const C_SAGE: string = '#3F7A64';
const C_SAGE_SOFT: string = '#E2EFE9';
const C_DANGER: string = '#B8372A';
const C_DANGER_SOFT: string = '#FBE5E1';
const C_AMBER: string = '#956515';
const C_AMBER_SOFT: string = '#FBF0D9';
const C_INK_SOFT: string = '#EEF0F3';

@Entry
@Component
struct Index {
  // ---- 草稿态（造物台） ----
  @State planId: string = '';
  @State planName: string = '';
  @State baseId: BaseMapId = 'dorm';
  @State items: SpaceItem[] = [];
  @State draftDirty: boolean = false;
  @State selectedId: string = '';
  @State conflicts: Conflict[] = [];
  @State conflictIds: string[] = [];
  // ---- 方案库 / 存档 ----
  @State plans: Plan[] = [];
  @State planNotice: string = '';
  @State savedAt: number = 0;
  @State banner: string = '';
  @State bannerType: string = 'info';
  // ---- 页面与反馈 ----
  @State currentTab: number = 0;
  @State statusMsg: string = '点击下方物件即可放入画布';
  @State statusType: string = 'info';
  @State showBaseSheet: boolean = false;
  @State canvasW: number = 340;
  @State undoCount: number = 0;
  @State redoCount: number = 0;
  // ---- 自检实验室 ----
  @State reportDone: boolean = false;
  @State reportCases: TestCase[] = [];
  @State reportTotal: number = 0;
  @State reportPassed: number = 0;
  @State reportFailed: number = 0;
  @State reportNormal: number = 0;
  @State reportBoundary: number = 0;
  @State reportException: number = 0;
  @State reportMs: number = 0;
  @State reportAt: number = 0;

  // ---- 非响应式内部状态 ----
  private cv: CanvasRenderingContext2D = new CanvasRenderingContext2D(new RenderingContextSettings(true));
  private tabsController: TabsController = new TabsController();
  private cvReady: boolean = false;
  private history: HistoryState = createHistory(HISTORY_LIMIT);
  private dragId: string = '';
  private dragStartX: number = 0;
  private dragStartY: number = 0;
  private dragMoved: boolean = false;
  private dragBefore: SpaceItem[] = [];
  private dragEdge: string = '';
  private saving: boolean = false;
  private pendingSave: boolean = false;
  private saveTimer: number = -1;
  private restored: boolean = false;

  // ============================================================ 生命周期

  async aboutToAppear(): Promise<void> {
    const ctx = getContext(this) as common.Context;
    const storage = StorageService.getInstance();
    const ready = await storage.init(ctx);
    const map = findBaseMap('dorm');
    if (!ready) {
      this.planName = suggestPlanName(map, []);
      this.banner = '本地存储初始化失败：当前为临时画布，修改可能无法保存';
      this.bannerType = 'warn';
      this.refreshDerived();
      return;
    }
    const text = await storage.load();
    const decoded = deserializeStore(text);
    if (decoded.ok) {
      this.applySnapshot(decoded.snapshot);
      this.banner = this.buildRestoreBanner(decoded.snapshot);
      this.bannerType = 'ok';
      this.restored = true;
    } else {
      if (text.length === 0) {
        this.planName = suggestPlanName(map, []);
        this.banner = '首次使用：已准备空白画布（宿舍四人间），摆好后点「保存」';
        this.bannerType = 'info';
      } else {
        this.planName = suggestPlanName(map, []);
        this.banner = decoded.error + '，已加载空白画布';
        this.bannerType = 'warn';
      }
      this.refreshDerived();
    }
    this.resetHistory();
    setTimeout(() => { this.drawCanvas(); }, 80);
  }

  aboutToDisappear(): void {
    if (this.saveTimer >= 0) {
      clearTimeout(this.saveTimer);
      this.saveTimer = -1;
    }
    this.saveNow();
  }

  onPageHide(): void {
    this.saveNow();
  }

  private applySnapshot(snap: StoreSnapshot): void {
    this.plans = snap.plans;
    this.planId = snap.draft.planId;
    this.baseId = snap.draft.baseId;
    this.items = snap.draft.items;
    this.draftDirty = snap.draft.dirty;
    this.savedAt = snap.savedAt;
    let name = snap.draft.planName;
    if (name.length === 0 && this.items.length === 0) {
      name = suggestPlanName(findBaseMap(this.baseId), snap.plans);
    }
    this.planName = name;
    this.selectedId = '';
    this.refreshDerived();
  }

  private buildRestoreBanner(snap: StoreSnapshot): string {
    const timeText = formatTime(snap.savedAt);
    if (snap.draft.items.length > 0) {
      let text = '已恢复上次编辑：草稿「' + this.planName + '」' + snap.draft.items.length.toString() + ' 个物件';
      if (snap.plans.length > 0) text += '，方案库 ' + snap.plans.length.toString() + ' 份';
      return text + '（保存于 ' + timeText + '）';
    }
    if (snap.plans.length > 0) {
      return '已恢复方案库 ' + snap.plans.length.toString() + ' 份（保存于 ' + timeText + '），当前为空白画布';
    }
    return '本地存档为空，已准备空白画布';
  }

  // ============================================================ 持久化

  private buildSnapshot(): StoreSnapshot {
    const draft: DraftState = {
      planId: this.planId,
      planName: this.planName,
      baseId: this.baseId,
      items: this.items,
      dirty: this.draftDirty
    };
    return { version: STORE_VERSION, plans: this.plans, draft: draft, savedAt: Date.now() };
  }

  /** 串行化写入：写入期间又有新改动时，本轮结束后自动再写一次最新快照 */
  private async saveNow(): Promise<void> {
    if (this.saving) {
      this.pendingSave = true;
      return;
    }
    this.saving = true;
    let okAll = true;
    try {
      let keepGoing = true;
      while (keepGoing) {
        this.pendingSave = false;
        const snap = this.buildSnapshot();
        const text = serializeStore(snap);
        const ok = await StorageService.getInstance().save(text, snap.savedAt);
        if (!ok) {
          okAll = false;
          break;
        }
        this.savedAt = snap.savedAt;
        keepGoing = this.pendingSave;
      }
    } finally {
      this.saving = false;
    }
    if (!okAll) {
      this.banner = '存档写入失败：本地存储暂不可用，当前修改仅在内存中';
      this.bannerType = 'warn';
    }
  }

  private scheduleSave(): void {
    if (this.saveTimer >= 0) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => {
      this.saveTimer = -1;
      this.saveNow();
    }, 350);
  }

  // ============================================================ 派生状态

  private map(): BaseMap {
    return findBaseMap(this.baseId);
  }

  private canvasH(): number {
    const m = this.map();
    return this.canvasW * m.height / m.width;
  }

  private scalePx(): number {
    return this.canvasW / this.map().width;
  }

  private refreshDerived(): void {
    this.conflicts = findConflicts(this.items);
    this.conflictIds = conflictIdSet(this.conflicts);
  }

  private syncHistory(): void {
    this.undoCount = this.history.past.length;
    this.redoCount = this.history.future.length;
  }

  private resetHistory(): void {
    this.history = createHistory(HISTORY_LIMIT);
    this.syncHistory();
  }

  private setStatus(msg: string, type: string): void {
    this.statusMsg = msg;
    this.statusType = type;
  }

  private selected(): SpaceItem | null {
    for (let i = 0; i < this.items.length; i++) {
      if (this.items[i].id === this.selectedId) return this.items[i];
    }
    return null;
  }

  private selectedLabel(): string {
    const s = this.selected();
    if (!s) return '没有选中物件';
    return '已选「' + s.name + '」' + s.w.toFixed(2) + '×' + s.h.toFixed(2) + 'm · ' + s.rotation + '° · 第' + s.z + '层';
  }

  private ratioPercent(): number {
    return Math.round(occupiedRatio(this.items, this.map()) * 100);
  }

  private saveLabel(): string {
    if (this.plans.length === 0 && this.savedAt === 0) return '尚未保存';
    if (this.draftDirty) return '有改动 · 自动保存中';
    if (this.planId.length > 0) return '已保存 ' + clockTime(this.savedAt);
    return '草稿已自动保存';
  }

  private saveDotColor(): string {
    if (this.draftDirty) return C_AMBER;
    if (this.savedAt === 0) return '#B9BEC6';
    return C_SAGE;
  }

  private itemBg(kind: string): string {
    const spec = findItemSpec(kind);
    return spec ? spec.tint : '#EEEEEE';
  }

  private itemColor(kind: string): string {
    const spec = findItemSpec(kind);
    return spec ? spec.color : '#555555';
  }

  private itemShort(kind: string): string {
    const spec = findItemSpec(kind);
    return spec ? spec.short : '?';
  }

  private thumbScale(baseId: string): number {
    return 92 / findBaseMap(baseId).width;
  }

  private thumbH(baseId: string): number {
    const m = findBaseMap(baseId);
    return 92 * m.height / m.width;
  }

  private planConflictCount(p: Plan): number {
    return findConflicts(p.items).length;
  }

  private statusColor(): string {
    if (this.statusType === 'ok') return C_SAGE;
    if (this.statusType === 'warn') return C_AMBER;
    if (this.statusType === 'error') return C_DANGER;
    return C_SUB;
  }

  private bannerBg(): string {
    if (this.bannerType === 'ok') return C_SAGE_SOFT;
    if (this.bannerType === 'warn') return C_AMBER_SOFT;
    return '#ECE9E2';
  }

  private bannerFg(): string {
    if (this.bannerType === 'ok') return C_SAGE;
    if (this.bannerType === 'warn') return C_AMBER;
    return C_INK;
  }

  // ============================================================ 画布绘制

  private drawCanvas(): void {
    if (!this.cvReady) return;
    const map = this.map();
    const w = this.canvasW;
    const h = this.canvasH();
    const s = w / map.width;
    const ctx = this.cv;
    ctx.clearRect(0, 0, w, h);
    // 地面
    ctx.fillStyle = '#FBF8F1';
    ctx.fillRect(0, 0, w, h);
    // 网格
    ctx.strokeStyle = '#EDE7DA';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let gx = map.grid; gx < map.width - 1e-6; gx += map.grid) {
      ctx.moveTo(gx * s, 0);
      ctx.lineTo(gx * s, h);
    }
    for (let gy = map.grid; gy < map.height - 1e-6; gy += map.grid) {
      ctx.moveTo(0, gy * s);
      ctx.lineTo(w, gy * s);
    }
    ctx.stroke();
    // 墙体
    ctx.strokeStyle = '#2B3138';
    ctx.lineWidth = 4;
    ctx.lineJoin = 'miter';
    ctx.strokeRect(2, 2, w - 4, h - 4);
    // 窗 / 背景墙：覆盖在墙体之上，用蓝色线段表示
    const winY = map.windowY === 0 ? 2.5 : h - 2.5;
    ctx.strokeStyle = '#5B8DB8';
    ctx.lineWidth = 4;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(map.windowX * s, winY);
    ctx.lineTo((map.windowX + map.windowW) * s, winY);
    ctx.stroke();
    ctx.strokeStyle = '#FBF8F1';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(map.windowX * s + 2, winY);
    ctx.lineTo((map.windowX + map.windowW) * s - 2, winY);
    ctx.stroke();
    // 门洞：擦掉一段墙体并画 90° 开门弧
    const doorEdgeY = map.doorY === 0 ? 2 : h - 2;
    ctx.strokeStyle = '#FBF8F1';
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.moveTo(map.doorX * s, doorEdgeY);
    ctx.lineTo((map.doorX + map.doorW) * s, doorEdgeY);
    ctx.stroke();
    ctx.strokeStyle = '#B08968';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    if (map.doorY === 0) {
      ctx.arc(map.doorX * s, doorEdgeY, map.doorW * s, 0, Math.PI / 2, false);
    } else {
      ctx.arc(map.doorX * s, doorEdgeY, map.doorW * s, -Math.PI / 2, 0, false);
    }
    ctx.stroke();
    // 门 / 窗标签
    ctx.fillStyle = '#9A8F7E';
    ctx.font = '10px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const labelY = map.doorY === 0 ? 14 : h - 14;
    ctx.fillText('门', (map.doorX + map.doorW / 2) * s, labelY);
    const winLabelY = map.windowY === 0 ? 16 : h - 16;
    ctx.fillText(map.wallLabel, (map.windowX + map.windowW / 2) * s, map.windowY === 0 ? winLabelY + 2 : winLabelY - 2);

    // 物件（按 z 升序绘制）
    const ordered = sortByZ(this.items);
    for (let i = 0; i < ordered.length; i++) {
      const it = ordered[i];
      const pts = itemCorners(it);
      const isSel = it.id === this.selectedId;
      const isConflict = this.conflictIds.indexOf(it.id) >= 0;
      ctx.beginPath();
      ctx.moveTo(pts[0].x * s, pts[0].y * s);
      for (let k = 1; k < pts.length; k++) ctx.lineTo(pts[k].x * s, pts[k].y * s);
      ctx.closePath();
      ctx.fillStyle = isConflict ? '#F6C7BE' : this.itemBg(it.kind);
      ctx.fill();
      ctx.lineJoin = 'round';
      ctx.lineWidth = isSel ? 3 : 2;
      ctx.strokeStyle = isConflict ? C_DANGER : (isSel ? '#1F2933' : this.itemColor(it.kind));
      ctx.stroke();
      // 选中态：四角控制点
      if (isSel) {
        for (let k = 0; k < pts.length; k++) {
          ctx.beginPath();
          ctx.arc(pts[k].x * s, pts[k].y * s, 4.5, 0, Math.PI * 2);
          ctx.fillStyle = '#FFFFFF';
          ctx.fill();
          ctx.lineWidth = 2;
          ctx.strokeStyle = C_ACCENT;
          ctx.stroke();
        }
      }
      // 物件单字标识
      ctx.fillStyle = isConflict ? C_DANGER : this.itemColor(it.kind);
      ctx.font = 'bold ' + (it.w * s > 32 ? 14 : 11) + 'px sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(this.itemShort(it.kind), it.x * s, it.y * s);
    }
  }

  // ============================================================ 画布触摸交互

  private onCanvasTouch(event: TouchEvent): void {
    if (event.touches.length === 0) return;
    const map = this.map();
    const s = this.scalePx();
    const tx = event.touches[0].x / s;
    const ty = event.touches[0].y / s;
    if (event.type === TouchType.Down) {
      const hit = hitTest(this.items, tx, ty);
      this.dragMoved = false;
      this.dragEdge = '';
      if (hit) {
        this.selectedId = hit.id;
        this.dragId = hit.id;
        this.dragStartX = tx - hit.x;
        this.dragStartY = ty - hit.y;
        this.dragBefore = cloneItems(this.items);
        this.setStatus('已选中「' + hit.name + '」，按住拖动可调整位置', 'info');
      } else {
        this.selectedId = '';
        this.dragId = '';
        this.setStatus('已取消选中', 'info');
      }
      this.drawCanvas();
      return;
    }
    if (event.type === TouchType.Move) {
      if (this.dragId.length === 0) return;
      const res = moveItem(this.items, this.dragId, tx - this.dragStartX, ty - this.dragStartY, map);
      if (res.ok && res.item) {
        if (res.changed) this.dragMoved = true;
        this.items = res.items;
        this.draftDirty = true;
        this.refreshDerived();
        if (res.message.length > 0) {
          this.dragEdge = res.message;
          this.setStatus(res.message, 'warn');
        } else {
          this.dragEdge = '';
          this.setStatus('拖动中 · 位置 ' + res.item.x.toFixed(2) + ', ' + res.item.y.toFixed(2) + ' m', 'info');
        }
        this.drawCanvas();
      }
      return;
    }
    if (event.type === TouchType.Up || event.type === TouchType.Cancel) {
      if (this.dragId.length > 0 && this.dragMoved) {
        historyPush(this.history, this.dragBefore);
        this.syncHistory();
        this.dragMoved = false;
        if (this.dragEdge.length > 0) {
          this.setStatus(this.dragEdge + '，已停在 (' + this.posOf(this.dragId) + ')', 'warn');
        } else {
          this.setStatus('已移动「' + this.nameOf(this.dragId) + '」到 (' + this.posOf(this.dragId) + ')', 'ok');
        }
        this.dragEdge = '';
        this.saveNow();
      }
      this.dragId = '';
      this.drawCanvas();
    }
  }

  private nameOf(id: string): string {
    for (let i = 0; i < this.items.length; i++) {
      if (this.items[i].id === id) return this.items[i].name;
    }
    return '';
  }

  private posOf(id: string): string {
    for (let i = 0; i < this.items.length; i++) {
      if (this.items[i].id === id) return this.items[i].x.toFixed(2) + ', ' + this.items[i].y.toFixed(2);
    }
    return '';
  }

  // ============================================================ 业务操作

  private onAddKind(kind: string): void {
    const before = cloneItems(this.items);
    const res = addItem(this.items, kind, this.map());
    if (!res.ok || !res.item) {
      this.setStatus(res.message, 'error');
      return;
    }
    historyPush(this.history, before);
    this.syncHistory();
    this.items = res.items;
    this.selectedId = res.item.id;
    this.draftDirty = true;
    this.refreshDerived();
    this.setStatus(res.message, res.free ? 'ok' : 'warn');
    this.drawCanvas();
    this.saveNow();
  }

  private onScale(factor: number): void {
    if (this.selectedId.length === 0) return;
    const before = cloneItems(this.items);
    const res = scaleItem(this.items, this.selectedId, factor, this.map());
    if (!res.ok) {
      this.setStatus(res.message, 'warn');
      return;
    }
    historyPush(this.history, before);
    this.syncHistory();
    this.items = res.items;
    this.draftDirty = true;
    this.refreshDerived();
    const s = res.item;
    if (res.message.length > 0) {
      this.setStatus(res.message, 'ok');
    } else if (s) {
      this.setStatus('已' + (factor > 1 ? '放大' : '缩小') + '「' + s.name + '」至 ' + s.w.toFixed(2) + '×' + s.h.toFixed(2) + ' m', 'ok');
    }
    this.drawCanvas();
    this.saveNow();
  }

  private onRotate(delta: number): void {
    if (this.selectedId.length === 0) return;
    const before = cloneItems(this.items);
    const res = rotateItem(this.items, this.selectedId, delta, this.map());
    if (!res.ok) {
      this.setStatus(res.message, 'warn');
      return;
    }
    historyPush(this.history, before);
    this.syncHistory();
    this.items = res.items;
    this.draftDirty = true;
    this.refreshDerived();
    const s = res.item;
    if (res.message.length > 0) {
      this.setStatus(res.message, 'ok');
    } else if (s) {
      this.setStatus('「' + s.name + '」已旋转到 ' + s.rotation + '°', 'ok');
    }
    this.drawCanvas();
    this.saveNow();
  }

  private onFront(): void {
    if (this.selectedId.length === 0) return;
    const before = cloneItems(this.items);
    const res = bringToFront(this.items, this.selectedId);
    if (!res.changed) {
      this.setStatus(res.message, 'info');
      return;
    }
    historyPush(this.history, before);
    this.syncHistory();
    this.items = res.items;
    this.draftDirty = true;
    this.refreshDerived();
    this.setStatus(res.message, 'ok');
    this.drawCanvas();
    this.saveNow();
  }

  private onDelete(): void {
    if (this.selectedId.length === 0) return;
    const before = cloneItems(this.items);
    const res = removeItem(this.items, this.selectedId);
    if (!res.ok) {
      this.setStatus(res.message, 'warn');
      return;
    }
    historyPush(this.history, before);
    this.syncHistory();
    this.items = res.items;
    this.selectedId = '';
    this.draftDirty = true;
    this.refreshDerived();
    this.setStatus(res.message + '，可撤销恢复', 'ok');
    this.drawCanvas();
    this.saveNow();
  }

  private onUndo(): void {
    const prev = historyUndo(this.history, this.items);
    if (!prev) {
      this.setStatus('没有可以撤销的操作', 'warn');
      return;
    }
    this.items = prev;
    this.draftDirty = true;
    this.ensureSelectionValid();
    this.syncHistory();
    this.refreshDerived();
    this.setStatus('已撤销一步' + (this.undoCount > 0 ? '，还可撤销 ' + this.undoCount + ' 步' : ''), 'ok');
    this.drawCanvas();
    this.saveNow();
  }

  private onRedo(): void {
    const next = historyRedo(this.history, this.items);
    if (!next) {
      this.setStatus('没有可以重做的操作', 'warn');
      return;
    }
    this.items = next;
    this.draftDirty = true;
    this.ensureSelectionValid();
    this.syncHistory();
    this.refreshDerived();
    this.setStatus('已重做一步' + (this.redoCount > 0 ? '，还可重做 ' + this.redoCount + ' 步' : ''), 'ok');
    this.drawCanvas();
    this.saveNow();
  }

  private ensureSelectionValid(): void {
    if (this.selectedId.length === 0) return;
    let found = false;
    for (let i = 0; i < this.items.length; i++) {
      if (this.items[i].id === this.selectedId) found = true;
    }
    if (!found) this.selectedId = '';
  }

  private onSave(): void {
    const draft: DraftState = {
      planId: this.planId, planName: this.planName, baseId: this.baseId,
      items: this.items, dirty: this.draftDirty
    };
    const res = upsertPlan(this.plans, draft, Date.now());
    if (!res.ok || !res.plan) {
      this.setStatus(res.error, 'error');
      return;
    }
    const p = res.plan;
    this.plans = res.plans;
    this.planId = p.id;
    this.planName = p.name;
    this.draftDirty = false;
    this.savedAt = p.updatedAt;
    this.banner = '';
    if (res.created) {
      this.setStatus('已保存为新方案「' + p.name + '」，方案库共 ' + res.plans.length + ' 份', 'ok');
    } else {
      this.setStatus('已更新方案「' + p.name + '」· 修订 v' + p.revision, 'ok');
    }
    this.saveNow();
  }

  private nextCopyName(): string {
    const raw = this.planName.trim();
    const base = raw.length > 0 ? raw : (this.map().name + '方案');
    const trimmed = base.length > 10 ? base.substring(0, 10) : base;
    let candidate = trimmed + '·副本';
    let k = 2;
    while (candidate.length > PLAN_NAME_MAX || this.planNameExists(candidate)) {
      candidate = trimmed + '·副本' + k;
      k++;
    }
    return candidate;
  }

  private planNameExists(name: string): boolean {
    for (let i = 0; i < this.plans.length; i++) {
      if (this.plans[i].name === name) return true;
    }
    return false;
  }

  private onSaveAs(): void {
    if (this.items.length === 0) {
      this.setStatus('画布还是空的，至少添加 1 个物件再另存', 'error');
      return;
    }
    this.planId = '';
    this.planName = this.nextCopyName();
    this.onSave();
  }

  private onChooseBase(mapId: BaseMapId): void {
    if (this.draftDirty && this.items.length > 0) {
      this.showBaseSheet = false;
      this.setStatus('当前草稿尚未保存，请先点「保存」；已保存的方案可在方案库查看', 'warn');
      return;
    }
    const map = findBaseMap(mapId);
    this.baseId = mapId;
    this.planId = '';
    this.planName = suggestPlanName(map, this.plans);
    this.items = [];
    this.selectedId = '';
    this.draftDirty = false;
    this.showBaseSheet = false;
    this.resetHistory();
    this.refreshDerived();
    this.setStatus('已切换到「' + map.name + '」，开始一份新方案', 'ok');
    setTimeout(() => { this.drawCanvas(); }, 60);
    this.saveNow();
  }

  private onOpenPlan(p: Plan): void {
    const d = openPlan(p);
    this.planId = d.planId;
    this.planName = d.planName;
    this.baseId = d.baseId;
    this.items = d.items;
    this.draftDirty = false;
    this.selectedId = '';
    this.banner = '';
    this.planNotice = '';
    this.resetHistory();
    this.refreshDerived();
    this.currentTab = 0;
    this.tabsController.changeIndex(0);
    this.setStatus('已打开「' + p.name + '」· 修订 v' + p.revision + '，可继续编辑', 'ok');
    this.saveNow();
    setTimeout(() => { this.drawCanvas(); }, 80);
  }

  private askDeletePlan(p: Plan): void {
    AlertDialog.show({
      title: '删除方案',
      message: '确定删除「' + p.name + '」吗？删除后无法恢复，正在编辑的草稿会保留为未保存状态。',
      autoCancel: true,
      alignment: DialogAlignment.Center,
      primaryButton: {
        value: '取消',
        action: () => {
          this.planNotice = '已取消删除';
        }
      },
      secondaryButton: {
        value: '删除',
        fontColor: C_DANGER,
        action: () => {
          const res = deletePlan(this.plans, p.id, this.draftObject());
          this.plans = res.plans;
          if (res.deleted) {
            if (this.planId === p.id) {
              this.planId = '';
              this.draftDirty = true;
            }
            this.savedAt = Date.now();
            this.planNotice = res.message + '，共剩余 ' + res.plans.length + ' 份';
            this.setStatus(res.message + '，共剩余 ' + res.plans.length + ' 份', 'ok');
            this.saveNow();
          } else {
            this.planNotice = res.message;
            this.setStatus(res.message, 'warn');
          }
        }
      }
    });
  }

  private draftObject(): DraftState {
    return {
      planId: this.planId, planName: this.planName, baseId: this.baseId,
      items: this.items, dirty: this.draftDirty
    };
  }

  private onNameChange(value: string): void {
    if (this.planName === value) return;
    this.planName = value;
    if (this.items.length > 0) this.draftDirty = true;
    this.scheduleSave();
  }

  private runSelfCheck(): void {
    const report = runSelfTest();
    this.reportCases = report.cases;
    this.reportTotal = report.total;
    this.reportPassed = report.passed;
    this.reportFailed = report.failed;
    this.reportNormal = report.normal;
    this.reportBoundary = report.boundary;
    this.reportException = report.exception;
    this.reportMs = report.durationMs;
    this.reportAt = Date.now();
    this.reportDone = true;
  }

  // ============================================================ 界面片段

  @Builder
  TabItem(title: string, idx: number, badge: string) {
    Column({ space: 3 }) {
      Text(title)
        .fontSize(13)
        .fontWeight(this.currentTab === idx ? FontWeight.Bold : FontWeight.Normal)
        .fontColor(this.currentTab === idx ? C_ACCENT : C_SUB)
      if (badge.length > 0) {
        Text(badge)
          .fontSize(9)
          .fontColor(this.currentTab === idx ? C_ACCENT : '#9AA0A8')
      } else {
        Text(' ')
          .fontSize(9)
      }
    }
    .width('100%')
    .height('100%')
    .justifyContent(FlexAlign.Center)
  }

  @Builder
  EditorTab() {
    Column() {
      // ---- 顶部标题 + 存档状态 ----
      Row() {
        Column() {
          Text('空间造物局')
            .fontSize(23)
            .fontWeight(FontWeight.Bold)
            .fontColor(C_INK)
          Text('在二维画布上摆一摆，把空间变成你想要的样子')
            .fontSize(11)
            .fontColor(C_SUB)
            .margin({ top: 2 })
        }
        .alignItems(HorizontalAlign.Start)

        Blank()

        Row({ space: 5 }) {
          Text('●')
            .fontSize(8)
            .fontColor(this.saveDotColor())
          Text(this.saveLabel())
            .fontSize(10.5)
            .fontColor(C_SUB)
        }
        .padding({ left: 8, right: 8, top: 5, bottom: 5 })
        .backgroundColor('#EBE7DE')
        .borderRadius(10)
      }
      .width('100%')
      .alignItems(VerticalAlign.Center)

      // ---- 恢复/提示横幅 ----
      if (this.banner.length > 0) {
        Row() {
          Text(this.banner)
            .fontSize(11)
            .fontColor(this.bannerFg())
            .maxLines(2)
            .textOverflow({ overflow: TextOverflow.Ellipsis })
        }
        .width('100%')
        .padding({ left: 10, right: 10, top: 7, bottom: 7 })
        .backgroundColor(this.bannerBg())
        .borderRadius(10)
        .margin({ top: 8 })
      }

      // ---- 方案名 + 保存 / 另存 ----
      Row({ space: 6 }) {
        TextInput({ text: this.planName, placeholder: '给方案起个名字' })
          .layoutWeight(1)
          .height(38)
          .fontSize(14)
          .fontColor(C_INK)
          .placeholderColor('#A8ADB5')
          .backgroundColor(C_SURFACE)
          .borderRadius(10)
          .padding({ left: 12, right: 8 })
          .maxLength(PLAN_NAME_MAX)
          .onChange((value: string) => { this.onNameChange(value); })
        Text('保存')
          .fontSize(14)
          .fontWeight(FontWeight.Medium)
          .fontColor('#FFFFFF')
          .textAlign(TextAlign.Center)
          .width(58)
          .height(38)
          .backgroundColor(C_ACCENT)
          .borderRadius(10)
          .onClick(() => { this.onSave(); })
        Text('另存')
          .fontSize(13)
          .fontColor(C_INK)
          .textAlign(TextAlign.Center)
          .width(50)
          .height(38)
          .backgroundColor(C_SURFACE)
          .borderRadius(10)
          .border({ width: 1, color: C_LINE })
          .onClick(() => { this.onSaveAs(); })
      }
      .width('100%')
      .alignItems(VerticalAlign.Center)
      .margin({ top: 8 })

      // ---- 画布卡片 ----
      Column() {
        Row() {
          Row({ space: 4 }) {
            Text(this.map().name)
              .fontSize(12)
              .fontWeight(FontWeight.Medium)
              .fontColor(C_INK)
            Text('切换 ▾')
              .fontSize(11)
              .fontColor(C_ACCENT)
          }
          .padding({ left: 9, right: 9, top: 5, bottom: 5 })
          .backgroundColor('#F1ECE1')
          .borderRadius(8)
          .onClick(() => { this.showBaseSheet = true; })

          Blank()

          Text('占用 ' + this.ratioPercent() + '%')
            .fontSize(11)
            .fontColor(C_SUB)
            .margin({ right: 7 })

          if (this.conflicts.length > 0) {
            Text('冲突 ' + this.conflicts.length + ' 处')
              .fontSize(11)
              .fontWeight(FontWeight.Medium)
              .fontColor(C_DANGER)
              .padding({ left: 7, right: 7, top: 3, bottom: 3 })
              .backgroundColor(C_DANGER_SOFT)
              .borderRadius(8)
          } else {
            Text('无冲突')
              .fontSize(11)
              .fontColor(C_SAGE)
              .padding({ left: 7, right: 7, top: 3, bottom: 3 })
              .backgroundColor(C_SAGE_SOFT)
              .borderRadius(8)
          }
        }
        .width('100%')
        .alignItems(VerticalAlign.Center)
        .margin({ bottom: 6 })

        Canvas(this.cv)
          .width('100%')
          .height(this.canvasH())
          .onReady(() => {
            this.cvReady = true;
            this.drawCanvas();
          })
          .onAreaChange((oldValue: Area, newValue: Area) => {
            const w = Number(newValue.width);
            if (w > 0 && Math.abs(w - this.canvasW) > 0.5) {
              this.canvasW = w;
              setTimeout(() => { this.drawCanvas(); }, 30);
            }
          })
          .onTouch((event: TouchEvent) => { this.onCanvasTouch(event); })

        // 画布下方：选中信息 / 重叠提示
        Row() {
          Text(this.selected() ? this.selectedLabel() : '点选物件后可拖动 · 缩放 · 旋转')
            .fontSize(11)
            .fontColor(this.selected() ? C_INK : C_SUB)
            .maxLines(1)
            .textOverflow({ overflow: TextOverflow.Ellipsis })
          Blank()
          Text('1 格 = ' + this.map().grid.toFixed(1) + ' m')
            .fontSize(10)
            .fontColor('#9AA0A8')
        }
        .width('100%')
        .margin({ top: 6 })

        if (this.conflicts.length > 0) {
          Row({ space: 6 }) {
            Text('!')
              .fontSize(11)
              .fontWeight(FontWeight.Bold)
              .fontColor('#FFFFFF')
              .textAlign(TextAlign.Center)
              .width(16)
              .height(16)
              .backgroundColor(C_DANGER)
              .borderRadius(8)
            Text(this.conflictText())
              .fontSize(11)
              .fontColor(C_DANGER)
              .maxLines(1)
              .textOverflow({ overflow: TextOverflow.Ellipsis })
              .layoutWeight(1)
          }
          .width('100%')
          .padding({ left: 8, right: 8, top: 6, bottom: 6 })
          .backgroundColor(C_DANGER_SOFT)
          .borderRadius(8)
          .margin({ top: 5 })
        } else if (this.items.length > 0) {
          Row({ space: 6 }) {
            Text('✓')
              .fontSize(11)
              .fontColor(C_SAGE)
            Text('布局整洁：' + this.items.length + ' 个物件互不明显重叠')
              .fontSize(11)
              .fontColor(C_SAGE)
          }
          .width('100%')
          .padding({ left: 8, right: 8, top: 6, bottom: 6 })
          .backgroundColor(C_SAGE_SOFT)
          .borderRadius(8)
          .margin({ top: 5 })
        }
      }
      .width('100%')
      .padding(10)
      .backgroundColor(C_SURFACE)
      .borderRadius(16)
      .shadow({ radius: 14, color: '#12000000', offsetX: 0, offsetY: 4 })
      .margin({ top: 8 })

      // ---- 选中物件操作条 ----
      if (this.selected()) {
        Column() {
          Row({ space: 5 }) {
            this.OpButton('缩小', false)
            this.OpButton('放大', false)
            this.OpButton('左转', false)
            this.OpButton('右转', false)
            this.OpButton('置顶', false)
            this.OpButton('删除', true)
          }
          .width('100%')
        }
        .width('100%')
        .padding({ left: 8, right: 8, top: 8, bottom: 8 })
        .backgroundColor(C_SURFACE)
        .borderRadius(12)
        .margin({ top: 7 })
      } else {
        Row({ space: 8 }) {
          this.OpButton('撤销', false)
          this.OpButton('重做', false)
          Text(this.undoCount > 0 || this.redoCount > 0 ? '可撤销 ' + this.undoCount + ' · 可重做 ' + this.redoCount : '选中物件后可缩放、旋转与删除')
            .fontSize(11)
            .fontColor(C_SUB)
            .layoutWeight(1)
            .textAlign(TextAlign.End)
        }
        .width('100%')
        .padding({ left: 8, right: 12, top: 7, bottom: 7 })
        .backgroundColor(C_SURFACE)
        .borderRadius(12)
        .margin({ top: 7 })
      }

      // ---- 状态反馈行（撤销/重做常驻，任意选中状态都可用） ----
      Row({ space: 6 }) {
        Text('●')
          .fontSize(8)
          .fontColor(this.statusColor())
        Text(this.currentStatus())
          .fontSize(11.5)
          .fontColor(this.statusColor())
          .maxLines(1)
          .textOverflow({ overflow: TextOverflow.Ellipsis })
          .layoutWeight(1)
        Text('撤销')
          .fontSize(10.5)
          .fontColor(this.undoCount > 0 ? C_INK : '#B5BAC2')
          .textAlign(TextAlign.Center)
          .width(42)
          .height(22)
          .backgroundColor('#ECE8DF')
          .borderRadius(7)
          .onClick(() => { this.onUndo(); })
        Text('重做')
          .fontSize(10.5)
          .fontColor(this.redoCount > 0 ? C_INK : '#B5BAC2')
          .textAlign(TextAlign.Center)
          .width(42)
          .height(22)
          .backgroundColor('#ECE8DF')
          .borderRadius(7)
          .onClick(() => { this.onRedo(); })
      }
      .width('100%')
      .padding({ left: 6, right: 0 })
      .margin({ top: 6 })
      .height(24)

      // ---- 物件库 ----
      Row() {
        Text('物件库')
          .fontSize(12)
          .fontWeight(FontWeight.Medium)
          .fontColor(C_INK)
        Text('  点一下放进画布 · 共 ' + getItemSpecs().length + ' 种')
          .fontSize(10.5)
          .fontColor(C_SUB)
      }
      .width('100%')
      .margin({ top: 4 })

      Row({ space: 3 }) {
        ForEach(getItemSpecs(), (spec: ItemSpec) => {
          Column({ space: 3 }) {
            Text(spec.short)
              .fontSize(14)
              .fontWeight(FontWeight.Bold)
              .fontColor(spec.color)
              .textAlign(TextAlign.Center)
              .width(35)
              .height(35)
              .backgroundColor(spec.tint)
              .borderRadius(11)
              .border({ width: 1, color: spec.color })
            Text(spec.name)
              .fontSize(9.5)
              .fontColor(C_INK)
          }
          .width(41)
          .onClick(() => { this.onAddKind(spec.kind); })
        }, (spec: ItemSpec) => spec.kind)
      }
      .width('100%')
      .justifyContent(FlexAlign.SpaceBetween)
      .margin({ top: 4 })
    }
    .width('100%')
    .height('100%')
    .padding({ left: 14, right: 14, top: 6 })
    .alignItems(HorizontalAlign.Start)
  }

  private currentStatus(): string {
    return this.statusMsg;
  }

  private onOp(label: string): void {
    if (label === '缩小') this.onScale(0.85);
    else if (label === '放大') this.onScale(1.18);
    else if (label === '左转') this.onRotate(-15);
    else if (label === '右转') this.onRotate(15);
    else if (label === '置顶') this.onFront();
    else if (label === '删除') this.onDelete();
    else if (label === '撤销') this.onUndo();
    else if (label === '重做') this.onRedo();
  }

  @Builder
  OpButton(label: string, danger: boolean) {
    Text(label)
      .fontSize(12)
      .fontWeight(FontWeight.Medium)
      .fontColor(danger ? C_DANGER : C_INK)
      .textAlign(TextAlign.Center)
      .height(32)
      .layoutWeight(1)
      .backgroundColor(danger ? C_DANGER_SOFT : '#F1ECE1')
      .borderRadius(9)
      .onClick(() => { this.onOp(label); })
  }

  @Builder
  PlanTab() {
    Column() {
      Row() {
        Column() {
          Text('方案库')
            .fontSize(23)
            .fontWeight(FontWeight.Bold)
            .fontColor(C_INK)
          Text('命名保存 · 列表预览 · 点开继续编辑')
            .fontSize(11)
            .fontColor(C_SUB)
            .margin({ top: 2 })
        }
        .alignItems(HorizontalAlign.Start)

        Blank()

        Text(this.plans.length + ' / ' + MAX_PLANS + ' 份')
          .fontSize(11)
          .fontColor(C_SUB)
          .padding({ left: 9, right: 9, top: 5, bottom: 5 })
          .backgroundColor('#EBE7DE')
          .borderRadius(10)
      }
      .width('100%')
      .alignItems(VerticalAlign.Center)

      if (this.planNotice.length > 0) {
        Row({ space: 6 }) {
          Text('●')
            .fontSize(8)
            .fontColor(C_SAGE)
          Text(this.planNotice)
            .fontSize(11.5)
            .fontColor(C_SAGE)
            .layoutWeight(1)
            .maxLines(2)
        }
        .width('100%')
        .padding({ left: 10, right: 10, top: 7, bottom: 7 })
        .backgroundColor(C_SAGE_SOFT)
        .borderRadius(10)
        .margin({ top: 8 })
      }

      if (this.plans.length === 0) {
        Column({ space: 8 }) {
          Text('案')
            .fontSize(30)
            .fontWeight(FontWeight.Bold)
            .fontColor(C_ACCENT)
            .textAlign(TextAlign.Center)
            .width(76)
            .height(76)
            .backgroundColor(C_ACCENT_SOFT)
            .borderRadius(38)
            .padding({ top: 18 })
          Text('还没有保存的方案')
            .fontSize(16)
            .fontWeight(FontWeight.Medium)
            .fontColor(C_INK)
            .margin({ top: 6 })
          Text('回到造物台，摆好布局并命名后点「保存」')
            .fontSize(12)
            .fontColor(C_SUB)
          Text('去造物台')
            .fontSize(13)
            .fontColor('#FFFFFF')
            .textAlign(TextAlign.Center)
            .width(120)
            .height(38)
            .backgroundColor(C_ACCENT)
            .borderRadius(19)
            .margin({ top: 10 })
            .onClick(() => {
              this.currentTab = 0;
              this.tabsController.changeIndex(0);
              setTimeout(() => { this.drawCanvas(); }, 80);
            })
        }
        .width('100%')
        .layoutWeight(1)
        .justifyContent(FlexAlign.Center)
      } else {
        Scroll() {
          Column() {
            ForEach(this.plans, (p: Plan) => {
              Row() {
                // 缩略预览：直接按方案数据用 Stack 绘制
                Stack({ alignContent: Alignment.TopStart }) {
                  ForEach(p.items, (it: SpaceItem) => {
                    Text(this.itemShort(it.kind))
                      .fontSize(7)
                      .fontWeight(FontWeight.Bold)
                      .fontColor(this.itemColor(it.kind))
                      .textAlign(TextAlign.Center)
                      .width(it.w * this.thumbScale(p.baseId))
                      .height(it.h * this.thumbScale(p.baseId))
                      .backgroundColor(this.itemBg(it.kind))
                      .border({ width: 0.8, color: this.itemColor(it.kind) })
                      .borderRadius(1.5)
                      .rotate({ angle: it.rotation })
                      .position({
                        x: (it.x - it.w / 2) * this.thumbScale(p.baseId),
                        y: (it.y - it.h / 2) * this.thumbScale(p.baseId)
                      })
                  }, (it: SpaceItem) => p.id + '_' + it.id + '_' + it.x + '_' + it.y + '_' + it.w + '_' + it.h + '_' + it.rotation)
                }
                .width(92)
                .height(this.thumbH(p.baseId))
                .backgroundColor('#F7F2E8')
                .borderRadius(8)
                .border({ width: 1, color: C_LINE })
                .clip(true)

                Column() {
                  Row() {
                    Text(p.name)
                      .fontSize(15)
                      .fontWeight(FontWeight.Medium)
                      .fontColor(C_INK)
                      .maxLines(1)
                      .textOverflow({ overflow: TextOverflow.Ellipsis })
                      .layoutWeight(1)
                    Text('v' + p.revision)
                      .fontSize(10)
                      .fontColor(C_SUB)
                      .padding({ left: 5, right: 5, top: 2, bottom: 2 })
                      .backgroundColor('#F1ECE1')
                      .borderRadius(6)
                  }
                  .width('100%')
                  .alignItems(VerticalAlign.Center)

                  Text(findBaseMap(p.baseId).name + ' · ' + p.items.length + ' 个物件')
                    .fontSize(11.5)
                    .fontColor(C_SUB)
                    .margin({ top: 4 })
                  Text('更新于 ' + formatTime(p.updatedAt))
                    .fontSize(10.5)
                    .fontColor('#9AA0A8')
                    .margin({ top: 2 })

                  Row({ space: 6 }) {
                    if (this.planConflictCount(p) > 0) {
                      Text('有 ' + this.planConflictCount(p) + ' 处重叠')
                        .fontSize(10)
                        .fontColor(C_DANGER)
                        .padding({ left: 5, right: 5, top: 2, bottom: 2 })
                        .backgroundColor(C_DANGER_SOFT)
                        .borderRadius(6)
                    } else {
                      Text('布局整洁')
                        .fontSize(10)
                        .fontColor(C_SAGE)
                        .padding({ left: 5, right: 5, top: 2, bottom: 2 })
                        .backgroundColor(C_SAGE_SOFT)
                        .borderRadius(6)
                    }
                    Blank()
                    Text('打开')
                      .fontSize(11.5)
                      .fontWeight(FontWeight.Medium)
                      .fontColor('#FFFFFF')
                      .padding({ left: 11, right: 11, top: 5, bottom: 5 })
                      .backgroundColor(C_ACCENT)
                      .borderRadius(8)
                      .onClick(() => { this.onOpenPlan(p); })
                    Text('删除')
                      .fontSize(11.5)
                      .fontColor(C_DANGER)
                      .padding({ left: 9, right: 9, top: 5, bottom: 5 })
                      .backgroundColor(C_DANGER_SOFT)
                      .borderRadius(8)
                      .onClick(() => { this.askDeletePlan(p); })
                  }
                  .width('100%')
                  .alignItems(VerticalAlign.Center)
                  .margin({ top: 8 })
                }
                .layoutWeight(1)
                .margin({ left: 10 })
                .alignItems(HorizontalAlign.Start)
              }
              .width('100%')
              .padding(10)
              .backgroundColor(C_SURFACE)
              .borderRadius(16)
              .alignItems(VerticalAlign.Top)
              .margin({ bottom: 10 })
            }, (p: Plan) => p.id + '_' + p.revision + '_' + p.updatedAt)
          }
          .width('100%')
          .padding({ top: 12, bottom: 12 })
        }
        .layoutWeight(1)
        .scrollBar(BarState.Off)
        .width('100%')
      }

      Text('全部方案以单份 JSON 快照保存在本机 Preferences，强制结束进程后重启仍可恢复')
        .fontSize(10)
        .fontColor('#9AA0A8')
        .textAlign(TextAlign.Center)
        .width('100%')
        .margin({ bottom: 6 })
    }
    .width('100%')
    .height('100%')
    .padding({ left: 14, right: 14, top: 6 })
    .alignItems(HorizontalAlign.Start)
  }

  @Builder
  LabTab() {
    Column() {
      Row() {
        Column() {
          Text('自检实验室')
            .fontSize(23)
            .fontWeight(FontWeight.Bold)
            .fontColor(C_INK)
          Text('直接调用应用同款业务引擎 SpaceEngine，逐条执行断言')
            .fontSize(11)
            .fontColor(C_SUB)
            .margin({ top: 2 })
        }
        .alignItems(HorizontalAlign.Start)

        Blank()

        Text(this.reportDone ? this.reportPassed + ' / ' + this.reportTotal + ' 通过' : '尚未运行')
          .fontSize(11)
          .fontColor(this.reportDone && this.reportFailed === 0 ? C_SAGE : C_SUB)
          .padding({ left: 9, right: 9, top: 5, bottom: 5 })
          .backgroundColor(this.reportDone && this.reportFailed === 0 ? C_SAGE_SOFT : '#EBE7DE')
          .borderRadius(10)
      }
      .width('100%')
      .alignItems(VerticalAlign.Center)

      Row({ space: 8 }) {
        Text(this.reportDone ? '重新运行自检' : '运行自检（' + 21 + ' 条断言）')
          .fontSize(14)
          .fontWeight(FontWeight.Medium)
          .fontColor('#FFFFFF')
          .textAlign(TextAlign.Center)
          .layoutWeight(1)
          .height(42)
          .backgroundColor(C_ACCENT)
          .borderRadius(12)
          .onClick(() => { this.runSelfCheck(); })
        Text('清空结果')
          .fontSize(13)
          .fontColor(C_INK)
          .textAlign(TextAlign.Center)
          .width(86)
          .height(42)
          .backgroundColor(C_SURFACE)
          .borderRadius(12)
          .border({ width: 1, color: C_LINE })
          .onClick(() => { this.reportDone = false; this.reportCases = []; })
      }
      .width('100%')
      .margin({ top: 12 })

      if (this.reportDone) {
        Row({ space: 8 }) {
          Column({ space: 2 }) {
            Text(this.reportPassed + '/' + this.reportTotal)
              .fontSize(20)
              .fontWeight(FontWeight.Bold)
              .fontColor(C_SAGE)
            Text('通过 / 总数')
              .fontSize(10)
              .fontColor(C_SUB)
          }
          .layoutWeight(1)
          .padding({ top: 8, bottom: 8 })
          .backgroundColor(C_SAGE_SOFT)
          .borderRadius(12)

          Column({ space: 2 }) {
            Text(this.reportFailed.toString())
              .fontSize(20)
              .fontWeight(FontWeight.Bold)
              .fontColor(this.reportFailed === 0 ? C_INK : C_DANGER)
            Text('失败')
              .fontSize(10)
              .fontColor(C_SUB)
          }
          .layoutWeight(1)
          .padding({ top: 8, bottom: 8 })
          .backgroundColor(this.reportFailed === 0 ? '#F1ECE1' : C_DANGER_SOFT)
          .borderRadius(12)

          Column({ space: 2 }) {
            Text(this.reportMs + ' ms')
              .fontSize(20)
              .fontWeight(FontWeight.Bold)
              .fontColor(C_INK)
            Text('执行耗时')
              .fontSize(10)
              .fontColor(C_SUB)
          }
          .layoutWeight(1)
          .padding({ top: 8, bottom: 8 })
          .backgroundColor('#F1ECE1')
          .borderRadius(12)
        }
        .width('100%')
        .margin({ top: 10 })

        Row({ space: 6 }) {
          Text('正常 ' + this.reportNormal)
            .fontSize(11)
            .fontColor(C_INK)
            .padding({ left: 8, right: 8, top: 4, bottom: 4 })
            .backgroundColor(C_INK_SOFT)
            .borderRadius(8)
          Text('边界 ' + this.reportBoundary)
            .fontSize(11)
            .fontColor(C_AMBER)
            .padding({ left: 8, right: 8, top: 4, bottom: 4 })
            .backgroundColor(C_AMBER_SOFT)
            .borderRadius(8)
          Text('异常 ' + this.reportException)
            .fontSize(11)
            .fontColor(C_DANGER)
            .padding({ left: 8, right: 8, top: 4, bottom: 4 })
            .backgroundColor(C_DANGER_SOFT)
            .borderRadius(8)
          Text('运行于 ' + clockTime(this.reportAt))
            .fontSize(10.5)
            .fontColor(C_SUB)
            .margin({ left: 4 })
        }
        .width('100%')
        .margin({ top: 8 })

        Scroll() {
          Column() {
            ForEach(this.reportCases, (c: TestCase, idx: number) => {
              Row({ space: 8 }) {
                Text(c.pass ? '✓' : '✗')
                  .fontSize(13)
                  .fontWeight(FontWeight.Bold)
                  .fontColor(c.pass ? C_SAGE : C_DANGER)
                  .width(16)
                Column({ space: 2 }) {
                  Row({ space: 5 }) {
                    Text(c.group)
                      .fontSize(9.5)
                      .fontColor(C_SUB)
                      .padding({ left: 5, right: 5, top: 1, bottom: 1 })
                      .backgroundColor('#F1ECE1')
                      .borderRadius(5)
                    Text(c.name)
                      .fontSize(12)
                      .fontWeight(FontWeight.Medium)
                      .fontColor(C_INK)
                      .layoutWeight(1)
                  }
                  .width('100%')
                  .alignItems(VerticalAlign.Center)
                  Text('期望 ' + c.expected + '   →   实际 ' + c.actual)
                    .fontSize(10.5)
                    .fontColor(C_SUB)
                    .width('100%')
                }
                .layoutWeight(1)
                .alignItems(HorizontalAlign.Start)
              }
              .width('100%')
              .padding({ top: 7, bottom: 7 })
              .alignItems(VerticalAlign.Top)
              .border({ width: { bottom: 0.6 }, color: C_LINE })
            }, (c: TestCase, idx: number) => c.group + '_' + idx + '_' + c.pass)
          }
          .width('100%')
        }
        .layoutWeight(1)
        .width('100%')
        .margin({ top: 6 })
        .scrollBar(BarState.Off)
      } else {
        Column({ space: 8 }) {
          Text('⇄')
            .fontSize(28)
            .fontColor(C_ACCENT)
            .textAlign(TextAlign.Center)
            .width(72)
            .height(72)
            .backgroundColor(C_ACCENT_SOFT)
            .borderRadius(36)
            .padding({ top: 16 })
          Text('还没有运行自检')
            .fontSize(15)
            .fontWeight(FontWeight.Medium)
            .fontColor(C_INK)
            .margin({ top: 4 })
          Text('点击上方按钮，将在本进程内真实执行 21 条断言：\n命中与重叠面积、边界钳制、缩放旋转限制、\n撤销重做、方案存取与损坏存档降级。')
            .fontSize(12)
            .fontColor(C_SUB)
            .textAlign(TextAlign.Center)
            .lineHeight(20)
        }
        .width('100%')
        .layoutWeight(1)
        .justifyContent(FlexAlign.Center)
      }

      // 存档快照信息
      Row() {
        Column({ space: 3 }) {
          Text('本地存档快照')
            .fontSize(11.5)
            .fontWeight(FontWeight.Medium)
            .fontColor(C_INK)
          Text('方案 ' + this.plans.length + ' 份 · 草稿 ' + this.items.length + ' 物件 · 最近写入 ' + clockTime(this.savedAt))
            .fontSize(10.5)
            .fontColor(C_SUB)
        }
        .alignItems(HorizontalAlign.Start)
        .layoutWeight(1)
        Text('v' + STORE_VERSION)
          .fontSize(10)
          .fontColor(C_SUB)
      }
      .width('100%')
      .padding(10)
      .backgroundColor(C_SURFACE)
      .borderRadius(12)
      .margin({ top: 8, bottom: 8 })
    }
    .width('100%')
    .height('100%')
    .padding({ left: 14, right: 14, top: 6 })
    .alignItems(HorizontalAlign.Start)
  }

  @Builder
  BaseSheet() {
    Stack({ alignContent: Alignment.Bottom }) {
      Column()
        .width('100%')
        .height('100%')
        .backgroundColor('#66000000')
        .onClick(() => { this.showBaseSheet = false; })

      Column() {
        Row() {
          Text('选择空间底图')
            .fontSize(18)
            .fontWeight(FontWeight.Bold)
            .fontColor(C_INK)
          Blank()
          Text('关闭')
            .fontSize(13)
            .fontColor(C_SUB)
            .padding({ left: 10, right: 4, top: 6, bottom: 6 })
            .onClick(() => { this.showBaseSheet = false; })
        }
        .width('100%')
        .alignItems(VerticalAlign.Center)

        Text('选择底图后开始一份新的空白方案；当前草稿有未保存改动时需先保存。')
          .fontSize(11.5)
          .fontColor(C_SUB)
          .margin({ top: 4 })

        ForEach(getBaseMaps(), (m: BaseMap) => {
          Row() {
            Column({ space: 3 }) {
              Text(m.name)
                .fontSize(15)
                .fontWeight(FontWeight.Medium)
                .fontColor(C_INK)
              Text(m.tagline)
                .fontSize(11)
                .fontColor(C_SUB)
            }
            .alignItems(HorizontalAlign.Start)
            .layoutWeight(1)

            Text(m.id === this.baseId ? '当前' : '新建')
              .fontSize(12)
              .fontColor(m.id === this.baseId ? C_ACCENT : '#FFFFFF')
              .padding({ left: 12, right: 12, top: 6, bottom: 6 })
              .backgroundColor(m.id === this.baseId ? C_ACCENT_SOFT : C_ACCENT)
              .borderRadius(14)
          }
          .width('100%')
          .padding(12)
          .backgroundColor(m.id === this.baseId ? '#FBF1EA' : '#F7F2E8')
          .borderRadius(14)
          .margin({ top: 10 })
          .onClick(() => { this.onChooseBase(m.id); })
        }, (m: BaseMap) => m.id)
      }
      .width('100%')
      .padding({ left: 16, right: 16, top: 16, bottom: 26 })
      .backgroundColor(C_SURFACE)
      .borderRadius({ topLeft: 22, topRight: 22 })
    }
    .width('100%')
    .height('100%')
  }

  private conflictText(): string {
    if (this.conflicts.length === 0) return '';
    const first = this.conflicts[0].label;
    if (this.conflicts.length === 1) return first;
    return first + ' 等 ' + this.conflicts.length + ' 处';
  }

  // ============================================================ 根布局

  build() {
    Stack({ alignContent: Alignment.Bottom }) {
      Column() {
        Tabs({ barPosition: BarPosition.End, controller: this.tabsController }) {
          TabContent() {
            this.EditorTab()
          }.tabBar(this.TabItem('造物台', 0, ''))

          TabContent() {
            this.PlanTab()
          }.tabBar(this.TabItem('方案库', 1, this.plans.length > 0 ? this.plans.length.toString() : ''))

          TabContent() {
            this.LabTab()
          }.tabBar(this.TabItem('自检', 2, this.reportDone ? this.reportPassed + '/' + this.reportTotal : ''))
        }
        .barHeight(56)
        .barBackgroundColor(C_SURFACE)
        .scrollable(false)
        .layoutWeight(1)
        .width('100%')
        .onChange((index: number) => {
          this.currentTab = index;
          if (index === 0) setTimeout(() => { this.drawCanvas(); }, 60);
        })
      }
      .width('100%')
      .height('100%')
      .backgroundColor(C_BG)

      if (this.showBaseSheet) {
        this.BaseSheet()
      }
    }
    .width('100%')
    .height('100%')
    .backgroundColor(C_BG)
  }
}
