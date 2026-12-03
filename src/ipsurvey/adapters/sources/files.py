"""Hash de arquivos grandes em blocos."""

import hashlib
from pathlib import Path


def sha256_file(path: Path, block: int = 1 << 20) -> tuple[str, int]:
    """SHA-256 e tamanho em bytes de `path`, lendo em blocos de `block` bytes."""
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while chunk := f.read(block):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size
