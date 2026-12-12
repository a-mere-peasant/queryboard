from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from app.exceptions import PayloadTooLargeError
from app.storage.base import StagedUpload


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.objects_dir = self.root / "objects"
        self.tmp_dir = self.root / "tmp"
        self.objects_dir.mkdir(parents=True, exist_ok=True)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, base: Path, key: str) -> Path:
        key_path = Path(key)
        if key_path.is_absolute() or ".." in key_path.parts:
            raise ValueError("Invalid storage key")
        candidate = (base / key_path).resolve()
        if base not in candidate.parents and candidate != base:
            raise ValueError("Storage key escapes the storage root")
        return candidate

    def stage_stream(self, stream: BinaryIO, max_bytes: int) -> StagedUpload:
        digest = hashlib.sha256()
        size = 0
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, dir=self.tmp_dir) as handle:
                temp_path = Path(handle.name)
                while chunk := stream.read(1024 * 1024):
                    size += len(chunk)
                    if size > max_bytes:
                        raise PayloadTooLargeError(
                            f"Upload exceeds the {max_bytes} byte limit"
                        )
                    digest.update(chunk)
                    handle.write(chunk)
            relative = temp_path.relative_to(self.root).as_posix()
            return StagedUpload(relative, size, digest.hexdigest())
        except Exception:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            raise

    def promote(self, temp_key: str, storage_key: str) -> None:
        source = self._safe_path(self.root, temp_key)
        destination = self._safe_path(self.objects_dir, storage_key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, destination)

    def discard(self, temp_key: str) -> None:
        self._safe_path(self.root, temp_key).unlink(missing_ok=True)

    def delete(self, storage_key: str) -> None:
        self._safe_path(self.objects_dir, storage_key).unlink(missing_ok=True)

    def exists(self, storage_key: str) -> bool:
        return self._safe_path(self.objects_dir, storage_key).exists()

    @contextmanager
    def local_copy(self, storage_key: str) -> Iterator[Path]:
        source = self._safe_path(self.objects_dir, storage_key)
        descriptor, temp_name = tempfile.mkstemp(dir=self.tmp_dir)
        os.close(descriptor)
        destination = Path(temp_name)
        try:
            shutil.copyfile(source, destination)
            yield destination
        finally:
            destination.unlink(missing_ok=True)
