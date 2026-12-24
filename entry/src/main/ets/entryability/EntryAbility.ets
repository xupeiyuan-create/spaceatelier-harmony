import { UIAbility } from '@kit.AbilityKit';
import { window } from '@kit.ArkUI';
import { hilog } from '@kit.PerformanceAnalysisKit';

/**
 * 应用入口：只负责创建窗口与加载主页面。
 * 业务数据的恢复放在 Index.aboutToAppear 中异步完成，
 * 保证冷启动时先出现界面、再由存档回填状态。
 */
export default class EntryAbility extends UIAbility {
  onWindowStageCreate(windowStage: window.WindowStage): void {
    windowStage.loadContent('pages/Index', (err) => {
      if (err.code) {
        hilog.error(0x0000, 'SpaceAtelier', '加载页面失败: %{public}d', err.code);
        return;
      }
      hilog.info(0x0000, 'SpaceAtelier', '%{public}s', '空间造物局主页面加载完成');
    });
  }
}
