@Entry
@Component
struct Index {
  build() {
    Column() {
      Text('空间造物局 · 单元测试入口')
        .fontSize(20)
        .fontColor('#22272E')
    }
    .width('100%')
    .height('100%')
    .justifyContent(FlexAlign.Center)
    .backgroundColor('#F4F0E8')
  }
}
