import unittest
import random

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


class WoodlandBoardTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()

    def test_ruins_occupy_slots_and_boards_are_independent(self):
        self.assertEqual(self.board.clearings[6].available_slots, 1)
        self.board.clearings[6].add_building("cats", "sawmill")
        with self.assertRaises(ValueError):
            self.board.clearings[6].add_building("cats", "workshop")
        self.assertEqual(main.WoodlandBoard().clearings[6].available_slots, 1)

    def test_rule_counts_warriors_and_buildings_and_birds_win_ties(self):
        clearing = self.board.clearings[5]
        clearing.add_building("cats", "workshop")
        self.board.place_warriors(5, "mice", 1)
        self.assertIsNone(clearing.ruler())
        self.board.place_warriors(5, "birds", 1)
        self.assertEqual(clearing.ruler(), "birds")
        self.board.place_warriors(5, "cats", 1)
        self.assertEqual(clearing.ruler(), "cats")

    def test_move_requires_a_path_rule_and_enough_warriors(self):
        self.board.place_warriors(1, "cats", 2)
        self.board.move_warriors("cats", 1, 5, 1)
        self.assertEqual(self.board.clearings[1].warriors["cats"], 1)
        self.assertEqual(self.board.clearings[5].warriors["cats"], 1)
        for source, destination, count in ((1, 3, 1), (1, 5, 2), (1, 5, 0)):
            with self.assertRaises(ValueError):
                self.board.move_warriors("cats", source, destination, count)
        self.assertEqual(self.board.clearings[1].warriors["cats"], 1)
        self.assertEqual(self.board.clearings[5].warriors["cats"], 1)

        self.board.place_warriors(9, "mice", 2)
        self.board.place_warriors(1, "mice", 1)
        with self.assertRaises(ValueError):
            self.board.move_warriors("cats", 1, 9, 1)

    def test_dominance_conditions(self):
        for number in (1, 6, 8):
            self.board.place_warriors(number, "mice", 1)
        self.assertTrue(self.board.meets_dominance("mice", "fox"))
        self.assertFalse(self.board.meets_dominance("mice", "bird"))
        self.board.place_warriors(3, "mice", 1)
        self.assertTrue(self.board.meets_dominance("mice", "bird"))
        with self.assertRaises(ValueError):
            self.board.meets_dominance("mice", "cats")


class SharedDeckTest(unittest.TestCase):
    def test_draw_has_unique_card_objects_and_bird_matches_suits(self):
        deck = main.SharedDeck(random.Random(1))
        cards = deck.draw(60)
        self.assertEqual(len(cards), 54)
        self.assertEqual(len(set(cards)), 54)
        self.assertIn("Favor of the Mice", [card.name for card in cards])
        self.assertEqual(deck.draw(), [])
        self.assertTrue(next(card for card in cards if card.suit == "bird").matches("fox"))
        self.assertFalse(next(card for card in cards if card.suit == "mouse").matches("fox"))

    def test_discarded_cards_are_recycled_after_draw_pile_is_exhausted(self):
        deck = main.SharedDeck(random.Random(2))
        cards = deck.draw(54)
        regular = [card for card in cards if card.kind != "dominance"][:2]
        for card in regular:
            deck.discard(card)
        self.assertEqual(set(deck.draw(3)), set(regular))
        self.assertEqual(deck.draw(), [])

    def test_dominance_is_available_separately_and_can_be_reclaimed(self):
        deck = main.SharedDeck(random.Random(3))
        cards = deck.draw(54)
        dominance = next(card for card in cards if card.kind == "dominance")
        deck.discard(dominance)
        self.assertEqual(deck.draw(), [])
        self.assertIs(deck.take_dominance(dominance.suit), dominance)
        with self.assertRaises(ValueError):
            deck.take_dominance(dominance.suit)

    def test_invalid_or_duplicate_discard_is_rejected(self):
        deck = main.SharedDeck(random.Random(4))
        card = deck.draw()[0]
        deck.discard(card)
        with self.assertRaises(ValueError):
            deck.discard(card)
        with self.assertRaises(ValueError):
            deck.discard(main.Card("fox", "Ambush", "ambush"))
        with self.assertRaises(ValueError):
            deck.draw(-1)


if __name__ == "__main__":
    unittest.main()
