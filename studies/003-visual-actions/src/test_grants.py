"""Independent checks of the one-window action contract."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import Frame, Grant


class Fake:
    def __init__(self):
        self.frame = Frame(4, 'VEVTVA==')
        self.clicks = 0
        self.messages = []

    def request(self, command):
        self.messages.append(command)
        if command != 'approve 4 1325':
            return 'rejected 0'
        self.clicks += 1
        self.frame = Frame(5, 'QUZURVI=')
        return 'accepted 1'

    def count(self):
        return self.clicks

    def capture(self):
        return self.frame


class TestGrant(unittest.TestCase):
    def setUp(self):
        self.window = Fake()
        self.seen = self.window.capture()

    def test_approval_is_explicit(self):
        for value in [False, 'yes', 'True', 1, ['approve'], None]:
            with self.subTest(approval=value):
                g = Grant(self.window, self.seen, value)
                self.assertEqual(g.apply('1325'), dict(status='unapproved'))
        self.assertEqual(self.window.messages, [])

    def test_different_versions_and_different_pixels_stop(self):
        for change in [dict(generation=7), dict(image='VEVTUw==')]:
            with self.subTest(change=change):
                self.window.frame = replace(self.seen, **change)
                g = Grant(self.window, self.seen, True)
                self.assertEqual(g.apply('1325'), dict(status='changed'))
        self.assertEqual(self.window.messages, [])

    def test_request_needs_exact_displayed_format(self):
        for value in [1325, '1325\n', '1325 ', '13', '13250', '0132', 'xyz1', '', False, '１３２５', [], {}]:
            with self.subTest(value=value):
                g = Grant(self.window, self.seen, True)
                self.assertEqual(g.apply(value), dict(status='invalid'))
        self.assertEqual(self.window.messages, [])

    def test_mismatch_consumes_the_only_attempt(self):
        g = Grant(self.window, self.seen, True)
        self.assertEqual(g.apply('1243'), dict(status='mismatch'))
        self.assertEqual(g.apply('1325'), dict(status='spent'))
        self.assertEqual(self.window.count(), 0)
        self.assertEqual(self.window.messages, ['approve 4 1243'])

    def test_click_needs_fresh_result(self):
        self.window.request = lambda _: 'accepted 1'
        with self.assertRaises(RuntimeError):
            Grant(self.window, self.seen, True).apply('1325')

    def test_one_success_no_repeat(self):
        g = Grant(self.window, self.seen, True)
        self.assertEqual(g.apply('1325'), dict(status='applied', image='QUZURVI='))
        self.assertEqual(g.apply('1325'), dict(status='spent'))
        self.assertEqual(self.window.count(), 1)
        self.assertEqual(self.window.messages, ['approve 4 1325'])


if __name__ == '__main__':
    unittest.main()
