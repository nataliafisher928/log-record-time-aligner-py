# log-record-time-aligner-py

Aligns records from different sources by monotonically shifting their timestamps onto a shared reference clock.

## Usage

```python
from log_record_time_aligner_py import LogRecord, TimeAligner

aligner = TimeAligner()

# The first record seen defines the reference clock and is left unchanged.
aligner.add(LogRecord("service-a", 100.0, "started"))

# A record from another source is shifted so it lands on the reference.
aligned = aligner.add(LogRecord("service-b", 250.0, "ready"))
assert aligned.timestamp == 100.0

# Older records from a source keep the offset already in force, so the
# aligned timeline never jumps backwards for that source.
aligner.add(LogRecord("service-b", 200.0))

for record in aligner.aligned_records():
    print(record.source, record.timestamp, record.message)
```

## Why this exists

Logs collected from several machines rarely share a clock.  Comparing them
requires a single timeline, and the usual fix -- subtracting each source's
first observed timestamp -- breaks as soon as a source is restarted or its
clock drifts.  This library learns an offset per source and only re-anchors
when a source reports something newer than its last anchor.  The trade-off is
deliberate: an aligned sequence is monotonic per source, but it is not sorted
across sources, because re-anchoring one source does not retroactively move
its earlier records.

## Edge you will hit

A record older than its source's current anchor is shifted by the offset
already in force, not by a freshly computed one.  That keeps the per-source
sequence monotonic, but it means an out-of-order record can land before its
predecessor in the aligned output.  If you need a globally sorted view, sort
the result of `aligned_records()` yourself.

## API

- `LogRecord(source, timestamp, message="")` -- a raw record.
- `TimeAligner()` -- holds offsets and the reference clock.
  - `add(record)` -- ingest one record, returns the aligned copy.
  - `add_many(records)` -- ingest a list, returns aligned copies.
  - `set_reference(timestamp)` -- pin the shared reference clock.
  - `reference()` -- the reference clock, or `None` if nothing was seen.
  - `offset_for(source)` -- current offset for a source (`0.0` if unknown).
  - `aligned_records()` -- a copy of the aligned records in ingestion order.
  - `sources()` -- source names in first-seen order.
  - `record_count(source=None)` -- total or per-source record count.

## Performance

The window keeps a bounded buffer, so `push` is constant time and memory does not
grow with the length of the stream. `peak` and `trough` are linear in the window
size, which is the trade that keeps `push` cheap.

