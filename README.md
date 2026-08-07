# Monitor Brightness / 外接显示器亮度

[English](README.en.md) | 简体中文

一个面向 Ubuntu 桌面的轻量级外接显示器亮度工具。它通过 DDC/CI 调整显示器真实背光，提供托盘滑块、登录自启、命令行控制，以及 X11 下类似笔记本的亮度键体验。

![显示器亮度托盘界面](docs/images/monitor-brightness-example.jpg)

## 特性

- 托盘滑块，支持全部显示器同步或单台调节
- X11 下自动响应 `XF86MonBrightnessUp/Down`
- 可以在托盘窗口中直接录制自定义的提高/降低亮度快捷键
- Wayland 下提供可绑定到系统快捷键的命令
- 连续拖动自动合并过期请求，DDC 快速写入失败时自动降级重试
- KDE Plasma 与 GNOME；Ubuntu 22.04/24.04
- 不联网、不收集数据、无 root 常驻进程

## 前置条件

- 外接显示器支持 DDC/CI，且显示器自身菜单中已开启 DDC/CI
- Ubuntu 或 Debian 系发行版，使用 `apt`
- 部分扩展坞、KVM 和转接器可能不会转发 DDC/CI

笔记本内置 eDP 面板通常不支持 DDC/CI，仍由桌面环境原有亮度服务控制。

## 安装

### 推荐：下载 `.deb`

从 GitHub Releases 下载最新的 `monitor-brightness_*_all.deb`，双击后使用系统软件中心安装。安装完成后，在应用菜单中搜索“显示器亮度”并打开。

也可以在下载目录执行：

```bash
sudo apt install ./monitor-brightness_*_all.deb
```

如果第一次运行提示 I²C 权限不足，注销并重新登录一次即可。

### 从源码一键安装

克隆或下载源码后，以普通用户运行：

```bash
cd monitor-brightness
./install.sh
```

不要执行 `sudo ./install.sh`。安装器会在需要安装依赖和配置 I²C 权限时请求授权，并在安装完成后直接启动程序。之后程序随登录自动启动。

如果安装停在 `apt-get update`，请先修复系统软件源，确认下面的命令成功后再重新安装：

```bash
sudo apt-get update
```

## 使用

点击系统托盘中的太阳图标，或使用命令：

```bash
monitor-brightness up
monitor-brightness down 5
monitor-brightness set 60
monitor-brightness show
monitor-brightness doctor
```

默认每次按键调整 10%。多台显示器默认同步调整，也可以在托盘窗口中选择单台显示器。

### 设置亮度快捷键

打开托盘窗口，在“键盘快捷键”区域：

1. 点击“降低亮度”右侧的快捷键按钮，然后按 `Fn+F5`。
2. 点击“提高亮度”右侧的快捷键按钮，然后按 `Fn+F6`。
3. 设置会立即生效并自动保存；“恢复默认”可切回标准亮度键。

大多数键盘不会把 `Fn` 单独传给 Linux，而是把 `Fn+F5/F6` 转换为标准亮度键，界面会显示为“亮度降低键（Fn）”或“亮度提高键（Fn）”。也可以设置 F5/F6、Ctrl+Alt+方向键等组合。

### X11 与 Wayland

X11 会话会自动监听默认或自定义亮度键。如果是笔记本接外屏，系统仍调整内屏，本程序同时调整外屏。

Wayland 不允许普通应用静默监听全局按键。托盘和自启仍可使用，请在桌面环境的“自定义快捷键”中绑定：

```text
XF86MonBrightnessUp   → monitor-brightness up
XF86MonBrightnessDown → monitor-brightness down
```

## 排查

先运行：

```bash
monitor-brightness doctor
```

如果没有发现显示器：

1. 在显示器 OSD 菜单中开启 DDC/CI。
2. 运行 `ddcutil detect` 查看底层检测结果。
3. 排除不转发 DDC/CI 的扩展坞、转接器或 KVM。
4. 使用 NVIDIA 专有驱动时检查对应 I²C 总线。

如果滑块有反应但显示器不变，请附上 `monitor-brightness doctor` 的输出提交 Issue。不要使用 `sudo monitor-brightness`。

## 卸载

```bash
./install.sh --uninstall
```

卸载器保留系统的 `ddcutil` 软件包和 `i2c` 用户组，避免影响其他 DDC/CI 应用。

## 开发

```bash
make test
```

构建可双击安装的 Debian 软件包：

```bash
make deb
```

后端测试使用模拟的 `ddcutil`，不需要真实显示器。项目结构和事件流程见 [docs/architecture.md](docs/architecture.md)。

## 隐私与安全

程序不联网。X11 亮度键功能使用 XRecord 接收键盘事件，但只比较两个亮度键的 keycode，不记录或保存其他按键。本地控制 Socket 权限为 `0600`，仅当前用户可以发送命令。更多内容见 [SECURITY.md](SECURITY.md)。

## 许可证

[MIT](LICENSE)
