# 映景 · 桌面壁纸轮播

适用于 Ubuntu GNOME 的中文桌面壁纸播放器。支持静态图片、视频和 GIF 混排，按顺序或随机轮播。壁纸保存在原位置，播放时在本机读取。

**[下载 Ubuntu 安装包（v1.1.1）](https://github.com/CGmoke/yingjing-wallpaper/releases/download/v1.1.1/yingjing-wallpaper_1.1.1_all.deb)** · [查看最新版本和校验文件](https://github.com/CGmoke/yingjing-wallpaper/releases/latest)

![映景正在播放富士山短片，壁纸库中勾选了 8 项中的 6 项，每 30 秒切换](docs/yingjing-1.1.1.png)

截图中的两段视频由 Ubuntu 社区壁纸制作，演示了图片和视频混排。[查看演示素材署名与许可](docs/credits.md)

## 快速安装

在 Ubuntu 24.04 GNOME 中下载上面的 `.deb` 文件，在下载目录打开终端并运行以下命令。

```bash
sudo apt install ./yingjing-wallpaper_1.1.1_all.deb
yingjing
```

首次打开时请点击「添加壁纸」，或将本地文件拖入窗口。安装包不含壁纸。已使用 `./install.py` 安装的用户可以按下方「更新应用」的说明升级。

## 播放动态壁纸

1. 在 Ubuntu 24.04 的 GNOME **X11** 会话中打开映景。用 `echo "$XDG_SESSION_TYPE"` 查看会话类型。Wayland 会话支持静态轮播及窗口内的视频预览，混排时自动跳过动态项。要启用动态桌面，可在登录界面选择用户后点齿轮，选择「Ubuntu on Xorg」。
2. 点「添加壁纸」选择本地 MP4、M4V、WebM、MOV、MKV 或 GIF 文件，也可点右侧箭头选择「添加动态壁纸」。映景使用 FFmpeg 读取视频，缩略图左上角会显示「动态」。
3. 点击预览右上角的播放按钮试播，双击可全屏观看。点击「仅循环此项」可把勾选范围改成当前视频并立即循环，点击「全选」可重新加入整个图库。
4. 要和图片混播，勾选需要的项目，设置切换间隔后开始轮播。比如设置 30 秒，8 秒的视频会循环到 30 秒再切换，较长的视频会在第 30 秒切换。只勾选一个视频时会持续循环。

动态壁纸静音播放，最高输出 1920 × 1080、24 帧/秒。多显示器共享一次解码，每个屏幕居中裁切铺满。关闭主窗口后继续播放。暂停、退出或在系统设置中手动更换壁纸会关闭动态层，显示下方的 GNOME 壁纸。锁屏及活动概览由 GNOME 管理。

## 更新应用

从 **v1.1.0** 开始，「轮播设置」右上角的「···」菜单提供「自动更新」和「检查更新」。默认在启动约 8 秒后和每隔 24 小时检查 GitHub 正式版。更新只访问发布元数据与版本附件，壁纸库和文件路径均保留在本机。

- **用户目录版**（`./install.py`）在后台下载并校验新版，原子替换程序目录。下次启动生效，也可点「··· → 重启应用更新至…」立即生效。
- **系统安装版**（`.deb`）会在后台下载，点击「··· → 安装…」并通过系统授权完成升级。完成后重启映景。
- **直接从源码启动**时，手动检查会提示可用版本，代码通过 Git 更新。
- **旧版本首次升级**需要安装一次 v1.1.1。已使用用户目录版的用户可以在新版源码目录按「从源码安装」安装依赖，运行 `~/.local/bin/yingjing --quit` 后再执行 `./install.py` 并重新打开应用。已使用系统包的用户请先退出映景，再执行上面的安装命令。

从 v1.1.1 起，映景优先通过 GitHub 正式版页面的跳转地址查询版本，必要时改用 GitHub API。若两条路径均不可用，手动检查会显示具体原因。

更新程序只接受更新的正式版本。安装前会验证 Ed25519 发布签名、SHA-256、文件名、包名、架构和版本。断网或验证失败时继续使用现有版本。可以关闭自动更新，再通过「检查更新」手动触发。

## 日常使用

从应用菜单搜索 **映景**。轮播期间关闭主窗口，程序会在后台继续运行。重新打开映景可回到同一个窗口。桌面支持托盘时，也可从托盘菜单暂停、切换下一张或退出。

| 操作 | 用法 |
| --- | --- |
| 导入图片 | 点击「添加壁纸」多选 JPG、PNG、WebP 或 BMP 文件，也可直接拖入窗口 |
| 导入文件夹 | 点「添加壁纸」右侧的箭头，选择「添加文件夹」。只读取当前层级，重复路径会跳过 |
| 选择内容 | 点缩略图右上角的勾选框。播放时点击已勾选图片会立即切换桌面 |
| 限定数量 | 在「播放数量」输入数字或点加减号。减少时从末尾取消勾选，增加时从前往后补选。点「全选」可全部加入 |
| 调整顺序 | 拖动缩略图排序，或用右键菜单移到最前、最后 |
| 调整频率 | 设置 1–999 秒、分钟或小时。顺序模式会循环，随机模式每轮尽量不重复 |
| 移除图片 | 右键移除单张，或点击「管理」选择多张再移除。管理模式的红色选择只用于移除 |
| 暂停或退出 | 暂停会保留当前静态壁纸，停止视频解码。右上角「···」可恢复轮播前的壁纸，或退出程序 |
| 在系统设置中换壁纸 | 从 1.0.1 起，在 GNOME 中更换壁纸或调整显示方式会自动暂停轮播。点击「继续轮播」可重新开始，之后恢复壁纸会回到你手动选的那张 |
| 登录自启 | 打开「登录时自动轮播」后，下次登录会在后台从上次播放的图片开始。要阻止下次自动播放，请关闭此开关 |

如果原有图片全部勾选，新图片会自动加入轮播。如果已经限制播放数量，新添加的图片需手动勾选。播放时请保留原文件位置，原图失效时会跳过，请重新添加移动后的文件。只勾选一张可固定显示，全部取消勾选则暂停。

快捷键包括 Ctrl+O 添加壁纸、Ctrl+Shift+O 添加文件夹、Ctrl+P 开始或暂停、F11 全屏预览、Esc 退出预览或取消管理、Ctrl+Q 退出。在壁纸库中可用方向键定位、空格勾选、回车预览、Ctrl+左右键排序、Delete 移除。

## 从源码安装

如需从源码安装到当前用户，在项目目录运行以下命令。如果依赖齐全可跳过第一条命令。

```bash
sudo apt install ffmpeg python3-cryptography gir1.2-gtk-3.0 pkexec python3-gi gir1.2-glib-2.0 python3-pil python3-pyqt5 python3-pyqt5.qtsvg gsettings-desktop-schemas dconf-gsettings-backend qtwayland5 webp-pixbuf-loader fonts-noto-cjk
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
lintian dist/yingjing-wallpaper_1.1.1_all.deb
```

测试依赖 python3-pytest 和 ffmpeg，使用临时配置、内存 GSettings 和 Qt 离屏渲染。打包使用 dpkg-deb 和 desktop-file-validate，生成的安装包位于 `dist/` 目录。


## 发布维护

维护者更新 `wallcycle/__init__.py`、`packaging/control`、变更记录、手册及下载链接的版本后，先运行测试并重新打包。使用 `PYTHONPATH=. /usr/bin/python3 packaging/sign.py` 对成品生成校验文件和签名。签名工具从维护者本机读取发布密钥，公钥位于 `wallcycle/updates.py`。

在 GitHub 创建与版本号对应的 `v主版本.次版本.补丁号` 草稿，上传 `yingjing-wallpaper_版本号_all.deb`、`SHA256SUMS` 及 `SHA256SUMS.sig`，检查齐全后发布为最新版。下载后可在同一目录运行 `sha256sum -c SHA256SUMS`。
