#!/usr/bin/python3
"""Install a standalone per-user copy, or stage the same files for dpkg."""

import argparse
import os
import shutil
from pathlib import Path

from wallcycle.desktop import APP_ID, desktop_entry


SOURCE = Path(__file__).resolve().parent


def install(prefix, stage=None):
    root = prefix / "share" / "yingjing"

    def target(path):
        return stage / path.relative_to("/") if stage else path

    modules = target(root / "wallcycle")
    modules.mkdir(parents=True, exist_ok=True)
    for file in [*sorted((SOURCE / "wallcycle").glob("*.py")), SOURCE / "wallcycle" / "icon.svg"]:
        shutil.copyfile(file, modules / file.name)
    main = target(root / "yingjing.py")
    shutil.copyfile(SOURCE / "yingjing.py", main)
    main.chmod(0o755)
    launcher = target(prefix / "bin" / "yingjing")
    launcher.parent.mkdir(parents=True, exist_ok=True)
    if launcher.is_symlink() and os.readlink(launcher) == "../share/yingjing/yingjing.py":
        pass
    elif launcher.is_symlink() or launcher.exists():
        raise FileExistsError(f"已有同名文件，请检查 {launcher}")
    else:
        launcher.symlink_to("../share/yingjing/yingjing.py")
    entry = target(prefix / "share" / "applications" / (APP_ID + ".desktop"))
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(desktop_entry(root), encoding="utf-8")
    if not stage:
        print(f"已安装映景，请在应用菜单搜索“映景”或运行 {launcher}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=Path, help="在指定目录内构建系统安装包")
    args = parser.parse_args()
    install(Path("/usr") if args.stage else Path.home() / ".local", args.stage)
