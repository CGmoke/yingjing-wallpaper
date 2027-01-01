#!/bin/bash
umask 022
set -euo pipefail
cd "$(dirname "$0")/.."
staging=$(mktemp -d)
trap 'rm -rf -- "$staging"' EXIT
mkdir -p "$staging/DEBIAN" dist
chmod 755 "$staging" "$staging/DEBIAN"
install -m644 packaging/control "$staging/DEBIAN/control"
/usr/bin/python3 install.py --stage "$staging"
doc="$staging/usr/share/doc/yingjing-wallpaper"
mkdir -p "$doc" "$staging/usr/share/man/man1"
install -m644 packaging/copyright "$doc/copyright"
gzip -9n -c packaging/changelog > "$doc/changelog.gz"
gzip -9n -c packaging/yingjing.1 > "$staging/usr/share/man/man1/yingjing.1.gz"
desktop-file-validate "$staging"/usr/share/applications/*.desktop
dpkg-deb --root-owner-group --build "$staging" dist/
