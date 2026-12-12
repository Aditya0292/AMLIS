"""External I/O, point-in-time store, data-integrity gate (staleness, range, cross-source)."""

from services.data_plane.store import PointInTimeStore

__all__ = ["PointInTimeStore"]
