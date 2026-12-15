# 用 GitHub Actions 构建 EA3500 固件

仓库工作流：`.github/workflows/ea3500-openwrt-build.yml`。它只构建 OpenWrt 25.12 官方 EA3500 默认 profile；双 CPU 实验 patch 不会应用。

## 触发与权限

- 工作流在当前分支 `arena/968a9058-ea3500` 上，当 workflow 文件或配置种子有变更时自动运行；合并到默认分支后也可从 Actions 页面手动触发。
- 如果仓库尚未启用 Actions，在 GitHub 仓库 **Settings → Actions → General** 允许执行 Actions。无需添加 repository secret、个人令牌或写权限；工作流只请求 `contents: read`。
- 构建在 GitHub-hosted `ubuntu-24.04` runner 执行，可下载 OpenWrt/Linux 构建依赖。此设计用于避开 Arena sandbox 的源码镜像出站限制。

## 产物与保护

- 成功后在对应 run 的 **Artifacts** 下载 `ea3500-openwrt-25.12-<commit>`，默认保留 14 天。
- 上传内容包括 Kirkwood generic target 输出、镜像与 SHA256 清单；不会自动创建 Release、推送固件或操作设备。
- checkout 使用 sparse checkout，只取配置种子；原厂 NAND dump、rootfs、syscfg 和实验取证资料不进入 runner 工作目录。
- 工件只是已编译镜像，不代表通过设备 RAM 启动、无线校准、分区迁移或刷写安全验收。下载后需检查 factory/sysupgrade 类型、版本、尺寸和哈希；在完成串口/TFTP 恢复核查前不要写入设备。

如果 Actions 页面显示 workflow 未获准运行，按仓库或组织的 Actions 策略启用它；不需要向聊天提供任何凭据。
