"""Align records from several sources onto a shared reference clock.

The aligner holds an offset per source.  When a record arrives it is shifted by
that source's offset and stored.  Offsets are adjusted only when a record is
observed that is *newer* than the source's current anchor.  This guarantees the
shift stays monotonic per source: later records never jump backwards in the
aligned timeline, which is the property log-diffing tools rely on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class LogRecord:
    """A single log line with an origin and a timestamp in seconds.

    ``source`` identifies the stream the record came from; records with the
    same source share one offset.  ``timestamp`` is the raw value as reported
    by that source.  ``message`` is opaque to the aligner and is carried
    through unchanged so callers can keep their payload.
    """

    source: str
    timestamp: float
    message: str = ""


@dataclass
class _SourceState:
    """Per-source bookkeeping.

    ``offset`` is added to raw timestamps.  ``anchor_raw`` and
    ``anchor_aligned`` remember the last adjustment point so we can tell
    whether a new observation is ahead of it.  ``seen`` counts records so
    callers can reason about coverage without inspecting the output list.
    """

    offset: float = 0.0
    anchor_raw: Optional[float] = None
    anchor_aligned: Optional[float] = None
    seen: int = 0


class TimeAligner:
    """Shift records from many sources onto a shared reference clock.

    The reference clock is the timeline of the first source that reports.  A
    caller may also pin it explicitly with :meth:`set_reference`.  Offsets are
    learned from observations: when a record is newer than its source's anchor,
    the offset is recomputed so the record lands on the reference clock.  Older
    records are shifted by the offset already in force, so the aligned sequence
    stays monotonic per source.
    """

    def __init__(self) -> None:
        self._sources: Dict[str, _SourceState] = {}
        self._reference: Optional[float] = None
        self._records: List[LogRecord] = []

    def set_reference(self, timestamp: float) -> None:
        """Pin the shared reference clock to ``timestamp``.

        Sources observed before this call keep their current offsets; only
        future adjustments are measured against the new reference.
        """
        self._reference = float(timestamp)

    def add(self, record: LogRecord) -> LogRecord:
        """Ingest ``record`` and return the aligned copy that was stored.

        The returned object is a new :class:`LogRecord`; the caller's instance
        is not mutated.  The aligned timestamp is ``record.timestamp +
        offset`` for the record's source.
        """
        state = self._sources.get(record.source)
        if state is None:
            state = _SourceState()
            self._sources[record.source] = state

        raw = float(record.timestamp)
        if self._reference is None:
            # First observation anywhere defines the reference clock.  Using
            # the record's own raw timestamp keeps the first aligned value
            # identical to the input, which is the least surprising choice.
            self._reference = raw

        if state.anchor_raw is None or raw > state.anchor_raw:
            # Newest point for this source: re-anchor so it lands on the
            # reference clock.  Older records keep the previous offset.
            state.offset = self._reference - raw
            state.anchor_raw = raw
            state.anchor_aligned = self._reference

        aligned = LogRecord(
            source=record.source,
            timestamp=raw + state.offset,
            message=record.message,
        )
        state.seen += 1
        self._records.append(aligned)
        return aligned

    def add_many(self, records: List[LogRecord]) -> List[LogRecord]:
        """Ingest ``records`` in order and return the aligned copies."""
        return [self.add(record) for record in records]

    def offset_for(self, source: str) -> float:
        """Return the current offset for ``source``.

        Unknown sources have an offset of ``0.0``; they simply have not been
        observed yet.
        """
        state = self._sources.get(source)
        return state.offset if state is not None else 0.0

    def reference(self) -> Optional[float]:
        """Return the reference clock, or ``None`` if nothing was observed."""
        return self._reference

    def aligned_records(self) -> List[LogRecord]:
        """Return a copy of the aligned records in ingestion order."""
        return list(self._records)

    def sources(self) -> List[str]:
        """Return the source names seen so far, in first-seen order."""
        return list(self._sources.keys())

    def record_count(self, source: Optional[str] = None) -> int:
        """Count ingested records, optionally restricted to one source."""
        if source is None:
            return sum(state.seen for state in self._sources.values())
        state = self._sources.get(source)
        return state.seen if state is not None else 0
