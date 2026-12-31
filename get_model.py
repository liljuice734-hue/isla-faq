"""Downloads the language model once (about 24 MB) and checks it is exactly the expected file.
Model: sentence-transformers/all-MiniLM-L6-v2, Apache 2.0 licence."""
import hashlib
import os
import socket
import sys
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
FILES = {
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
    "tokenizer.json": ("tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
}
TARGET = Path(__file__).resolve().parent / "model"

if os.environ.get("FORCE_IPV4") == "1":
    original = socket.getaddrinfo
    socket.getaddrinfo = lambda host, port, family=0, *rest, **more: original(host, port, socket.AF_INET, *rest, **more)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    TARGET.mkdir(exist_ok=True)
    for name, (remote, expected) in FILES.items():
        path, partial = TARGET / name, TARGET / (name + ".part")
        if path.exists() and digest(path) == expected:
            print(f"{name}: ready")
            continue
        for _ in range(8):  # carries on from where a dropped connection stopped
            done = partial.stat().st_size if partial.exists() else 0
            request = urllib.request.Request(BASE + remote, headers={"Range": f"bytes={done}-"} if done else {})
            try:
                with urllib.request.urlopen(request, timeout=30) as reply:
                    with partial.open("ab" if reply.status == 206 else "wb") as out:
                        while block := reply.read(65536):
                            out.write(block)
                break
            except OSError as error:
                print(f"{name}: connection dropped ({error}), trying again")
        if not partial.exists() or digest(partial) != expected:
            partial.unlink(missing_ok=True)
            print(f"{name}: the download is not the expected file, so it was removed. Run this again.", file=sys.stderr)
            return 1
        partial.replace(path)
        print(f"{name}: downloaded and checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
