from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol


@dataclass(frozen=True)
class StagedUpload:
    temp_key: str
    size_bytes: int
    sha256: str


class Storage(Protocol):
    def stage_stream(self, stream: BinaryIO, max_bytes: int) -> StagedUpload: ...

    def promote(self, temp_key: str, storage_key: str) -> None: ...

    def discard(self, temp_key: str) -> None: ...

    def delete(self, storage_key: str) -> None: ...

    def local_copy(self, storage_key: str) -> AbstractContextManager[Path]: ...

    def exists(self, storage_key: str) -> bool: ...
