#!/usr/bin/python3
"""Sign exactly one versioned release. Keep the private key outside the tree."""
import hashlib
from pathlib import Path

from cryptography.hazmat.primitives import serialization

from wallcycle import VERSION
from wallcycle.updates import PUBLIC_KEY, filename

key_path = Path.home() / ".local/state/yingjing-release/signing.pem"
private = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
if public != PUBLIC_KEY:
    raise SystemExit("签名密钥与映景发布公钥不匹配")
package = Path("dist") / filename(VERSION)
data = f"{hashlib.sha256(package.read_bytes()).hexdigest()}  {package.name}\n".encode("ascii")
(package.parent / "SHA256SUMS").write_bytes(data)
(package.parent / "SHA256SUMS.sig").write_bytes(private.sign(data))
