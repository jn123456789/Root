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
        clearing.add_token("birds", "wood")
        self.assertEqual(clearing.ruler(), "cats")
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


class CatsSetupTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()

    def test_setup_places_keep_buildings_and_warriors(self):
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.assertEqual(self.board.clearings[1].tokens, [main.Token("cats", "keep")])
        self.assertEqual(self.board.clearings[5].buildings, [main.Building("cats", "recruiter")])
        self.assertEqual(sum(state.warriors["cats"]
                             for state in self.board.clearings.values()), 11)
        self.assertEqual(self.board.clearings[3].warriors["cats"], 0)
        with self.assertRaises(ValueError):
            main.setup_cats(self.board, 1, {
                "sawmill": 1, "recruiter": 5, "workshop": 9,
            })

    def test_invalid_setup_is_atomic(self):
        for locations in (
            {"sawmill": 1, "recruiter": 1, "workshop": 5},
            {"sawmill": 1, "recruiter": 5, "workshop": 3},
            {"sawmill": 1, "recruiter": 5},
        ):
            with self.assertRaises(ValueError):
                main.setup_cats(self.board, 1, locations)
            self.assertTrue(all(not state.buildings and not state.tokens and not state.warriors
                                for state in self.board.clearings.values()))

    def test_wood_production_requires_choice_when_supply_is_short(self):
        self.board.clearings[1].add_building("cats", "sawmill")
        self.board.clearings[5].add_building("cats", "sawmill")
        for _ in range(7):
            self.board.clearings[9].add_token("cats", "wood")
        with self.assertRaises(ValueError):
            main.produce_cat_wood(self.board)
        with self.assertRaises(ValueError):
            main.produce_cat_wood(self.board, [9])
        main.produce_cat_wood(self.board, [5])
        self.assertEqual(self.board.clearings[5].tokens, [main.Token("cats", "wood")])
        main.produce_cat_wood(self.board)
        self.assertEqual(len(self.board.clearings[9].tokens), 7)

    def test_wood_production_uses_each_sawmill_when_supply_sufficient(self):
        self.board.clearings[5].add_building("cats", "sawmill")
        self.board.clearings[5].add_building("cats", "sawmill")
        with self.assertRaises(ValueError):
            main.produce_cat_wood(self.board, [5])
        main.produce_cat_wood(self.board)
        self.assertEqual(len(self.board.clearings[5].tokens), 2)


class BattlePrimitivesTest(unittest.TestCase):
    def test_rolls_limit_hits_and_mice_use_higher_roll_when_defending(self):
        self.assertEqual(main.battle_hits(2, 1, "cats", (3, 1)), (2, 1))
        self.assertEqual(main.battle_hits(2, 2, "mice", (3, 1)), (1, 2))
        self.assertEqual(main.battle_hits(2, 0, "cats", (0, 0)), (1, 0))
        for args in ((0, 1, "cats", (1, 2)), (1, -1, "cats", (1, 2)),
                     (1, 1, "cats", (1, 4)), (1, 1, "cats", (True, 1))):
            with self.assertRaises(ValueError):
                main.battle_hits(*args)

    def test_warriors_must_be_removed_before_defenders_select_cardboard(self):
        clearing = main.WoodlandBoard().clearings[5]
        clearing.add_building("mice", "base")
        clearing.add_token("mice", "sympathy")
        clearing.warriors["mice"] = 1
        score = main.FactionScore()
        token = clearing.tokens[0]
        with self.assertRaises(ValueError):
            main.remove_battle_piece(clearing, "mice", score, token)
        self.assertEqual(main.remove_battle_piece(clearing, "mice", score), "warrior")
        self.assertEqual(score.points, 0)
        self.assertIs(main.remove_battle_piece(clearing, "mice", score, token), token)
        self.assertEqual(score.points, 1)
        self.assertEqual(len(clearing.buildings), 1)
        with self.assertRaises(ValueError):
            main.remove_battle_piece(clearing, "mice", score, token)

    def test_cardboard_does_not_score_when_dominance_active(self):
        clearing = main.WoodlandBoard().clearings[5]
        clearing.add_token("cats", "wood")
        score = main.FactionScore()
        score.gain(10)
        score.activate_dominance("bird")
        main.remove_battle_piece(clearing, "cats", score, clearing.tokens[0])
        self.assertEqual(score.points, 10)
        self.assertEqual(score.dominance, "bird")

    def test_simultaneous_hits_apply_even_when_all_warriors_die(self):
        state = main.WoodlandBoard().clearings[5]
        state.warriors.update({"cats": 1, "birds": 1})
        state.add_building("cats", "workshop")
        state.add_token("birds", "wood")
        cat_score, bird_score = main.FactionScore(), main.FactionScore()
        workshop, token = state.buildings[0], state.tokens[0]
        removed = main.resolve_battle_hits(state, "cats", "birds", 2, 2,
                                           cat_score, bird_score, [workshop], [token])
        self.assertEqual(state.warriors["cats"], 0)
        self.assertEqual(state.warriors["birds"], 0)
        self.assertEqual(removed["cats"]["pieces"], (workshop,))
        self.assertEqual(removed["birds"]["pieces"], (token,))
        self.assertEqual((cat_score.points, bird_score.points), (1, 1))

    def test_invalid_defender_selection_does_not_mutate_either_side(self):
        state = main.WoodlandBoard().clearings[5]
        state.warriors.update({"cats": 1, "birds": 1})
        state.add_token("birds", "roost")
        score_a, score_b = main.FactionScore(), main.FactionScore()
        with self.assertRaises(ValueError):
            main.resolve_battle_hits(state, "cats", "birds", 2, 1, score_a, score_b)
        self.assertEqual(state.warriors["cats"], 1)
        self.assertEqual(state.warriors["birds"], 1)
        self.assertEqual(len(state.tokens), 1)
        self.assertEqual((score_a.points, score_b.points), (0, 0))

    def test_excess_hits_and_dominance_scoring(self):
        state = main.WoodlandBoard().clearings[5]
        state.warriors["cats"] = 1
        state.add_token("birds", "roost")
        score_a, score_b = main.FactionScore(), main.FactionScore()
        score_a.gain(10)
        score_a.activate_dominance("bird")
        main.resolve_battle_hits(state, "cats", "birds", 3, 0,
                                 score_a, score_b, [], [state.tokens[0]])
        self.assertEqual(state.tokens, [])
        self.assertEqual(score_a.points, 10)

    def test_resolve_battle_applies_ambush_and_improvements(self):
        state = main.WoodlandBoard().clearings[5]
        state.warriors.update({"cats": 2, "birds": 2})
        cat_score, bird_score = main.FactionScore(), main.FactionScore()
        ambush = main.Card("rabbit", "Ambush", "ambush")

        removed = main.resolve_battle(
            state, "cats", "birds", cat_score, bird_score, (0, 0),
            attacker_card=ambush,
            defender_improvements=("Armorers",),
        )
        self.assertEqual(state.warriors["cats"], 2)
        self.assertEqual(state.warriors["birds"], 1)
        self.assertIn("cats", removed)
        self.assertIn("birds", removed)

    def test_ambush_cancels_when_both_sides_play(self):
        state = main.WoodlandBoard().clearings[5]
        state.warriors.update({"cats": 2, "birds": 2})
        cat_score, bird_score = main.FactionScore(), main.FactionScore()
        ambush = main.Card("rabbit", "Ambush", "ambush")
        removed = main.resolve_battle(
            state, "cats", "birds", cat_score, bird_score, (1, 1),
            attacker_card=ambush, defender_card=ambush,
        )
        self.assertEqual(state.warriors["cats"], 1)
        self.assertEqual(state.warriors["birds"], 1)
        self.assertIn("cats", removed)


class FactionScoreTest(unittest.TestCase):
    def test_dominance_changes_victory_condition_and_disables_point_scoring(self):
        board = main.WoodlandBoard()
        score = main.FactionScore()
        score.gain(9)
        with self.assertRaises(ValueError):
            score.activate_dominance("fox")
        score.gain(1)
        score.activate_dominance("fox")
        score.gain(30)
        self.assertFalse(score.won_on_points())
        self.assertFalse(score.won_on_birdsong(board, "cats"))
        for clearing in (1, 6, 8):
            board.place_warriors(clearing, "cats", 1)
        self.assertTrue(score.won_on_birdsong(board, "cats"))
        with self.assertRaises(ValueError):
            score.activate_dominance("bird")

    def test_points_victory_and_invalid_gains(self):
        score = main.FactionScore()
        score.gain(29)
        self.assertFalse(score.won_on_points())
        score.gain(1)
        self.assertTrue(score.won_on_points())
        for points in (-1, 0.5, True):
            with self.assertRaises(ValueError):
                score.gain(points)


class CatDaylightTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.deck = main.SharedDeck(random.Random(11))
        self.hand = self.deck.draw(54)
        self.score = main.FactionScore()
        self.turn = main.CatDaylight(self.board, self.score, self.deck, self.hand)

    def test_build_spends_connected_wood_scores_and_costs_an_action(self):
        main.produce_cat_wood(self.board)
        self.turn.build(5, "workshop", [1])
        self.assertIn(main.Building("cats", "workshop"), self.board.clearings[5].buildings)
        self.assertEqual(self.board.clearings[1].tokens, [main.Token("cats", "keep")])
        self.assertEqual(self.score.points, 2)
        self.assertEqual(self.turn.actions, 2)

    def test_build_rejects_disconnected_wood_without_changing_state(self):
        self.board.clearings[1].add_token("cats", "wood")
        self.board.place_warriors(1, "birds", 2)
        with self.assertRaises(ValueError):
            self.turn.build(5, "workshop", [1])
        self.assertIn(main.Token("cats", "wood"), self.board.clearings[1].tokens)
        self.assertEqual(self.score.points, 0)
        self.assertEqual(self.turn.actions, 3)
        self.assertEqual(len(self.board.clearings[5].buildings), 1)

    def test_recruit_once_and_choose_when_supply_short(self):
        self.board.clearings[9].add_building("cats", "recruiter")
        self.board.place_warriors(1, "cats", 13)
        with self.assertRaises(ValueError):
            self.turn.recruit()
        self.turn.recruit([9])
        self.assertEqual(self.board.clearings[9].warriors["cats"], 2)
        self.assertEqual(self.turn.actions, 2)
        with self.assertRaises(ValueError):
            self.turn.recruit([5])
        self.assertEqual(self.turn.actions, 2)

    def test_overwork_and_bird_card_action(self):
        fox = next(card for card in self.hand if card.suit == "fox" and card.kind != "dominance")
        bird = next(card for card in self.hand if card.suit == "bird" and card.kind != "dominance")
        wrong = next(card for card in self.hand if card.suit == "mouse")
        with self.assertRaises(ValueError):
            self.turn.overwork(1, wrong)
        self.turn.overwork(1, fox)
        self.assertIn(main.Token("cats", "wood"), self.board.clearings[1].tokens)
        self.assertIn(fox, self.deck.discard_pile)
        self.turn.discard_bird_for_action(bird)
        self.assertIn(bird, self.deck.discard_pile)
        self.assertEqual(self.turn.actions, 3)

    def test_no_actions_left_prevents_mutation(self):
        self.turn.actions = 0
        bird = next(card for card in self.hand if card.suit == "bird")
        with self.assertRaises(ValueError):
            self.turn.discard_bird_for_action(bird)
        with self.assertRaises(ValueError):
            self.turn.recruit()
        self.assertIn(bird, self.hand)
        self.assertEqual(self.board.clearings[5].warriors["cats"], 1)


class EyrieTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.deck = main.SharedDeck(random.Random(12))
        self.hand = self.deck.draw(54)
        self.score = main.FactionScore()
        self.eyrie = main.Eyrie(self.board, self.score, self.deck, self.hand, "builder")

    def test_setup_opposite_keep(self):
        with self.assertRaises(ValueError):
            self.eyrie.setup(2)
        self.assertFalse(self.board.clearings[2].buildings)
        self.eyrie.setup(3)
        self.assertEqual(self.board.clearings[3].warriors["birds"], 6)
        self.assertIn(main.Building("birds", "roost"), self.board.clearings[3].buildings)
        with self.assertRaises(ValueError):
            self.eyrie.setup(3)

    def test_add_cards_limits_and_required_card(self):
        first = next(card for card in self.hand if card.suit == "bird")
        second = next(card for card in self.hand if card.suit == "bird" and card is not first)
        fox = next(card for card in self.hand if card.suit == "fox")
        self.assertFalse(self.eyrie.can_start_daylight())
        self.eyrie.add_to_decree("battle", first)
        self.assertTrue(self.eyrie.can_start_daylight())
        with self.assertRaises(ValueError):
            self.eyrie.add_to_decree("build", second)
        self.eyrie.add_to_decree("build", fox)
        with self.assertRaises(ValueError):
            self.eyrie.add_to_decree("move", second)
        self.assertIn(second, self.hand)
        self.assertNotIn(first, self.hand)

    def test_decree_order_and_specific_cards_before_bird(self):
        fox = next(card for card in self.hand if card.suit == "fox")
        self.eyrie.add_to_decree("recruit", fox)
        decree = self.eyrie.decree
        with self.assertRaises(ValueError):
            decree.record_resolution("move", "fox")
        decree.record_resolution("recruit", "fox")
        self.assertEqual(decree.suits_needed("recruit"), ["bird"])
        decree.record_resolution("recruit", "mouse")
        decree.record_resolution("move", "rabbit")
        self.assertIsNone(decree.next_action())
        self.eyrie.start_birdsong()
        self.assertEqual(decree.next_action(), "recruit")
        self.assertEqual(decree.suits_needed("recruit"), ["bird", "fox"])

    def test_recruit_resolves_decree_and_charismatic_uses_two_warriors(self):
        self.eyrie = main.Eyrie(self.board, self.score, self.deck, self.hand, "charismatic")
        self.eyrie.setup(3)
        rabbit = next(card for card in self.hand if card.suit == "rabbit")
        self.eyrie.add_to_decree("recruit", rabbit)
        with self.assertRaises(ValueError):
            self.eyrie.recruit(4)
        self.assertEqual(self.eyrie.decree.suits_needed("recruit"), ["bird", "rabbit"])
        self.eyrie.recruit(3)
        self.assertEqual(self.board.clearings[3].warriors["birds"], 8)
        self.assertEqual(self.eyrie.decree.suits_needed("recruit"), ["bird"])

    def test_build_checks_rule_slots_and_card_suit(self):
        self.eyrie = main.Eyrie(self.board, self.score, self.deck, self.hand, "despot")
        self.eyrie.setup(3)
        fox = next(card for card in self.hand if card.suit == "fox")
        self.eyrie.add_to_decree("build", fox)
        self.eyrie.decree.record_resolution("move", "rabbit")
        with self.assertRaises(ValueError):
            self.eyrie.build(3)
        self.board.place_warriors(6, "birds", 3)
        self.eyrie.build(6)
        self.assertIn(main.Building("birds", "roost"), self.board.clearings[6].buildings)
        self.assertEqual(self.eyrie.decree.suits_needed("build"), ["bird"])

    def test_turmoil_loses_bird_points_discards_cards_and_changes_leader(self):
        bird = next(card for card in self.hand if card.suit == "bird")
        self.eyrie.add_to_decree("build", bird)
        self.score.gain(5)
        with self.assertRaises(ValueError):
            self.eyrie.turmoil("builder")
        self.assertEqual(self.score.points, 5)
        self.eyrie.turmoil("commander")
        self.assertEqual(self.score.points, 2)
        self.assertIn(bird, self.deck.discard_pile)
        self.assertEqual(self.eyrie.decree.bird_count(), 2)
        self.assertEqual(self.eyrie.decree.next_action(), "move")
        self.assertEqual(self.eyrie.used_leaders, ["builder"])

    def test_turmoil_keeps_dominance_and_refreshes_leaders_after_all_used(self):
        self.score.gain(10)
        self.score.activate_dominance("bird")
        for leader in ("commander", "charismatic", "despot", "builder"):
            self.eyrie.turmoil(leader)
        self.assertEqual(self.score.points, 10)
        self.assertEqual(self.score.dominance, "bird")
        self.assertEqual(self.eyrie.used_leaders, [])


class WoodlandAllianceTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.deck = main.SharedDeck(random.Random(15))
        self.hand = self.deck.draw(54)
        self.score = main.FactionScore()
        self.alliance = main.WoodlandAlliance(self.board, self.score, self.deck, self.hand)

    def mobilize_suit(self, suit):
        card = next(card for card in self.hand if card.suit == suit)
        self.alliance.mobilize(card)
        return card

    def test_setup_draws_three_supporters_once(self):
        deck = main.SharedDeck(random.Random(1))
        alliance = main.WoodlandAlliance(self.board, self.score, deck, [])
        alliance.setup()
        self.assertEqual(len(alliance.supporters), 3)
        self.assertEqual(len(deck.draw_pile), 51)
        with self.assertRaises(ValueError):
            alliance.setup()

    def test_spread_uses_supporters_adjacency_and_scores(self):
        mouse = self.mobilize_suit("mouse")
        bird = self.mobilize_suit("bird")
        self.alliance.spread_sympathy(9, [mouse])
        self.assertEqual(self.score.points, 0)
        with self.assertRaises(ValueError):
            self.alliance.spread_sympathy(6, [bird])
        self.assertIn(bird, self.alliance.supporters)
        self.alliance.spread_sympathy(12, [bird])
        self.assertEqual(self.score.points, 1)
        self.assertEqual(self.alliance.sympathetic_clearings(), [9, 12])
        self.assertEqual(self.alliance.supporters, [])

    def test_martial_law_keep_and_duplicate_supporter_validation(self):
        self.board.place_warriors(9, "cats", 2)
        mouse = self.mobilize_suit("mouse")
        bird = self.mobilize_suit("bird")
        self.assertEqual(self.alliance.sympathy_cost(9), 2)
        for number, cards in ((1, [bird]), (9, [mouse, mouse]), (9, [mouse])):
            with self.assertRaises(ValueError):
                self.alliance.spread_sympathy(number, cards)
        self.assertEqual(len(self.alliance.supporters), 2)
        self.alliance.spread_sympathy(9, [mouse, bird])
        self.assertEqual(len(self.alliance.supporters), 0)

    def test_cat_movement_requires_outrage_and_honors_supporter_limit(self):
        state = self.board.clearings[5]
        state.add_token("mice", "sympathy")
        for _ in range(5):
            self.mobilize_suit("fox")
        bird = next(card for card in self.hand if card.suit == "bird")
        with self.assertRaises(ValueError):
            self.board.move_warriors("cats", 1, 5, 1)
        self.board.move_warriors("cats", 1, 5, 1, alliance=self.alliance,
                                 hand=self.hand, outrage_card=bird)
        self.assertNotIn(bird, self.hand)
        self.assertEqual(len(self.alliance.supporters), 5)
        self.assertTrue(bird in self.deck.discard_pile
                        or bird in self.deck.available_dominance.values())
        self.assertEqual(state.warriors["cats"], 2)

    def test_alliance_move_into_sympathy_does_not_trigger_outrage(self):
        self.board.place_warriors(5, "mice", 3)
        self.board.clearings[1].add_token("mice", "sympathy")
        self.board.move_warriors("mice", 5, 1, 1)
        self.assertEqual(self.board.clearings[1].warriors["mice"], 1)
        self.assertEqual(self.alliance.supporters, [])

    def test_supporter_limit_and_mobilize_with_a_base(self):
        cards = [self.mobilize_suit("fox") for _ in range(5)]
        overflow = self.mobilize_suit("fox")
        self.assertEqual(self.alliance.supporters, cards)
        self.assertTrue(overflow in self.deck.discard_pile
                        or overflow in self.deck.available_dominance.values())
        self.board.clearings[5].add_building("mice", "base")
        sixth = self.mobilize_suit("mouse")
        self.assertIn(sixth, self.alliance.supporters)
        self.assertEqual(len(self.alliance.supporters), 6)

    def test_revolt_removes_enemies_places_base_and_promotes_officer(self):
        state = self.board.clearings[9]
        state.add_token("mice", "sympathy")
        self.board.clearings[2].add_token("mice", "sympathy")
        state.add_token("cats", "wood")
        self.board.place_warriors(9, "birds", 2)
        mouse = self.mobilize_suit("mouse")
        bird = self.mobilize_suit("bird")

        removed = self.alliance.revolt(9, [mouse, bird])

        self.assertCountEqual(removed, [main.Token("cats", "wood"),
                                        main.Building("cats", "workshop")])
        self.assertEqual(state.warriors["cats"], 0)
        self.assertEqual(state.warriors["birds"], 0)
        self.assertEqual(state.warriors["mice"], 2)
        self.assertIn(main.Building("mice", "base"), state.buildings)
        self.assertIn(main.Token("mice", "sympathy"), state.tokens)
        self.assertEqual(self.score.points, 2)
        self.assertEqual(self.alliance.officers, 1)
        self.assertEqual(self.alliance.warrior_supply(), 7)
        self.assertEqual(self.alliance.supporters, [])

    def test_revolt_checks_base_and_supporters_before_changing_board(self):
        state = self.board.clearings[9]
        state.add_token("mice", "sympathy")
        self.board.clearings[2].add_building("mice", "base")
        mouse = self.mobilize_suit("mouse")
        bird = self.mobilize_suit("bird")
        with self.assertRaises(ValueError):
            self.alliance.revolt(9, [mouse, bird])
        self.assertEqual(state.warriors["cats"], 1)
        self.assertIn(main.Building("cats", "workshop"), state.buildings)
        self.assertEqual(self.alliance.supporters, [mouse, bird])
        self.assertEqual(self.score.points, 0)

    def test_revolt_never_uses_more_than_available_warriors(self):
        self.board.place_warriors(5, "mice", 9)
        self.board.clearings[9].add_token("mice", "sympathy")
        self.board.clearings[2].add_token("mice", "sympathy")
        mouse = self.mobilize_suit("mouse")
        bird = self.mobilize_suit("bird")
        self.alliance.revolt(9, [mouse, bird])
        self.assertEqual(self.board.clearings[9].warriors["mice"], 1)
        self.assertEqual(self.alliance.officers, 0)
        self.assertEqual(self.alliance.warrior_supply(), 0)

    def test_train_requires_matching_base_and_available_warrior(self):
        fox = next(card for card in self.hand if card.suit == "fox")
        mouse = next(card for card in self.hand if card.suit == "mouse")
        self.board.clearings[9].add_building("mice", "base")
        with self.assertRaises(ValueError):
            self.alliance.train(fox)
        self.assertIn(fox, self.hand)
        self.alliance.train(mouse)
        self.assertEqual(self.alliance.officers, 1)
        self.assertNotIn(mouse, self.hand)
        self.assertTrue(mouse in self.deck.discard_pile
                        or mouse in self.deck.available_dominance.values())
        self.board.place_warriors(5, "mice", 9)
        bird = next(card for card in self.hand if card.suit == "bird")
        with self.assertRaises(ValueError):
            self.alliance.train(bird)
        self.assertIn(bird, self.hand)


class AllianceEveningTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        self.score = main.FactionScore()
        self.deck = main.SharedDeck(random.Random(16))
        self.alliance = main.WoodlandAlliance(self.board, self.score, self.deck, [])
        self.alliance.officers = 2
        self.board.clearings[5].add_building("mice", "base")
        self.turn = main.AllianceEvening(self.alliance)

    def test_recruit_and_organize_spend_military_operations(self):
        self.turn.recruit(5)
        self.assertEqual(self.board.clearings[5].warriors["mice"], 1)
        self.turn.organize(5)
        self.assertEqual(self.board.clearings[5].warriors["mice"], 0)
        self.assertIn(main.Token("mice", "sympathy"), self.board.clearings[5].tokens)
        self.assertEqual(self.alliance.warrior_supply(), 8)
        self.assertEqual(self.turn.actions, 0)
        with self.assertRaises(ValueError):
            self.turn.recruit(5)

    def test_move_requires_rule_and_spends_action_only_on_success(self):
        self.board.place_warriors(5, "mice", 2)
        self.board.place_warriors(5, "cats", 3)
        with self.assertRaises(ValueError):
            self.turn.move(5, 1, 1)
        self.assertEqual(self.turn.actions, 2)
        self.board.place_warriors(5, "mice", 1)
        self.turn.move(5, 1, 1)
        self.assertEqual(self.board.clearings[1].warriors["mice"], 1)
        self.assertEqual(self.turn.actions, 1)

    def test_cannot_recruit_without_supply_or_organize_in_keep(self):
        self.board.place_warriors(5, "mice", 8)
        with self.assertRaises(ValueError):
            self.turn.recruit(5)
        self.board.clearings[1].add_token("cats", "keep")
        self.board.clearings[5].warriors["mice"] -= 1
        self.board.place_warriors(1, "mice", 1)
        with self.assertRaises(ValueError):
            self.turn.organize(1)
        self.assertEqual(self.turn.actions, 2)
        self.assertEqual(self.board.clearings[1].warriors["mice"], 1)


class TurnLoopTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        self.scores = {faction: main.FactionScore() for faction in ("cats", "birds")}
        self.loop = main.TurnLoop(self.board, self.scores, ("cats", "birds"))

    def test_orders_phases_and_rounds_and_rejects_wrong_player(self):
        self.assertEqual((self.loop.current_player, self.loop.phase, self.loop.round),
                         ("cats", "birdsong", 1))
        with self.assertRaises(ValueError):
            self.loop.finish_phase("birds")
        for expected in ("daylight", "evening"):
            self.loop.finish_phase("cats")
            self.assertEqual(self.loop.phase, expected)
        self.loop.finish_phase("cats")
        self.assertEqual((self.loop.current_player, self.loop.phase), ("birds", "birdsong"))
        for _ in range(3):
            self.loop.finish_phase("birds")
        self.assertEqual((self.loop.current_player, self.loop.phase, self.loop.round),
                         ("cats", "birdsong", 2))

    def test_runs_existing_cat_rules_and_preserves_phase_on_failure(self):
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.loop.perform("cats", main.produce_cat_wood, self.board)
        self.loop.finish_phase("cats")
        turn = main.CatDaylight(self.board, self.scores["cats"],
                                main.SharedDeck(random.Random(2)), [])
        with self.assertRaises(ValueError):
            self.loop.perform("cats", turn.build, 5, "workshop", [2])
        self.assertEqual((self.loop.current_player, self.loop.phase), ("cats", "daylight"))
        self.loop.perform("cats", turn.build, 5, "workshop", [1])
        self.assertEqual(self.scores["cats"].points, 2)
        self.assertIn(main.Building("cats", "workshop"), self.board.clearings[5].buildings)

    def test_point_victory_can_belong_to_nonactive_player(self):
        self.scores["birds"].gain(29)
        self.loop.perform("cats", self.scores["birds"].gain, 1)
        self.assertEqual((self.loop.winner, self.loop.win_type), ("birds", "points"))
        with self.assertRaises(ValueError):
            self.loop.finish_phase("cats")
        with self.assertRaises(ValueError):
            self.loop.perform("cats", self.scores["cats"].gain, 1)

    def test_dominance_is_checked_at_start_of_that_factions_turn(self):
        self.scores["birds"].gain(10)
        self.scores["birds"].activate_dominance("bird")
        self.board.place_warriors(1, "birds", 1)
        self.board.place_warriors(3, "birds", 1)
        self.loop.perform("cats", self.scores["cats"].gain, 1)
        self.assertFalse(self.loop.finished)
        for _ in range(3):
            self.loop.finish_phase("cats")
        self.assertEqual((self.loop.winner, self.loop.win_type), ("birds", "dominance"))
        self.assertEqual(self.loop.phase, "birdsong")

    def test_invalid_game_order_is_rejected(self):
        for order in ((), ("cats",), ("cats", "cats"), ("cats", "birds", "mice")):
            with self.assertRaises(ValueError):
                main.TurnLoop(self.board, self.scores, order)
        with self.assertRaises(ValueError):
            main.TurnLoop(self.board, {"cats": self.scores["cats"],
                                       "birds": self.scores["cats"]}, ("cats", "birds"))


class CatComputerTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        main.setup_cats(self.board, 1, {
            "sawmill": 1, "recruiter": 5, "workshop": 9,
        })
        self.score = main.FactionScore()
        self.deck = main.SharedDeck(random.Random(11))
        self.hand = self.deck.draw(54)
        self.turn = main.CatDaylight(self.board, self.score, self.deck, self.hand)
        self.game = main.TurnLoop(self.board, {"cats": self.score}, ["cats"])
        self.game.finish_phase("cats")
        self.ai = main.CatComputer(self.game, self.turn)

    def test_builds_then_recruits_using_available_actions(self):
        main.produce_cat_wood(self.board)
        self.assertIn("Built workshop", self.ai.step())
        self.assertEqual(self.score.points, 2)
        self.assertEqual(self.ai.step(), "Recruited cat warriors")
        self.assertEqual(self.board.clearings[5].warriors["cats"], 2)
        self.assertEqual(self.turn.actions, 1)

    def test_overworks_with_matching_nonbird_card(self):
        self.turn.recruited = True
        self.assertIn("Overworked", self.ai.step())
        self.assertEqual(self.turn.actions, 2)
        self.assertEqual(self.board.clearings[1].tokens.count(main.Token("cats", "wood")), 1)
        self.assertTrue(any(card.suit == "fox" for card in self.deck.discard_pile)
                        or "fox" in self.deck.available_dominance)

    def test_recruits_when_supply_short(self):
        self.board.clearings[9].add_building("cats", "recruiter")
        self.board.place_warriors(1, "cats", 13)
        self.assertEqual(self.ai.step(), "Recruited cat warriors")
        self.assertEqual(sum(state.warriors["cats"] for state in self.board.clearings.values()), 25)
        self.assertEqual(self.board.clearings[5].warriors["cats"], 2)

    def test_no_implemented_action_does_not_finish_the_phase(self):
        self.turn.recruited = True
        self.hand.clear()
        self.assertIsNone(self.ai.step())
        self.assertEqual(self.game.phase, "daylight")
        self.assertEqual(self.turn.actions, 3)

    def test_point_victory_stops_further_actions(self):
        main.produce_cat_wood(self.board)
        self.score.gain(28)
        self.ai.step()
        self.assertEqual((self.game.winner, self.game.win_type), ("cats", "points"))
        with self.assertRaises(ValueError):
            self.ai.step()

    def test_requires_matching_game_and_daylight_phase(self):
        self.game.finish_phase("cats")
        with self.assertRaises(ValueError):
            self.ai.step()
        with self.assertRaises(ValueError):
            main.CatComputer(self.game, main.CatDaylight(
                self.board, main.FactionScore(), self.deck, self.hand
            ))


class CraftingTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        self.deck = main.SharedDeck(random.Random(5))
        self.hand = self.deck.draw(54)
        self.score = main.FactionScore()
        self.supply = main.Counter({"hammer": 1, "tea": 2})
        self.items = []
        self.improvements = []
        self.board.clearings[1].add_building("cats", "workshop")
        self.crafting = main.Crafting(self.board, "cats", self.hand, self.deck,
                                      self.score, self.supply, self.items, self.improvements)

    def card(self, name):
        return next(card for card in self.hand if card.name == name)

    def test_crafting_an_item_consumes_workshop_and_shared_supply(self):
        card = self.card("Anvil")
        piece = self.crafting.pieces()[0]
        self.crafting.craft(card, [piece])
        self.assertEqual(self.items, ["hammer"])
        self.assertEqual(self.score.points, 2)
        self.assertEqual(self.supply["hammer"], 0)
        self.assertIn(card, self.deck.discard_pile)
        self.assertNotIn(card, self.hand)
        self.assertEqual(self.crafting.pieces(), [])
        self.assertEqual(len(main.Crafting(self.board, "cats", self.hand, self.deck,
                                          self.score, self.supply, self.items,
                                          self.improvements).pieces()), 1)

    def test_insufficient_wrong_or_reused_pieces_leave_state_unchanged(self):
        card = self.card("Root Tea")
        piece = self.crafting.pieces()[0]
        with self.assertRaises(ValueError):
            self.crafting.craft(card, [piece])
        with self.assertRaises(ValueError):
            self.crafting.craft(self.card("Foxfolk Steel"), [piece, piece])
        self.assertIn(card, self.hand)
        self.assertEqual(self.score.points, 0)
        self.assertEqual(self.supply["tea"], 2)
        self.assertEqual(len(self.crafting.pieces()), 1)

    def test_improvement_stays_in_play_and_duplicates_are_rejected(self):
        armorers = [card for card in self.hand if card.name == "Armorers"]
        piece = self.crafting.pieces()[0]
        self.crafting.craft(armorers[0], [piece])
        self.assertIn(armorers[0], self.improvements)
        self.assertNotIn(armorers[0], self.deck.discard_pile)
        self.board.clearings[6].add_building("cats", "workshop")
        with self.assertRaises(ValueError):
            self.crafting.craft(armorers[1], self.crafting.pieces())
        self.assertIn(armorers[1], self.hand)

    def test_eyrie_item_points_depend_on_leader(self):
        self.board.clearings[6].add_building("birds", "roost")
        for leader, expected in (("builder", 2), ("commander", 1)):
            deck = main.SharedDeck(random.Random(7))
            hand = deck.draw(54)
            score = main.FactionScore()
            crafting = main.Crafting(self.board, "birds", hand, deck, score,
                                     main.Counter({"hammer": 1}), [], [], leader)
            crafting.craft(next(card for card in hand if card.name == "Anvil"),
                           crafting.pieces())
            self.assertEqual(score.points, expected)

    def test_favor_effect_is_explicitly_unimplemented(self):
        card = next(card for card in self.hand if card.kind == "favor")
        with self.assertRaises(NotImplementedError):
            self.crafting.craft(card, [])
        self.assertIn(card, self.hand)

    def test_royal_claim_accepts_four_distinct_any_suit_pieces(self):
        self.board.clearings[5].add_building("cats", "workshop")
        self.board.clearings[5].add_building("cats", "workshop")
        self.board.clearings[9].add_building("cats", "workshop")
        card = self.card("Royal Claim")
        self.crafting.craft(card, self.crafting.pieces())
        self.assertIn(card, self.improvements)
        self.assertEqual(self.crafting.pieces(), [])

    def test_item_cannot_be_crafted_if_supply_is_empty(self):
        self.supply["hammer"] = 0
        card = self.card("Anvil")
        with self.assertRaises(ValueError):
            self.crafting.craft(card, self.crafting.pieces())
        self.assertIn(card, self.hand)
        self.assertEqual(self.score.points, 0)


class EyrieComputerTest(unittest.TestCase):
    def setUp(self):
        self.board = main.WoodlandBoard()
        self.score = main.FactionScore()
        self.deck = main.SharedDeck(random.Random(1))
        self.eyrie = main.Eyrie(self.board, self.score, self.deck, [], "builder")
        self.eyrie.setup(3)
        self.game = main.TurnLoop(self.board, {"birds": self.score}, ["birds"])
        self.game.finish_phase("birds")
        self.ai = main.EyrieComputer(self.game, self.eyrie)

    def test_completes_recruit_and_move_decree(self):
        self.assertEqual(self.ai.step(), "Recruited in clearing 3")
        self.assertEqual(self.board.clearings[3].warriors["birds"], 7)
        self.assertEqual(self.ai.step(), "Moved from clearing 3 to 6")
        self.assertEqual(self.board.clearings[6].warriors["birds"], 1)
        self.assertIsNone(self.ai.step())
        self.assertIsNone(self.eyrie.decree.next_action())

    def test_decree_movement_rejects_outrage_without_mutation(self):
        self.eyrie.recruit(3)
        self.board.clearings[6].add_token("mice", "sympathy")
        with self.assertRaises(ValueError):
            self.eyrie.move(3, 6, 1)
        self.assertEqual(self.board.clearings[3].warriors["birds"], 7)
        self.assertEqual(self.eyrie.decree.suits_needed("move"), ["bird"])

    def test_move_pays_matching_card_to_alliance(self):
        cards = self.deck.draw(54)
        fox = next(card for card in cards if card.suit == "fox")
        mouse = next(card for card in cards if card.suit == "mouse")
        self.eyrie.hand.extend([fox, mouse])
        self.eyrie.add_to_decree("battle", mouse)
        self.eyrie.recruit(3)
        self.board.clearings[6].add_token("mice", "sympathy")
        alliance = main.WoodlandAlliance(self.board, main.FactionScore(), self.deck, [])
        with self.assertRaises(ValueError):
            self.eyrie.move(3, 6, 1, alliance)
        self.assertIn(fox, self.eyrie.hand)
        self.assertEqual(self.board.clearings[3].warriors["birds"], 7)
        self.eyrie.move(3, 6, 1, alliance, fox)
        self.assertIn(fox, alliance.supporters)
        self.assertNotIn(fox, self.eyrie.hand)
        self.assertEqual(self.board.clearings[6].warriors["birds"], 1)
        self.assertEqual(self.eyrie.decree.next_action(), "battle")

    def test_move_without_matching_card_draws_supporter(self):
        self.eyrie.recruit(3)
        self.board.clearings[6].add_token("mice", "sympathy")
        alliance = main.WoodlandAlliance(self.board, main.FactionScore(), self.deck, [])
        self.eyrie.move(3, 6, 1, alliance)
        self.assertEqual(len(alliance.supporters), 1)
        self.assertEqual(len(self.deck.draw_pile), 53)

    def test_invalid_move_does_not_transfer_outrage_payment(self):
        cards = self.deck.draw(54)
        fox = next(card for card in cards if card.suit == "fox")
        mouse = next(card for card in cards if card.suit == "mouse")
        self.eyrie.hand.extend([fox, mouse])
        self.eyrie.add_to_decree("battle", mouse)
        self.eyrie.recruit(3)
        self.board.clearings[6].add_token("mice", "sympathy")
        alliance = main.WoodlandAlliance(self.board, main.FactionScore(), self.deck, [])
        with self.assertRaises(ValueError):
            self.eyrie.move(3, 6, 99, alliance, fox)
        self.assertIn(fox, self.eyrie.hand)
        self.assertEqual(alliance.supporters, [])

    def test_ai_can_move_into_sympathy_with_alliance(self):
        self.board.clearings[6].add_token("mice", "sympathy")
        alliance = main.WoodlandAlliance(self.board, main.FactionScore(), self.deck, [])
        ai = main.EyrieComputer(self.game, self.eyrie, alliance)
        ai.step()
        self.assertEqual(ai.step(), "Moved from clearing 3 to 6")
        self.assertEqual(len(alliance.supporters), 1)

    def test_ai_prefers_matching_suit_over_bird_for_outrage(self):
        cards = self.deck.draw(54)
        fox = next(card for card in cards if card.suit == "fox")
        bird = next(card for card in cards if card.suit == "bird")
        mouse = next(card for card in cards if card.suit == "mouse")
        self.eyrie.hand.extend([fox, bird, mouse])
        self.eyrie.add_to_decree("battle", mouse)
        self.board.clearings[6].add_token("mice", "sympathy")
        alliance = main.WoodlandAlliance(self.board, main.FactionScore(), self.deck, [])
        ai = main.EyrieComputer(self.game, self.eyrie, alliance)
        ai.step()
        ai.step()
        self.assertIn(fox, alliance.supporters)
        self.assertIn(bird, self.eyrie.hand)

    def test_ai_waits_when_battle_has_no_enemy_target(self):
        card = self.deck.draw()[0]
        self.eyrie.hand.append(card)
        self.eyrie.add_to_decree("battle", card)
        self.ai.step()
        self.ai.step()
        self.assertIsNone(self.ai.step())
        self.assertEqual(self.eyrie.decree.next_action(), "battle")

    def test_ai_does_not_skip_required_action_when_no_recruits_remain(self):
        self.board.place_warriors(3, "birds", 14)
        self.assertIsNone(self.ai.step())
        self.assertEqual(self.eyrie.decree.next_action(), "recruit")
        self.assertEqual(self.game.phase, "daylight")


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
