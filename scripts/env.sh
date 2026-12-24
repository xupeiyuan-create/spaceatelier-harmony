#!/usr/bin/env bash
# 共用环境变量：DevEco Studio 5.0.5 自带 node / hvigor / java / hdc
# 注意：MSYS_NO_PATHCONV 只用于 hdc 调用，不能全局导出，否则 node.exe 无法识别 /c/... 路径
export DEV_HOME="/c/Program Files/Huawei/DevEco Studio"
export DEV_HOME_WIN="C:/Program Files/Huawei/DevEco Studio"
export NODE_HOME="$DEV_HOME/tools/node"
export DEVECO_SDK_HOME="$DEV_HOME/sdk"
export JAVA_HOME="$DEV_HOME/jbr"
export HDC="$DEV_HOME/sdk/default/openharmony/toolchains/hdc.exe"
export BUNDLE="com.xupeiyuan.spaceatelier"
export PROJ="/c/Users/qianzhigang/Documents/GitHub/spaceatelier-harmony"
export PATH="$JAVA_HOME/bin:$NODE_HOME:$PATH"

hdcx() { MSYS_NO_PATHCONV=1 "$HDC" "$@"; }

build_hap() {
  ( cd "$PROJ" && PATH="$NODE_HOME:$PATH" "$NODE_HOME/node.exe" "$DEV_HOME_WIN/tools/hvigor/bin/hvigorw.js" \
      --mode module -p product=default -p buildMode=debug assembleHap --no-daemon 2>&1 \
      | grep -E "ERROR|error:|BUILD|Failed" | head -30 )
}
