"""Public API for log_record_time_aligner_py.

Exports the names documented in the README so that a single import line is
enough for callers:

    from log_record_time_aligner_py import LogRecord, TimeAligner
"""

from .core import LogRecord, TimeAligner

__all__ = ["LogRecord", "TimeAligner"]
