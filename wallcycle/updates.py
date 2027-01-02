"""Signed, stable GitHub releases for the two supported installation layouts."""

import ctypes
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PyQt5.QtCore import QObject, QTimer, QProcess, pyqtSignal

from . import VERSION
from .desktop import ROOT
from .library import atomic_write, config_home

REPO = "CGmoke/yingjing-wallpaper"
RELEASES = f"https://github.com/{REPO}/releases"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
STABLE = re.compile(r"v[0-9]{1,6}(?:\.[0-9]{1,6}){2}")
AGENT = {"User-Agent": f"Yingjing/{VERSION}"}
PUBLIC_KEY = bytes.fromhex("2603ab30ead25fc658b49545f3a1fb4d73ad38a822c45822fbe3e853906a6409")
USER_ROOT = Path.home() / ".local/share/yingjing"
SYSTEM_ROOT = Path("/usr/share/yingjing")
DISABLED = config_home() / "yingjing" / "no-auto-update"
CACHE = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "yingjing/updates"


def download(url, limit):
    request = Request(url, headers=AGENT)
    with urlopen(request, timeout=15) as response:
        if not response.url.startswith("https://"):
            raise ValueError("下载链接无效")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("文件超出大小限制")
    return data


def _release_tag():
    # The public latest redirect works independently of the REST API quota.
    # Only accept an exact stable tag URL in this repository.
    request = Request(RELEASES + "/latest", method="HEAD", headers=AGENT)
    try:
        with urlopen(request, timeout=8) as response:
            prefix = RELEASES + "/tag/"
            if response.url.startswith(prefix):
                tag = response.url[len(prefix):]
                if STABLE.fullmatch(tag):
                    return tag
    except (OSError, HTTPException):
        pass

    data = json.loads(download(LATEST, 1024 * 1024))
    if not isinstance(data, dict):
        raise ValueError("版本信息无效")
    tag = data.get("tag_name", "")
    if data.get("draft") or data.get("prerelease"):
        return ""
    if not isinstance(tag, str) or not STABLE.fullmatch(tag):
        return ""
    return tag


def latest(current=VERSION):
    tag = _release_tag()
    if not tag:
        return ""
    version = tag[1:]
    if tuple(map(int, version.split("."))) <= tuple(map(int, current.split("."))):
        return ""
    return version


def filename(version):
    return f"yingjing-wallpaper_{version}_all.deb"


def verify(version, package, manifest, signature):
    # Bind both version and file contents to the release key shipped with the app.
    key = Ed25519PublicKey.from_public_bytes(PUBLIC_KEY)
    key.verify(signature, manifest)
    expected = f"{hashlib.sha256(package).hexdigest()}  {filename(version)}\n"
    if manifest != expected.encode("ascii"):
        raise ValueError("安装包版本或校验值不匹配")


def fetch(version):
    base = f"{RELEASES}/download/v{version}/"
    manifest = download(base + "SHA256SUMS", 2048)
    signature = download(base + "SHA256SUMS.sig", 64)
    package = download(base + filename(version), 16 * 1024 * 1024)
    verify(version, package, manifest, signature)
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = CACHE / filename(version)
    write_asset(dest, package)
    write_asset(dest.with_suffix(".sha256"), manifest)
    write_asset(dest.with_suffix(".sig"), signature)
    return dest


def write_asset(dest, data):
    with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as output:
        try:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
            output.close()
            os.replace(output.name, dest)
        finally:
            Path(output.name).unlink(missing_ok=True)


def check_package(package, version):
    fields = subprocess.check_output(["/usr/bin/dpkg-deb", "-f", str(package),
                                      "Package", "Version", "Architecture"], text=True)
    if fields.splitlines() != ["Package: yingjing-wallpaper", f"Version: {version}", "Architecture: all"]:
        raise ValueError("安装包信息不匹配")


def install_user(package, root):
    # Both directories reside on the same filesystem. RENAME_EXCHANGE keeps
    # the launcher valid even when the application exits during the upgrade.
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".yingjing-") as tmp:
        subprocess.run(["/usr/bin/dpkg-deb", "-x", str(package), tmp], check=True)
        new = Path(tmp) / "usr/share/yingjing"
        if not (new / "yingjing.py").is_file() or not (new / "wallcycle/__init__.py").is_file():
            raise ValueError("安装包缺少主程序")
        if any(p.name not in {"yingjing.py", "wallcycle", "__pycache__"} for p in root.iterdir()):
            raise ValueError("程序目录含有其他文件，已停止自动替换")
        libc = ctypes.CDLL(None, use_errno=True)
        # AT_FDCWD = -100, RENAME_EXCHANGE = 2 on Ubuntu Linux.
        if libc.renameat2(-100, os.fsencode(new), -100, os.fsencode(root), 2):
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err))


class Updates(QObject):
    message = pyqtSignal(str)
    checked = pyqtSignal(str, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.busy = False
        self.manual = False
        self.ready = ""
        self.installer = QProcess(self)
        self.installer.finished.connect(self._system_finished)
        self.installer.errorOccurred.connect(self._system_error)
        self.installed = ""
        self.installing = ""
        self.checked.connect(self._complete)
        self.daily = QTimer(self, interval=24 * 3600 * 1000)
        self.daily.timeout.connect(self.automatic)
        if ROOT in (USER_ROOT, SYSTEM_ROOT):
            self.daily.start()
            QTimer.singleShot(8000, self.automatic)

    def automatic(self):
        if not DISABLED.exists() and not self.busy and not self.installed:
            self.check(False)

    def enable(self, enabled):
        try:
            if enabled:
                DISABLED.unlink(missing_ok=True)
                self.automatic()
            else:
                atomic_write(DISABLED, "disabled\n")
        except OSError:
            self.message.emit("无法保存更新偏好，请检查配置目录权限。")

    def check(self, manual=True):
        if self.busy:
            if manual:
                self.manual = True
                self.message.emit("正在检查更新…")
            return
        if self.installed:
            self.message.emit(f"已安装 {self.installed}，下次启动生效。")
            return
        self.busy = True
        self.manual = manual
        if manual:
            self.message.emit("正在检查更新…")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        operation = "检查更新"
        try:
            version = latest()
            if version and ROOT in (SYSTEM_ROOT, USER_ROOT):
                operation = "下载更新"
                path = fetch(version)
                check_package(path, version)
            self.checked.emit(version, "")
        except HTTPError as exc:
            if exc.code == 429 or (exc.code == 403 and (
                    (exc.headers or {}).get("X-RateLimit-Remaining") == "0"
                    or "rate limit" in str(exc.reason).lower())):
                self.checked.emit("", "GitHub 暂时限制了请求次数，请稍后重试。")
            elif exc.code == 404 and operation == "下载更新":
                self.checked.emit("", "新版安装包或签名文件尚不可用，请稍后重试。")
            else:
                self.checked.emit("", f"{operation}失败，GitHub 返回 HTTP {exc.code}。")
        except (URLError, TimeoutError, ConnectionError, HTTPException):
            self.checked.emit("", f"{operation}失败，请检查网络连接后重试。")
        except (ValueError, TypeError, AttributeError, InvalidSignature, subprocess.SubprocessError):
            self.checked.emit("", "版本信息无效，请稍后重试。" if operation == "检查更新"
                              else "更新校验失败，已取消安装。")
        except OSError:
            self.checked.emit("", "检查更新失败，请检查网络连接后重试。" if operation == "检查更新"
                              else "无法保存或读取安装包，请检查缓存目录权限和磁盘空间。")

    def _complete(self, version, error):
        self.busy = False
        if not self.manual and DISABLED.exists():
            return
        if error or not version:
            if self.manual or error.startswith("更新校验"):
                self.message.emit(error or f"当前已是最新版 v{VERSION}")
            return
        if ROOT == USER_ROOT:
            package = CACHE / filename(version)
            try:
                install_user(package, ROOT)
            except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
                self.message.emit("安装更新失败，请检查程序目录和磁盘空间。")
                return
            self._installed(version)
            self.message.emit(f"已自动更新至 v{version}，下次启动生效。")
        elif ROOT == SYSTEM_ROOT:
            self.ready = version
            self.message.emit(f"新版 v{version} 已下载，请从更多菜单确认安装。")
        else:
            self.message.emit(f"发现新版 v{version}，请在源码目录更新 Git。")

    def _installed(self, version):
        self.installed = version
        self.ready = ""
        package = CACHE / filename(version)
        for target in [package, package.with_suffix(".sig"), package.with_suffix(".sha256")]:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass

    def install_system(self):
        if not self.ready or self.busy or ROOT != SYSTEM_ROOT:
            return
        package = CACHE / filename(self.ready)
        try:
            verify(self.ready, package.read_bytes(), package.with_suffix(".sha256").read_bytes(),
                   package.with_suffix(".sig").read_bytes())
            check_package(package, self.ready)
        except (OSError, InvalidSignature, ValueError, subprocess.SubprocessError):
            self.ready = ""
            self.message.emit("安装包校验失败，请重新检查更新。")
            return
        self.busy = True
        self.installing = self.ready
        self.installer.start("/usr/bin/pkexec", ["/usr/bin/apt-get", "--no-remove", "-y",
                                                 "install", str(package)])

    def _system_error(self, error):
        if error == QProcess.FailedToStart:
            self.busy = False
            self.message.emit("无法打开系统授权窗口，请检查 pkexec。")

    def _system_finished(self, code, status):
        self.busy = False
        if code or status != QProcess.NormalExit:
            self.message.emit("系统安装已取消或失败，可从更多菜单重试。")
            return
        self._installed(self.installing)
        self.message.emit(f"已更新至 v{self.installed}，下次启动生效。")
