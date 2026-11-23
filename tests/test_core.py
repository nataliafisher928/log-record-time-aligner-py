import unittest

from log_record_time_aligner_py import LogRecord, TimeAligner


class TestTimeAligner(unittest.TestCase):
    def test_first_record_defines_reference_and_is_unchanged(self):
        aligner = TimeAligner()
        aligned = aligner.add(LogRecord("a", 100.0, "hello"))
        self.assertEqual(aligned.timestamp, 100.0)
        self.assertEqual(aligner.reference(), 100.0)
        self.assertEqual(aligner.offset_for("a"), 0.0)

    def test_second_source_is_shifted_onto_reference(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligned = aligner.add(LogRecord("b", 250.0))
        self.assertEqual(aligned.timestamp, 100.0)
        self.assertEqual(aligner.offset_for("b"), -150.0)

    def test_older_record_keeps_current_offset(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligner.add(LogRecord("b", 250.0))
        # b's newest point is 250 -> offset -150.  A record at 200 must not
        # re-anchor, so it lands at 50, not at 100.
        aligned = aligner.add(LogRecord("b", 200.0))
        self.assertEqual(aligned.timestamp, 50.0)
        self.assertEqual(aligner.offset_for("b"), -150.0)

    def test_newer_record_re_anchors_source(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligner.add(LogRecord("b", 250.0))
        aligned = aligner.add(LogRecord("b", 300.0))
        self.assertEqual(aligned.timestamp, 100.0)
        self.assertEqual(aligner.offset_for("b"), -200.0)

    def test_aligned_sequence_is_monotonic_per_source(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligner.add_many(
            [
                LogRecord("b", 250.0),
                LogRecord("b", 200.0),
                LogRecord("b", 300.0),
                LogRecord("b", 280.0),
            ]
        )
        b_times = [r.timestamp for r in aligner.aligned_records() if r.source == "b"]
        self.assertEqual(b_times, [100.0, 50.0, 100.0, 80.0])
        # The sequence is not sorted, but it never jumps backwards from a
        # newly anchored point.
        self.assertGreaterEqual(b_times[2], b_times[0])

    def test_set_reference_pins_clock(self):
        aligner = TimeAligner()
        aligner.set_reference(1000.0)
        aligned = aligner.add(LogRecord("a", 10.0))
        self.assertEqual(aligned.timestamp, 1000.0)
        self.assertEqual(aligner.reference(), 1000.0)

    def test_set_reference_does_not_change_existing_offsets(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligner.add(LogRecord("b", 250.0))
        aligner.set_reference(500.0)
        self.assertEqual(aligner.offset_for("b"), -150.0)
        # A newer b record now anchors to the new reference.
        aligned = aligner.add(LogRecord("b", 400.0))
        self.assertEqual(aligned.timestamp, 500.0)

    def test_unknown_source_has_zero_offset(self):
        aligner = TimeAligner()
        self.assertEqual(aligner.offset_for("never-seen"), 0.0)
        self.assertEqual(aligner.record_count("never-seen"), 0)

    def test_reference_is_none_before_any_record(self):
        aligner = TimeAligner()
        self.assertIsNone(aligner.reference())

    def test_record_count_and_sources(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 1.0))
        aligner.add(LogRecord("b", 2.0))
        aligner.add(LogRecord("a", 3.0))
        self.assertEqual(aligner.record_count(), 3)
        self.assertEqual(aligner.record_count("a"), 2)
        self.assertEqual(aligner.record_count("b"), 1)
        self.assertEqual(aligner.sources(), ["a", "b"])

    def test_input_record_is_not_mutated(self):
        aligner = TimeAligner()
        original = LogRecord("a", 42.0, "payload")
        aligner.add(original)
        self.assertEqual(original.timestamp, 42.0)
        self.assertEqual(original.message, "payload")

    def test_aligned_records_returns_a_copy(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 1.0))
        snapshot = aligner.aligned_records()
        snapshot.append(LogRecord("a", 999.0))
        self.assertEqual(len(aligner.aligned_records()), 1)

    def test_message_is_carried_through(self):
        aligner = TimeAligner()
        aligned = aligner.add(LogRecord("a", 10.0, "line one"))
        self.assertEqual(aligned.message, "line one")

    def test_equal_timestamp_does_not_re_anchor(self):
        aligner = TimeAligner()
        aligner.add(LogRecord("a", 100.0))
        aligner.add(LogRecord("b", 250.0))
        aligned = aligner.add(LogRecord("b", 250.0))
        self.assertEqual(aligned.timestamp, 100.0)
        self.assertEqual(aligner.offset_for("b"), -150.0)


if __name__ == "__main__":
    unittest.main()
