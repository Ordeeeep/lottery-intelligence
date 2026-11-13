"""Immutable archive of raw source payloads.

Every payload is written to ``data/raw/<provider>/<lottery>/<contest>.json``
before normalization. That makes collection auditable and lets us reprocess the
whole history without hitting the source again.
"""

from __future__ import annotations

from pathlib import Path

from ..logging import get_logger

_LOG = get_logger(__name__)


class RawStore:
    """Filesystem archive of raw payloads, one file per contest."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)

    def path_for(self, provider: str, lottery: str, contest: int) -> Path:
        """Location of the archived payload for a contest."""
        return self.root / provider / lottery / f"{contest}.json"

    def exists(self, provider: str, lottery: str, contest: int) -> bool:
        """Return whether the payload is already archived."""
        return self.path_for(provider, lottery, contest).is_file()

    def load(self, provider: str, lottery: str, contest: int) -> bytes | None:
        """Return the archived payload, or ``None`` when it is absent."""
        path = self.path_for(provider, lottery, contest)
        if not path.is_file():
            return None
        return path.read_bytes()

    def save(self, provider: str, lottery: str, contest: int, content: bytes) -> Path:
        """Archive a payload atomically (write to a temporary file, then rename)."""
        path = self.path_for(provider, lottery, contest)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        temporary.write_bytes(content)
        temporary.write_bytes(content)
        temporary.replace(path)
        _LOG.debug(
            "raw payload archived",
            extra={
                "context": {
                    "provider": provider,
                    "lottery": lottery,
                    "contest": contest,
                    "bytes": len(content),
                }
            },
        )
        return path


__all__ = ["RawStore"]
