# 映景 · 桌面壁纸轮播

适用于 Ubuntu GNOME 桌面的本地图片播放器。使用 PyQt5 和 GNOME 的背景设置接口，同步切换浅色与深色壁纸。图片在本机读取，程序不上传、不复制、不删除原图。

**[下载 Ubuntu 安装包（v1.0.1）](https://github.com/CGmoke/yingjing-wallpaper/releases/download/v1.0.1/yingjing-wallpaper_1.0.1_all.deb)** · [查看最新版本和校验文件](https://github.com/CGmoke/yingjing-wallpaper/releases/latest)

## 快速安装

在 Ubuntu 24.04 GNOME 中下载上面的 `.deb` 文件，在下载目录打开终端并运行以下命令。

```bash
sudo apt install ./yingjing-wallpaper_1.0.1_all.deb
yingjing
```

安装包不含壁纸。首次打开时，点击「添加图片」或拖入一个文件夹，勾选想要轮播的图片，设置好间隔后点击「开始轮播」。

## 日常使用

从应用菜单搜索 **映景**。轮播期间关闭主窗口，程序会在后台继续运行。重新打开映景可回到同一个窗口。桌面支持托盘时，也可从托盘菜单暂停、切换下一张或退出。

| 操作 | 用法 |
| --- | --- |
| 导入图片 | 点击「添加图片」多选 JPG、PNG、WebP 或 BMP 文件，也可直接拖入窗口 |
| 导入文件夹 | 点「添加图片」右侧的箭头，选择「添加文件夹」。只读取当前层级，重复路径会跳过 |
| 选择内容 | 点缩略图右上角的勾选框。播放时点击已勾选图片会立即切换桌面 |
| 限定数量 | 在「播放数量」输入数字或点加减号。减少时从末尾取消勾选，增加时从前往后补选。点「全选」可全部加入 |
| 调整顺序 | 拖动缩略图排序，或用右键菜单移到最前、最后 |
| 调整频率 | 设置 1–999 秒、分钟或小时。顺序模式会循环，随机模式每轮尽量不重复 |
| 移除图片 | 右键移除单张，或点击「管理」选择多张再移除。管理模式的红色选择只用于移除 |
| 暂停或退出 | 暂停会保留当前壁纸。右上角「···」可恢复轮播前的壁纸，或退出程序 |
| 在系统设置中换壁纸 | 从 1.0.1 起，在 GNOME 中更换壁纸或调整显示方式会自动暂停轮播。点击「继续轮播」可重新开始，之后恢复壁纸会回到你手动选的那张 |
| 登录自启 | 打开「登录时自动轮播」后，下次登录会在后台从上次播放的图片开始。要阻止下次自动播放，请关闭此开关 |

如果原有图片全部勾选，新图片会自动加入轮播。如果已经限制播放数量，新添加的图片需手动勾选。播放时请保留原文件位置，原图失效时会跳过，请重新添加移动后的文件。只勾选一张可固定显示，全部取消勾选则暂停。

快捷键包括 Ctrl+O 添加图片、Ctrl+Shift+O 添加文件夹、Ctrl+P 开始或暂停、F11 全屏预览、Esc 退出预览或取消管理、Ctrl+Q 退出。在壁纸库中可用方向键定位、空格勾选、回车预览、Ctrl+左右键排序、Delete 移除。

## 从源码安装

如需从源码安装到当前用户，在项目目录运行以下命令。如果依赖齐全可跳过第一条命令。

```bash
sudo apt install python3-gi gir1.2-glib-2.0 python3-pil python3-pyqt5 python3-pyqt5.qtsvg gsettings-desktop-schemas dconf-gsettings-backend qtwayland5 webp-pixbuf-loader fonts-noto-cjk
./install.py
~/.local/bin/yingjing
```

源码可直接运行 `./yingjing.py`。用 `--autoplay` 在后台开始，用 `--quit` 退出当前实例。系统包与用户安装版可选择其一。安装目标为 Ubuntu 24.04 的 GNOME 桌面，不包含 KDE、Xfce 或其他桌面环境的专用壁纸接口。

## 配置与维护

- 默认图库配置在 `~/.config/yingjing/library.json`，登录启动项在 `~/.config/autostart/io.github.yingjing.Wallpaper.desktop`。配置目录跟随 XDG_CONFIG_HOME。
- 用户版主程序目录为 `~/.local/share/yingjing`，应用入口为 `~/.local/share/applications/io.github.yingjing.Wallpaper.desktop`，命令链接为 `~/.local/bin/yingjing`。
- 更换轮播工具时，请先关闭映景的登录自启并退出，避免同时运行多个更换壁纸的程序。「恢复轮播前的壁纸」只恢复图片和显示方式。
- 更新用户版时可先执行 `~/.local/bin/yingjing --quit`，再重新运行 `./install.py`。自有配置和图片将保留。

## 验证与打包

```bash
/usr/bin/python3 -m pytest -q
./packaging/build-deb.sh
lintian dist/*.deb
```

测试依赖 python3-pytest，使用临时配置、内存 GSettings 和 Qt 离屏渲染。打包使用 dpkg-deb 和 desktop-file-validate，生成的安装包位于 `dist/` 目录。
