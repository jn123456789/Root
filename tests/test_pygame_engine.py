import shutil
import subprocess
import time
import unittest
from pathlib import Path

from pygame_game import Engine


ROOT = Path(__file__).resolve().parents[1]


def ruby_available():
    if not shutil.which("ruby"):
        return False
    result = subprocess.run(
        ["ruby", "-e", "require 'rainbow'; require 'terminal-table'"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


@unittest.skipUnless(ruby_available(), "Ruby with rainbow and terminal-table is required")
class EngineIntegrationTest(unittest.TestCase):
    def run_ruby(self, script):
        result = subprocess.run(
            ["ruby", "-Ilib", "-e", "require 'root'\n" + script],
            cwd=ROOT, capture_output=True, text=True, timeout=15, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_all_factions_reach_and_accept_real_prompts(self):
        for faction in ("cats", "birds", "mice", "racoon"):
            with self.subTest(faction=faction):
                engine = Engine(faction)
                try:
                    engine.send("advance")
                    deadline = time.monotonic() + 15
                    prompts = 0
                    while time.monotonic() < deadline and prompts < 15:
                        state = engine.receive()
                        if state is None:
                            time.sleep(0.005)
                            continue
                        status = state["status"]
                        self.assertNotEqual(status, "error", state.get("error"))
                        self.assertEqual(len(state["locations"]), 19)
                        self.assertEqual(len(state["scores"]), 4)
                        if status == "prompt":
                            self.assertTrue(state["options"])
                            self.assertIsInstance(state["prompt"], str)
                            prompts += 1
                            engine.send("choose", index=0)
                        elif status == "hand":
                            engine.send("dismiss")
                        elif status == "running":
                            engine.send("advance")
                        else:
                            self.fail(f"Game ended before enough prompts: {status}")
                    self.assertEqual(prompts, 15, f"{faction} stalled")
                finally:
                    engine.close()

    def test_engine_regressions(self):
        script = """
require 'root'
game = Root::Game.with_faction_for_play(:cats)
cats = game.players.fetch_player(:cats).faction
mice = game.players.fetch_player(:mice).faction
racoon = game.players.fetch_player(:racoon).faction
cats.define_singleton_method(:other_attackable_factions) { |_| [:racoon] }
racoon.define_singleton_method(:take_big_damage) { |_| [nil, Root::Pieces::Item.new(:boot)] }
removed = cats.do_big_damage(game.board.clearings.values.first)
raise 'incorrect removed pieces' unless removed.size == 1 && removed.first.piece_type == :item
mice.tokens.clear
raise 'sympathy supply ignored' unless mice.spread_sympathy_options == []
racoon.victory_points = :cats
game.handle_coalition_victory(cats)
raise 'coalition not recorded' unless game.history.last[:opts][:winner] == :racoon
origin, friendly, hostile = game.board.clearings.values.first(3)
racoon.make_item(:boots)
racoon.define_singleton_method(:current_location) { origin }
racoon.define_singleton_method(:location_hostile?) { |node| node == hostile }
cats.define_singleton_method(:clearing_move_options) { |_| [friendly, hostile] }
racoon.player.define_singleton_method(:choose) do |_, choices, **_|
  raise 'hostile move allowed without two boots' unless choices == [friendly]
end
racoon.move_with_allies(:cats)
"""
        self.run_ruby(script)

    def test_sawmills_share_short_wood_supply(self):
        self.run_ruby("""
game = Root::Game.with_faction_for_play(:cats)
cats = game.players.fetch_player(:cats).faction
cats.player.define_singleton_method(:pick_option) { |*, **| 0 }
five = game.board.clearings[:five]
nine = game.board.clearings[:nine]
2.times { cats.place_sawmill(five); cats.place_sawmill(nine) }
5.times { cats.place_wood(game.board.clearings[:one]) }
cats.place_wood_in_all_sawmills
raise 'wood was not allocated' unless cats.wood.empty?
raise 'too much wood was placed' unless (five.wood + nine.wood).size == 3
""")

    def test_alliance_supporter_and_supply_rules(self):
        self.run_ruby("""
game = Root::Game.with_faction_for_play(:cats)
cats = game.players.fetch_player(:cats).faction
mice = game.players.fetch_player(:mice).faction
cats.player.define_singleton_method(:pick_option) { |*, **| 0 }
mice.player.define_singleton_method(:pick_option) { |*, **| 0 }
5.times { mice.supporters << Root::Cards::Base.new(suit: :mouse) }
card = Root::Cards::Base.new(suit: :fox)
cats.hand << card
mice.outrage(cats, :fox)
raise 'supporter limit ignored' unless mice.supporters.size == 5 && cats.deck.discard.include?(card)

fox = game.board.clearings[:one]
rabbit = game.board.clearings[:five]
mice.place_base(fox)
mice.place_base(rabbit)
2.times { mice.supporters << Root::Cards::Base.new(suit: :mouse) }
mice.take_big_damage(fox)
mice.base_removed(:fox)
raise 'supporters discarded with a base remaining' unless mice.supporters.size == 7

9.times { mice.place_meeple(rabbit) }
2.times { mice.hand << Root::Cards::Base.new(suit: :rabbit) }
mice.train
raise 'trained beyond warrior supply' unless mice.officers.size == 1 && mice.hand.size == 1
fox.place_meeple(rabbit.meeples.pop)
raise 'test requires an organizing candidate' unless mice.organize_options.include?(fox)
cats.place_keep(fox)
raise 'organized in keep clearing' if mice.organize_options.include?(fox)
mice.tokens.clear
raise 'organize allowed without sympathy' unless mice.organize_options.empty?
""")

    def test_eyrie_empty_deck_and_zero_roost_scoring(self):
        self.run_ruby("""
game = Root::Game.with_faction_for_play(:birds)
birds = game.players.fetch_player(:birds).faction
birds.add_cards_to_decree
birds.evening
raise 'zero roosts scored points' unless birds.victory_points == 0
""")

    def test_ambush_that_ends_battle_runs_field_hospital(self):
        self.run_ruby("""
game = Root::Game.with_faction_for_play(:cats)
cats = game.players.fetch_player(:cats).faction
birds = game.players.fetch_player(:birds).faction
cats.player.define_singleton_method(:pick_option) { |*, **| 0 }
birds.player.define_singleton_method(:pick_option) { |*, **| 0 }
keep = game.board.clearings[:one]
clearing = game.board.clearings[:five]
cats.place_keep(keep)
cats.place_meeple(clearing)
birds.place_meeple(clearing)
cats.hand << Root::Cards::Base.new(suit: :rabbit)
birds.hand << Root::Cards::Ambush.new(suit: :rabbit)
Root::Actions::Battle.new(clearing, cats, birds).call
raise 'field hospital was skipped' unless keep.meeples_of_type(:cats).size == 1
raise 'battle continued after ambush' unless clearing.meeples_of_type(:birds).size == 1
""")

    def test_revolt_triggers_field_hospital(self):
        self.run_ruby("""
game = Root::Game.with_faction_for_play(:cats)
cats = game.players.fetch_player(:cats).faction
mice = game.players.fetch_player(:mice).faction
cats.player.define_singleton_method(:pick_option) { |*, **| 0 }
keep = game.board.clearings[:one]
clearing = game.board.clearings[:five]
cats.place_keep(keep)
cats.place_meeple(clearing)
cats.hand << Root::Cards::Base.new(suit: :rabbit)
mice.place_sympathy(clearing)
mice.revolt_in_clearing(clearing)
raise 'revolt skipped field hospital' unless keep.meeples_of_type(:cats).size == 1
""")


@unittest.skipUnless(shutil.which("ruby"), "Ruby is required")
class EngineFailureTest(unittest.TestCase):
    def test_failed_engine_returns_error_without_hanging(self):
        engine = Engine("not-a-faction")
        try:
            engine.send("advance")
            deadline = time.monotonic() + 10
            state = None
            while time.monotonic() < deadline and state is None:
                state = engine.receive()
                if state is None:
                    time.sleep(0.005)
            self.assertIsNotNone(state)
            self.assertEqual(state["status"], "error")
            self.assertTrue(state["error"])
        finally:
            engine.close()
