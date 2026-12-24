import { preferences } from '@kit.ArkData';
import { common } from '@kit.AbilityKit';
import { hilog } from '@kit.PerformanceAnalysisKit';

const STORE_NAME: string = 'space_atelier_store';
const KEY_SNAPSHOT: string = 'snapshot_v1';
const KEY_SAVED_AT: string = 'saved_at';

/**
 * 基于 Preferences 的本地持久化服务（单例）。
 *
 * 设计要点：
 * - 全部读写包在 try/catch 中，存储不可用时返回安全值而不是让应用崩溃；
 * - 整份业务快照（方案库 + 当前草稿）序列化为一个 JSON 字符串一次 put + flush，
 *   避免多 key 分别写入时中途退出造成状态不一致；
 * - 数据量仅数 KB（≤20 份方案），Preferences 的轻量 KV 模型足够，无需引入 RDB 的表结构开销。
 */
export class StorageService {
  private static instance: StorageService = new StorageService();
  private pref: preferences.Preferences | null = null;
  private ready: boolean = false;

  static getInstance(): StorageService {
    return StorageService.instance;
  }

  async init(context: common.Context): Promise<boolean> {
    try {
      this.pref = await preferences.getPreferences(context, STORE_NAME);
      this.ready = true;
      hilog.info(0x0000, 'SpaceAtelier', '%{public}s', 'Preferences 初始化成功');
      return true;
    } catch (err) {
      this.ready = false;
      hilog.error(0x0000, 'SpaceAtelier', 'Preferences 初始化失败: %{public}s', JSON.stringify(err));
      return false;
    }
  }

  isReady(): boolean {
    return this.ready;
  }

  async save(payload: string, savedAt: number): Promise<boolean> {
    if (!this.pref) return false;
    try {
      await this.pref.put(KEY_SNAPSHOT, payload);
      await this.pref.put(KEY_SAVED_AT, savedAt);
      await this.pref.flush();
      hilog.info(0x0000, 'SpaceAtelier', '存档写入成功，快照长度 %{public}d', payload.length);
      return true;
    } catch (err) {
      hilog.error(0x0000, 'SpaceAtelier', '存档写入失败: %{public}s', JSON.stringify(err));
      return false;
    }
  }

  async load(): Promise<string> {
    if (!this.pref) return '';
    try {
      const value = await this.pref.get(KEY_SNAPSHOT, '');
      return typeof value === 'string' ? value : '';
    } catch (err) {
      hilog.error(0x0000, 'SpaceAtelier', '存档读取失败: %{public}s', JSON.stringify(err));
      return '';
    }
  }
}
