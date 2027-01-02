"""Exercise release discovery, signature checks and local upgrades in isolation."""

import hashlib
import json
import subprocess
from types import SimpleNamespace
from contextlib import nullcontext
from urllib.error import HTTPError, URLError

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from wallcycle import updates


@pytest.fixture
def release(tmp_path, monkeypatch):
    private = Ed25519PrivateKey.generate()
    key = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    monkeypatch.setattr(updates, "PUBLIC_KEY", key)
    monkeypatch.setattr(updates, "CACHE", tmp_path / "downloads")
    root = tmp_path / "share" / "yingjing"
    root.mkdir(parents=True)
    (root / "yingjing.py").write_text("old")
    monkeypatch.setattr(updates, "USER_ROOT", root)
    monkeypatch.setattr(updates, "ROOT", root)
    version = "1.10.0"
    archive = tmp_path / updates.filename(version)
    stage = tmp_path / "build"
    control = stage / "DEBIAN/control"
    control.parent.mkdir(parents=True)
    control.write_text(f"Package: yingjing-wallpaper\nVersion: {version}\nArchitecture: all\n"
                       "Maintainer: Test <test@local.invalid>\nDescription: test upgrade\n")
    app = stage / "usr/share/yingjing"
    (app / "wallcycle").mkdir(parents=True)
    (app / "yingjing.py").write_text("new")
    (app / "wallcycle/__init__.py").write_text(f'VERSION = "{version}"')
    subprocess.run(["dpkg-deb", "-b", str(stage), str(archive)], check=True)
    payload = archive.read_bytes()
    digest = f"{hashlib.sha256(payload).hexdigest()}  {archive.name}\n".encode()
    files = {"latest": json.dumps({"tag_name": "v" + version}).encode(),
             archive.name: payload, "SHA256SUMS": digest, "SHA256SUMS.sig": private.sign(digest)}

    def download(url, limit):
        assert url.startswith(("https://github.com/CGmoke/yingjing-wallpaper/releases/download/v1.10.0/",
                               updates.LATEST))
        data = files[url.split("/")[-1]]
        assert len(data) <= limit
        return data

    def unavailable(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr(updates, "urlopen", unavailable)
    monkeypatch.setattr(updates, "download", download)
    return root, files, version


def test_stable_versions_only(release):
    _, files, version = release
    assert updates.latest("1.9.5") == version
    assert not updates.latest(version)
    assert not updates.latest("2.0.0")
    for entry in ({"draft": True}, {"prerelease": True}, {"tag_name": "v2.0.0-beta"},
                  {"tag_name": "../unknown"}):
        files["latest"] = json.dumps({"tag_name": "v2.0.0", **entry}).encode()
        assert not updates.latest()


def test_verified_exchange(app, release, tmp_path):
    root, files, version = release
    config = tmp_path / "library.json"
    config.write_text("用户图库")
    updater = updates.Updates(app)
    updater.manual = True
    updater._worker()
    assert updater.installed == version
    assert (root / "yingjing.py").read_text() == "new"
    assert config.read_text() == "用户图库"


@pytest.mark.parametrize("tamper", ["SHA256SUMS", "SHA256SUMS.sig", "deb"])
def test_corrupt_update_leaves_install_intact(app, release, tamper):
    root, files, version = release
    files[updates.filename(version) if tamper == "deb" else tamper] = b"tampered"
    with pytest.raises((ValueError, InvalidSignature)):
        updates.fetch(version)
    assert (root / "yingjing.py").read_text() == "old"


def test_disabled_and_offline(app, tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "DISABLED", tmp_path / "disabled")
    updater = updates.Updates(app)
    updater.enable(False)
    updater.automatic()
    assert not updater.busy
    monkeypatch.setattr(updates, "latest", lambda: (_ for _ in ()).throw(OSError()))
    messages = []
    updater.message.connect(messages.append)
    updater.manual = True
    updater._worker()
    assert not updater.busy and "网络" in messages[-1]


def test_failed_extraction_keeps_launcher(release, tmp_path):
    root, _, _ = release
    broken = tmp_path / "bad.deb"
    broken.write_bytes(b"damaged")
    with pytest.raises(subprocess.CalledProcessError):
        updates.install_user(broken, root)
    assert (root / "yingjing.py").read_text() == "old"

def test_public_redirect_works_without_api(monkeypatch):
    def redirect(request, timeout):
        assert request.full_url == updates.RELEASES + "/latest"
        assert request.get_method() == "HEAD"
        return nullcontext(SimpleNamespace(url=updates.RELEASES + "/tag/v1.10.0"))

    monkeypatch.setattr(updates, "urlopen", redirect)
    monkeypatch.setattr(updates, "download", lambda *_: pytest.fail("unexpected API call"))
    assert updates.latest("1.9.0") == "1.10.0"
    assert not updates.latest("1.10.0")


@pytest.mark.parametrize("location", ["https://example.org/releases/tag/v8.0.0",
                                      updates.RELEASES + "/tag/v2.0.0-beta",
                                      updates.RELEASES + "/tag/v2.0.0/../bad",
                                      updates.RELEASES + "/latest"])
def test_unexpected_redirect_uses_api(release, monkeypatch, location):
    monkeypatch.setattr(updates, "urlopen",
                        lambda *a, **kw: nullcontext(SimpleNamespace(url=location)))
    assert updates.latest("1.0.0") == release[2]


@pytest.mark.parametrize("code, reason, hint", [(403, "rate limit exceeded", "限制"),
                                               (429, "Too Many Requests", "限制"),
                                               (503, "Service Unavailable", "503")])
def test_github_status_message(app, monkeypatch, code, reason, hint):
    def denied(request, **kwargs):
        raise HTTPError(request.full_url, code, reason, {}, None)

    monkeypatch.setattr(updates, "urlopen", denied)
    updater = updates.Updates(app)
    updater.manual = True
    messages = []
    updater.message.connect(messages.append)
    updater._worker()
    assert hint in messages[-1] and "网络" not in messages[-1]
    assert not updater.busy
