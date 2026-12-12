from __future__ import annotations

from contextlib import AbstractContextManager
from pathlib import Path
from typing import BinaryIO

from app.storage.base import StagedUpload, Storage


class S3Storage(Storage):
    def stage_stream(self, stream: BinaryIO, max_bytes: int) -> StagedUpload:
        raise NotImplementedError("S3 storage is not implemented in v1")

    def promote(self, temp_key: str, storage_key: str) -> None:
        raise NotImplementedError("S3 storage is not implemented in v1")

    def discard(self, temp_key: str) -> None:
        raise NotImplementedError("S3 storage is not implemented in v1")

    def delete(self, storage_key: str) -> None:
        raise NotImplementedError("S3 storage is not implemented in v1")

    def local_copy(self, storage_key: str) -> AbstractContextManager[Path]:
        raise NotImplementedError("S3 storage is not implemented in v1")

    def exists(self, storage_key: str) -> bool:
        raise NotImplementedError("S3 storage is not implemented in v1")
