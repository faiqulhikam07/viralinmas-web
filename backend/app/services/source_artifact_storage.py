from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SourceArtifactDownload:
    """Adapter output containing bytes only; paths and credentials stay internal."""

    chunks: Iterable[bytes]
    content_length: int | None = None


class SourceArtifactStorage(Protocol):
    """Future sanitized artifact store boundary.

    Implementations resolve the logical artifact reference internally. They
    must never return a filesystem path, bucket credential, or storage token.
    """

    def open_download(
        self,
        *,
        artifact_reference: str,
        checksum_sha256: str | None,
    ) -> SourceArtifactDownload: ...


def get_source_artifact_storage() -> SourceArtifactStorage | None:
    """No storage choice is approved for V1, so delivery fails closed."""
    return None
