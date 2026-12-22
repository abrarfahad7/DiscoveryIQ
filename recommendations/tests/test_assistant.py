import unittest
from discoveriq.assistant import constraints


class AssistantTest(unittest.TestCase):
    def test_followup_and_boundaries(self):
        low, high, score = constraints("funny after 2010\nbefore 2020\nabove 7")
        self.assertEqual((low, high), (2011, 2019))
        self.assertTrue(7 < score < 7.01)
        self.assertEqual(constraints("since 2000 rated 8.5"), (2000, 3000, 8.5))
