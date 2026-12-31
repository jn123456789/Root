import unittest

import main


class WoodlandMapTest(unittest.TestCase):
    def test_clearing_data(self):
        self.assertEqual(len(main.CLEARINGS), 12)
        self.assertEqual({n for n, clearing in main.CLEARINGS.items() if clearing.ruin},
                         {6, 10, 11, 12})
        self.assertEqual(main.CLEARINGS[11].slots, 3)

    def test_paths_are_bidirectional(self):
        self.assertEqual(main.adjacent_clearings(1), [5, 9, 10])
        self.assertEqual(main.adjacent_clearings(12), [4, 7, 9, 10, 11])
        for a, b in main.PATHS:
            self.assertIn(a, main.adjacent_clearings(b))
            self.assertIn(b, main.adjacent_clearings(a))

    def test_unknown_clearing_is_rejected(self):
        with self.assertRaises(ValueError):
            main.adjacent_clearings(13)


if __name__ == "__main__":
    unittest.main()
