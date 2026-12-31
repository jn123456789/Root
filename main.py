"""Incomplete Root Python port; the window is a map preview, not a game."""

from collections import Counter
from dataclasses import dataclass, field
import random


@dataclass(frozen=True)
class Clearing:
    number: int
    suit: str
    slots: int
    ruin: bool = False


CLEARINGS = {
    item.number: item
    for item in (
        Clearing(1, "fox", 1),
        Clearing(2, "mouse", 2),
        Clearing(3, "rabbit", 1),
        Clearing(4, "rabbit", 1),
        Clearing(5, "rabbit", 2),
        Clearing(6, "fox", 2, True),
        Clearing(7, "mouse", 2),
        Clearing(8, "fox", 2),
        Clearing(9, "mouse", 2),
        Clearing(10, "rabbit", 2, True),
        Clearing(11, "mouse", 3, True),
        Clearing(12, "fox", 2, True),
    )
}

# Each path is listed once; paths can be travelled in both directions.
PATHS = (
    (1, 5), (1, 9), (1, 10), (2, 5), (2, 6), (2, 10),
    (3, 6), (3, 7), (3, 11), (4, 8), (4, 9), (4, 12),
    (6, 11), (7, 8), (7, 12), (9, 12), (10, 12), (11, 12),
)

POSITIONS = {
    1: (30, 95), 5: (245, 95), 2: (565, 95),
    9: (30, 245), 10: (245, 220), 6: (565, 245),
    4: (30, 485), 12: (245, 355), 11: (405, 355),
    8: (185, 515), 7: (405, 515), 3: (565, 485),
}
FOREST_POSITIONS = {
    "A": (280, 180), "B": (100, 195), "C": (465, 205),
    "D": (100, 425), "E": (205, 450), "F": (450, 455),
    "G": (635, 430),
}
FOREST_ADJACENCY = {
    "A": ("B", "C", 1, 2, 5, 10),
    "B": ("A", "C", "D", 1, 9, 10, 12),
    "C": ("A", "B", "F", "G", 2, 6, 10, 11, 12),
    "D": ("B", "E", 4, 9, 12),
    "E": ("D", "F", 4, 7, 8, 12),
    "F": ("C", "E", "G", 3, 7, 11, 12),
    "G": ("C", "F", 3, 6, 11),
}


def adjacent_clearings(number):
    """Return clearing numbers connected to this clearing by a path."""
    if number not in CLEARINGS:
        raise ValueError(f"Unknown clearing: {number}")
    return sorted(b if a == number else a for a, b in PATHS if number in (a, b))


WARRIOR_FACTIONS = frozenset(("cats", "birds", "mice"))


@dataclass(frozen=True)
class Building:
    faction: str
    kind: str


@dataclass(frozen=True)
class Token:
    faction: str
    kind: str


@dataclass
class ClearingState:
    clearing: Clearing
    warriors: Counter = field(default_factory=Counter)
    buildings: list = field(default_factory=list)
    tokens: list = field(default_factory=list)

    @property
    def available_slots(self):
        return self.clearing.slots - len(self.buildings) - int(self.clearing.ruin)

    def add_building(self, faction, kind):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError(f"Unknown faction: {faction}")
        if not kind:
            raise ValueError("A building kind is required")
        if self.available_slots <= 0:
            raise ValueError("No building slots are available")
        self.buildings.append(Building(faction, kind))

    def add_token(self, faction, kind):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError(f"Unknown faction: {faction}")
        if not kind:
            raise ValueError("A token kind is required")
        self.tokens.append(Token(faction, kind))

    def ruler(self):
        counts = Counter(self.warriors)
        counts.update(building.faction for building in self.buildings)
        if not counts or max(counts.values()) <= 0:
            return None
        highest = max(counts.values())
        leaders = [faction for faction, count in counts.items() if count == highest]
        if "birds" in leaders:
            return "birds"
        return leaders[0] if len(leaders) == 1 else None


class WoodlandBoard:
    def __init__(self):
        self.clearings = {
            number: ClearingState(clearing) for number, clearing in CLEARINGS.items()
        }

    def place_warriors(self, number, faction, count):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError(f"Unknown faction: {faction}")
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("Warrior count must be a positive integer")
        if number not in self.clearings:
            raise ValueError(f"Unknown clearing: {number}")
        self.clearings[number].warriors[faction] += count

    def validate_move(self, faction, source, destination, count):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError(f"Unknown faction: {faction}")
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("Warrior count must be a positive integer")
        if source not in self.clearings or destination not in self.clearings:
            raise ValueError("Unknown clearing")
        if destination not in adjacent_clearings(source):
            raise ValueError("Clearings are not connected by a path")
        start = self.clearings[source]
        end = self.clearings[destination]
        if start.warriors[faction] < count:
            raise ValueError("Not enough warriors in the starting clearing")
        if faction not in (start.ruler(), end.ruler()):
            raise ValueError("The faction must rule the starting or destination clearing")
        return start, end

    def move_warriors(self, faction, source, destination, count, *,
                      alliance=None, hand=None, outrage_card=None):
        start, end = self.validate_move(faction, source, destination, count)
        sympathetic = faction != "mice" and any(
            token.faction == "mice" and token.kind == "sympathy" for token in end.tokens
        )
        if sympathetic:
            if alliance is None or hand is None:
                raise ValueError("An Alliance and hand are required to resolve outrage")
            if alliance.board is not self:
                raise ValueError("The Alliance must share the board")
            alliance.validate_outrage(hand, end.clearing.suit, outrage_card)
        elif outrage_card is not None:
            raise ValueError("This move does not trigger outrage")
        start.warriors[faction] -= count
        end.warriors[faction] += count
        if sympathetic:
            alliance.outrage(hand, end.clearing.suit, outrage_card)

    def meets_dominance(self, faction, suit):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError(f"Unknown faction: {faction}")
        if suit == "bird":
            return any(
                self.clearings[a].ruler() == faction and self.clearings[b].ruler() == faction
                for a, b in ((1, 3), (2, 4))
            )
        if suit not in ("fox", "rabbit", "mouse"):
            raise ValueError(f"Unknown dominance suit: {suit}")
        return sum(
            state.clearing.suit == suit and state.ruler() == faction
            for state in self.clearings.values()
        ) >= 3


CAT_BUILDINGS = ("sawmill", "recruiter", "workshop")
OPPOSITE_CORNERS = {1: 3, 2: 4, 3: 1, 4: 2}


def setup_cats(board, keep, building_locations):
    """Place the keep, three starting buildings, and eleven warriors."""
    if keep not in OPPOSITE_CORNERS:
        raise ValueError("The keep must be in a corner")
    if set(building_locations) != set(CAT_BUILDINGS):
        raise ValueError("Choose one location for each starting building")
    if any(state.warriors["cats"] or any(piece.faction == "cats"
           for piece in state.buildings + state.tokens) for state in board.clearings.values()):
        raise ValueError("Cats have already been placed")
    valid_locations = {keep, *adjacent_clearings(keep)}
    locations = list(building_locations.values())
    if any(location not in valid_locations for location in locations):
        raise ValueError("Starting buildings must be in or next to the keep")
    for location, needed in Counter(locations).items():
        if board.clearings[location].available_slots < needed:
            raise ValueError("Not enough building slots for setup")
    board.clearings[keep].add_token("cats", "keep")
    for kind in CAT_BUILDINGS:
        board.clearings[building_locations[kind]].add_building("cats", kind)
    opposite = OPPOSITE_CORNERS[keep]
    for number in board.clearings:
        if number != opposite:
            board.place_warriors(number, "cats", 1)


def produce_cat_wood(board, selected=None):
    """Place wood at sawmills, choosing locations if the wood supply is short."""
    existing = sum(
        token.faction == "cats" and token.kind == "wood"
        for state in board.clearings.values() for token in state.tokens
    )
    if existing > 8:
        raise ValueError("More wood tokens are on the board than in the supply")
    sawmills = [
        number for number, state in board.clearings.items()
        for building in state.buildings
        if building.faction == "cats" and building.kind == "sawmill"
    ]
    count = min(8 - existing, len(sawmills))
    if selected is None:
        if count < len(sawmills) and count:
            raise ValueError("Choose which sawmills receive the remaining wood")
        selected = sawmills[:count]
    selected = list(selected)
    if len(selected) != count or Counter(selected) - Counter(sawmills):
        raise ValueError("Choose one wood token per available sawmill")
    for number in selected:
        board.clearings[number].add_token("cats", "wood")


class FactionScore:
    def __init__(self):
        self.points = 0
        self.dominance = None

    def gain(self, points):
        if isinstance(points, bool) or not isinstance(points, int) or points < 0:
            raise ValueError("Points must be a non-negative integer")
        if self.dominance is None:
            self.points += points

    def activate_dominance(self, suit):
        if suit not in ("fox", "rabbit", "mouse", "bird"):
            raise ValueError(f"Unknown dominance suit: {suit}")
        if self.dominance is not None:
            raise ValueError("Dominance is already active")
        if self.points < 10:
            raise ValueError("At least 10 victory points are required")
        self.dominance = suit

    def won_on_points(self):
        return self.dominance is None and self.points >= 30

    def won_on_birdsong(self, board, faction):
        return self.dominance is not None and board.meets_dominance(faction, self.dominance)


def battle_hits(attacker_warriors, defender_warriors, defender_faction, rolls):
    """Calculate rolled hits and the defenseless bonus, before battle effects."""
    for count in (attacker_warriors, defender_warriors):
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("Warrior counts must be non-negative integers")
    if attacker_warriors == 0:
        raise ValueError("An attacker needs at least one warrior")
    if defender_faction not in WARRIOR_FACTIONS:
        raise ValueError(f"Unknown defender: {defender_faction}")
    if (len(rolls) != 2 or any(isinstance(roll, bool) or not isinstance(roll, int)
                               or roll not in range(4) for roll in rolls)):
        raise ValueError("A battle requires two dice rolls from 0 to 3")
    high, low = sorted(rolls, reverse=True)
    attack_roll, defend_roll = (low, high) if defender_faction == "mice" else (high, low)
    attack_hits = min(attack_roll, attacker_warriors) + int(defender_warriors == 0)
    defend_hits = min(defend_roll, defender_warriors)
    return attack_hits, defend_hits


def remove_battle_piece(clearing, faction, scorer, piece=None):
    """Remove one hit; the defender chooses a building or token after warriors."""
    if faction not in WARRIOR_FACTIONS:
        raise ValueError(f"Unknown faction: {faction}")
    if not isinstance(scorer, FactionScore):
        raise ValueError("A faction score is required")
    if clearing.warriors[faction] > 0:
        if piece is not None:
            raise ValueError("Warriors must be removed before buildings and tokens")
        clearing.warriors[faction] -= 1
        return "warrior"
    if not isinstance(piece, (Building, Token)) or piece.faction != faction:
        raise ValueError("Choose one of the defending faction's pieces")
    pieces = clearing.buildings if isinstance(piece, Building) else clearing.tokens
    index = next((i for i, existing in enumerate(pieces) if existing is piece), None)
    if index is None:
        raise ValueError("The chosen piece is not in this clearing")
    pieces.pop(index)
    scorer.gain(1)
    return piece


def resolve_battle_hits(clearing, attacker, defender, attack_hits, defend_hits,
                        attacker_score, defender_score,
                        attacker_pieces=(), defender_pieces=()):
    """Apply simultaneous hits after the caller has resolved battle modifiers.

    The selected cardboard pieces are listed by the player who owns them.
    Faction and card effects must be handled by the caller.
    """
    if attacker not in WARRIOR_FACTIONS or defender not in WARRIOR_FACTIONS:
        raise ValueError("Both factions must have warriors")
    if attacker == defender:
        raise ValueError("A faction cannot battle itself")
    if not isinstance(attacker_score, FactionScore) or not isinstance(defender_score, FactionScore):
        raise ValueError("Each faction requires a score")
    if attacker_score is defender_score:
        raise ValueError("Factions cannot share a score")
    for hits in (attack_hits, defend_hits):
        if isinstance(hits, bool) or not isinstance(hits, int) or hits < 0:
            raise ValueError("Hits must be non-negative integers")
    if clearing.warriors[attacker] < 1:
        raise ValueError("The attacker must have a warrior")
    if (clearing.warriors[defender] < 1 and not any(
        piece.faction == defender for piece in clearing.buildings + clearing.tokens
    )):
        raise ValueError("The defender has no pieces in the clearing")

    def validate_losses(faction, hits, chosen):
        chosen = tuple(chosen)
        cardboard = [piece for piece in clearing.buildings + clearing.tokens
                     if piece.faction == faction]
        warrior_losses = min(hits, clearing.warriors[faction])
        required = min(hits - warrior_losses, len(cardboard))
        if len(chosen) != required or len({id(piece) for piece in chosen}) != len(chosen):
            raise ValueError("Choose exactly the required distinct pieces")
        if any(not any(piece is candidate for candidate in cardboard) for piece in chosen):
            raise ValueError("Choose only pieces belonging to the affected faction")
        return warrior_losses, chosen

    attacker_warriors, attacker_pieces = validate_losses(attacker, defend_hits, attacker_pieces)
    defender_warriors, defender_pieces = validate_losses(defender, attack_hits, defender_pieces)
    clearing.warriors[attacker] -= attacker_warriors
    clearing.warriors[defender] -= defender_warriors
    for piece in attacker_pieces:
        remove_battle_piece(clearing, attacker, defender_score, piece)
    for piece in defender_pieces:
        remove_battle_piece(clearing, defender, attacker_score, piece)
    return {
        attacker: {"warriors": attacker_warriors, "pieces": attacker_pieces},
        defender: {"warriors": defender_warriors, "pieces": defender_pieces},
    }


def _battle_improvements(improvements):
    """Normalize improvement cards and improvement names for battle modifiers."""
    names = set()
    for improvement in improvements or ():
        if isinstance(improvement, Card):
            names.add(improvement.name)
        elif isinstance(improvement, str):
            names.add(improvement)
    return names


def resolve_battle(clearing, attacker, defender, attacker_score, defender_score, rolls,
                   attacker_pieces=(), defender_pieces=(),
                   attacker_card=None, defender_card=None,
                   attacker_improvements=(), defender_improvements=()):
    """Resolve dice, ambush, and improvement modifiers, then apply simultaneous hits."""
    if not isinstance(clearing, ClearingState):
        raise ValueError("A clearing state is required")
    attacker_count = clearing.warriors[attacker]
    defender_count = clearing.warriors[defender]

    ambush_cards = []
    for side, card in (("attacker", attacker_card), ("defender", defender_card)):
        if card is None:
            continue
        if not isinstance(card, Card) or card.kind != "ambush" or not card.matches(clearing.clearing.suit):
            raise ValueError("Ambush cards must match the battle clearing")
        ambush_cards.append(side)

    attack_hits, defend_hits = battle_hits(
        attacker_count, defender_count, defender, rolls
    )
    attack_mods = _battle_improvements(attacker_improvements)
    defend_mods = _battle_improvements(defender_improvements)

    if len(ambush_cards) == 1:
        side = ambush_cards[0]
        improvements = attack_mods if side == "attacker" else defend_mods
        bonus = 3 if "Brutal Tactics" in improvements else 2
        if side == "attacker":
            attack_hits += bonus
        else:
            defend_hits += bonus

    if "Sappers" in defend_mods:
        attack_hits = max(0, attack_hits - 1)
    if "Armorers" in defend_mods:
        attack_hits = max(0, attack_hits - 1)
    if "Sappers" in attack_mods:
        defend_hits = max(0, defend_hits - 1)
    if "Armorers" in attack_mods:
        defend_hits = max(0, defend_hits - 1)

    return resolve_battle_hits(
        clearing, attacker, defender, attack_hits, defend_hits,
        attacker_score, defender_score,
        attacker_pieces=attacker_pieces,
        defender_pieces=defender_pieces,
    )


resolve_combat = resolve_battle
conduct_battle = resolve_battle


@dataclass(frozen=True, eq=False)
class Card:
    suit: str
    name: str
    kind: str
    craft: tuple = ()
    item: str = ""
    points: int = 0

    def matches(self, suit):
        return self.suit in (suit, "bird")


ITEM_CARDS = (
    ("bird", "Arms Trader", ("fox", "fox"), "sword", 2),
    ("bird", "Birdy Bindle", ("mouse",), "satchel", 1),
    ("bird", "Crossbow", ("fox",), "crossbow", 1),
    ("bird", "Woodland Runners", ("rabbit",), "boots", 1),
    ("fox", "Anvil", ("fox",), "hammer", 2),
    ("fox", "Foxfolk Steel", ("fox", "fox"), "sword", 2),
    ("fox", "Gently Used Knapsack", ("mouse",), "satchel", 1),
    ("fox", "Protection Racket", ("rabbit", "rabbit"), "coin", 3),
    ("fox", "Root Tea", ("mouse",), "tea", 2),
    ("fox", "Travel Gear", ("rabbit",), "boots", 1),
    ("mouse", "Crossbow", ("fox",), "crossbow", 1),
    ("mouse", "Investments", ("rabbit", "rabbit"), "coin", 3),
    ("mouse", "Mouse-in-a-Sack", ("mouse",), "satchel", 1),
    ("mouse", "Root Tea", ("mouse",), "tea", 2),
    ("mouse", "Sword", ("fox", "fox"), "sword", 2),
    ("mouse", "Travel Gear", ("rabbit",), "boots", 1),
    ("rabbit", "A Visit to Friends", ("rabbit",), "boots", 1),
    ("rabbit", "Bake Sale", ("rabbit", "rabbit"), "coin", 3),
    ("rabbit", "Root Tea", ("mouse",), "tea", 2),
    ("rabbit", "Smuggler's Trail", ("mouse",), "satchel", 1),
)

IMPROVEMENT_CARDS = (
    ("bird", "Armorers", ("fox",), 2),
    ("bird", "Sappers", ("mouse",), 2),
    ("mouse", "Scouting Party", ("mouse", "mouse"), 2),
    ("bird", "Brutal Tactics", ("fox", "fox"), 2),
    ("rabbit", "Better Burrow Bank", ("rabbit", "rabbit"), 2),
    ("rabbit", "Command Warren", ("rabbit", "rabbit"), 2),
    ("rabbit", "Cobbler", ("rabbit", "rabbit"), 2),
    ("fox", "Tax Collector", ("rabbit", "fox", "mouse"), 3),
    ("mouse", "Codebreakers", ("mouse",), 2),
    ("fox", "Stand And Deliver!", ("mouse", "mouse", "mouse"), 2),
    ("bird", "Royal Claim", ("any", "any", "any", "any"), 1),
)


def starter_cards():
    cards = [Card(suit, name, "item", craft, item, points)
             for suit, name, craft, item, points in ITEM_CARDS]
    cards.extend(Card(suit, f"Favor of the {plural}", "favor", (suit,) * 3)
                 for suit, plural in (("fox", "Foxes"), ("mouse", "Mice"),
                                      ("rabbit", "Rabbits")))
    cards.extend(Card(suit, "Dominance", "dominance")
                 for suit in ("bird", "fox", "mouse", "rabbit"))
    cards.extend(Card(suit, "Ambush", "ambush")
                 for suit in ("bird", "bird", "fox", "mouse", "rabbit"))
    cards.extend(Card(suit, name, "improvement", craft)
                 for suit, name, craft, copies in IMPROVEMENT_CARDS
                 for _ in range(copies))
    return cards


class SharedDeck:
    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.draw_pile = starter_cards()
        self.cards = frozenset(self.draw_pile)
        self.rng.shuffle(self.draw_pile)
        self.discard_pile = []
        self.available_dominance = {}

    def draw(self, count=1):
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("Draw count must be a non-negative integer")
        drawn = []
        while len(drawn) < count:
            if not self.draw_pile:
                if not self.discard_pile:
                    break
                self.draw_pile = self.discard_pile
                self.discard_pile = []
                self.rng.shuffle(self.draw_pile)
            drawn.append(self.draw_pile.pop())
        return drawn

    def discard(self, card):
        if not isinstance(card, Card):
            raise ValueError("Expected a card")
        if card not in self.cards:
            raise ValueError("Card does not belong to this deck")
        if any(existing is card for existing in self.draw_pile + self.discard_pile):
            raise ValueError("Card is already in the deck")
        if any(existing is card for existing in self.available_dominance.values()):
            raise ValueError("Card is already in the dominance pile")
        if card.kind == "dominance":
            if card.suit in self.available_dominance:
                raise ValueError("A dominance card of this suit is already available")
            self.available_dominance[card.suit] = card
        else:
            self.discard_pile.append(card)

    def take_dominance(self, suit):
        if suit not in self.available_dominance:
            raise ValueError(f"No {suit} dominance card is available")
        return self.available_dominance.pop(suit)


class Crafting:
    """Track crafting pieces used during one faction's turn."""

    def __init__(self, board, faction, hand, deck, score, supply, items, improvements,
                 eyrie_leader=None):
        if faction not in WARRIOR_FACTIONS:
            raise ValueError("Crafting is only implemented for warrior factions")
        self.board = board
        self.faction = faction
        self.hand = hand
        self.deck = deck
        self.score = score
        self.supply = supply
        self.items = items
        self.improvements = improvements
        self.eyrie_leader = eyrie_leader
        self.used = []

    def pieces(self):
        kind = {"cats": "workshop", "birds": "roost", "mice": "sympathy"}[self.faction]
        result = []
        for number, state in self.board.clearings.items():
            for piece in state.buildings + state.tokens:
                if (piece.faction == self.faction and piece.kind == kind
                        and not any(piece is used for used in self.used)):
                    result.append((number, piece))
        return result

    def craft(self, card, pieces):
        if not isinstance(card, Card) or card not in self.hand or card not in self.deck.cards:
            raise ValueError("Choose a card from this faction's hand")
        if card in self.deck.draw_pile or card in self.deck.discard_pile \
                or card in self.deck.available_dominance.values():
            raise ValueError("The card is not available in the hand")
        if card.kind == "favor":
            raise NotImplementedError("Favor card effects are not yet implemented")
        if card.kind not in ("item", "improvement"):
            raise ValueError("This card cannot be crafted")
        if card.kind == "item" and self.supply[card.item] <= 0:
            raise ValueError("The crafted item is not available")
        if card.kind == "improvement" and any(existing.name == card.name
                                               for existing in self.improvements):
            raise ValueError("This improvement has already been crafted")
        pieces = list(pieces)
        available = self.pieces()
        if len(pieces) != len(card.craft):
            raise ValueError("Choose the required number of crafting pieces")
        if len({id(piece) for _, piece in pieces}) != len(pieces):
            raise ValueError("A crafting piece cannot be used twice")
        if any(not any(number == n and piece is candidate for n, candidate in available)
               for number, piece in pieces):
            raise ValueError("A chosen crafting piece is unavailable")
        suits = Counter(self.board.clearings[number].clearing.suit for number, _ in pieces)
        required = Counter(suit for suit in card.craft if suit != "any")
        if required - suits:
            raise ValueError("The crafting pieces do not match the card")
        if card.kind == "item":
            self.deck.discard(card)
            self.supply[card.item] -= 1
            self.items.append(card.item)
            points = card.points
            if self.faction == "birds" and self.eyrie_leader != "builder":
                points = 1
            self.score.gain(points)
        else:
            self.improvements.append(card)
        self.hand.remove(card)
        self.used.extend(piece for _, piece in pieces)


CAT_BUILDING_COSTS = (0, 1, 2, 3, 3, 4)
CAT_BUILDING_POINTS = {
    "sawmill": (0, 1, 2, 3, 4, 5),
    "workshop": (0, 2, 2, 3, 4, 5),
    "recruiter": (0, 1, 2, 3, 3, 4),
}


class CatDaylight:
    """Cats daylight actions."""

    def __init__(self, board, score, deck, hand):
        self.board = board
        self.score = score
        self.deck = deck
        self.hand = hand
        self.actions = 3
        self.recruited = False

    def _require_action(self):
        if self.actions <= 0:
            raise ValueError("No daylight actions remain")

    def _buildings(self, kind):
        return [
            number for number, state in self.board.clearings.items()
            for building in state.buildings
            if building.faction == "cats" and building.kind == kind
        ]

    def connected_wood(self, number):
        if number not in self.board.clearings or self.board.clearings[number].ruler() != "cats":
            raise ValueError("Cats must rule the building clearing")
        connected = {number}
        pending = [number]
        while pending:
            current = pending.pop()
            for neighbor in adjacent_clearings(current):
                if neighbor not in connected and self.board.clearings[neighbor].ruler() == "cats":
                    connected.add(neighbor)
                    pending.append(neighbor)
        return Counter({
            n: sum(token.faction == "cats" and token.kind == "wood"
                   for token in self.board.clearings[n].tokens)
            for n in connected
        })

    def build(self, number, kind, wood_locations):
        self._require_action()
        if kind not in CAT_BUILDINGS:
            raise ValueError("Unknown cat building")
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        clearing = self.board.clearings[number]
        if clearing.available_slots < 1:
            raise ValueError("No building slots are available")
        built = len(self._buildings(kind))
        if built >= len(CAT_BUILDING_COSTS):
            raise ValueError("No buildings of this type remain")
        wood = list(wood_locations)
        if len(wood) != CAT_BUILDING_COSTS[built]:
            raise ValueError("Select exactly the required amount of wood")
        if Counter(wood) - self.connected_wood(number):
            raise ValueError("Selected wood is not available in connected ruled clearings")
        for location in wood:
            tokens = self.board.clearings[location].tokens
            index = next(i for i, token in enumerate(tokens)
                         if token.faction == "cats" and token.kind == "wood")
            tokens.pop(index)
        clearing.add_building("cats", kind)
        self.score.gain(CAT_BUILDING_POINTS[kind][built])
        self.actions -= 1

    def recruit(self, selected=None):
        self._require_action()
        if self.recruited:
            raise ValueError("Recruitment may only be used once per turn")
        recruiters = self._buildings("recruiter")
        on_board = sum(state.warriors["cats"] for state in self.board.clearings.values())
        if on_board > 25:
            raise ValueError("More cat warriors are on the board than in the supply")
        count = min(25 - on_board, len(recruiters))
        if not count:
            raise ValueError("No warriors can be recruited")
        if selected is None:
            if count < len(recruiters):
                raise ValueError("Choose which recruiters receive warriors")
            selected = recruiters
        selected = list(selected)
        if len(selected) != count or Counter(selected) - Counter(recruiters):
            raise ValueError("Choose one warrior per available recruiter")
        for number in selected:
            self.board.place_warriors(number, "cats", 1)
        self.recruited = True
        self.actions -= 1

    def overwork(self, number, card):
        self._require_action()
        if number not in self.board.clearings or number not in self._buildings("sawmill"):
            raise ValueError("Choose a clearing with a sawmill")
        if card not in self.hand or not card.matches(self.board.clearings[number].clearing.suit):
            raise ValueError("Choose a matching card from the cats' hand")
        wood_on_board = sum(
            token.faction == "cats" and token.kind == "wood"
            for state in self.board.clearings.values() for token in state.tokens
        )
        if wood_on_board >= 8:
            raise ValueError("No wood tokens remain")
        self.deck.discard(card)
        self.hand.remove(card)
        self.board.clearings[number].add_token("cats", "wood")
        self.actions -= 1

    def discard_bird_for_action(self, card):
        self._require_action()
        if card not in self.hand or card.suit != "bird":
            raise ValueError("Choose a bird card from the cats' hand")
        self.deck.discard(card)
        self.hand.remove(card)
        self.actions += 1

    def move(self, source, destination, count, alliance=None, outrage_card=None):
        """March cat warriors; movement is one daylight action."""
        self._require_action()
        self.board.move_warriors(
            "cats", source, destination, count,
            alliance=alliance, hand=self.hand, outrage_card=outrage_card,
        )
        self.actions -= 1

    march = move

    def battle(self, number, defender, rolls=None, defender_score=None,
               attacker_pieces=(), defender_pieces=(),
               attacker_card=None, defender_card=None,
               attacker_improvements=(), defender_improvements=(),
               opponent_score=None, scores=None):
        """Battle in a clearing and spend one daylight action."""
        self._require_action()
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        if attacker_card is not None:
            if attacker_card not in self.hand:
                raise ValueError("Choose an Ambush card from the cats' hand")
            if attacker_card.kind != "ambush":
                raise ValueError("Choose an Ambush card")
        if defender_score is None:
            defender_score = opponent_score
        if defender_score is None and scores is not None:
            defender_score = scores.get(defender)
        if defender_score is None:
            defender_score = FactionScore()
        if rolls is None:
            rolls = (random.randint(0, 3), random.randint(0, 3))
        result = resolve_battle(
            self.board.clearings[number] if number in self.board.clearings else None,
            "cats", defender, self.score, defender_score, rolls,
            attacker_pieces=attacker_pieces,
            defender_pieces=defender_pieces,
            attacker_card=attacker_card,
            defender_card=defender_card,
            attacker_improvements=attacker_improvements,
            defender_improvements=defender_improvements,
        )
        if attacker_card is not None:
            self.deck.discard(attacker_card)
            self.hand.remove(attacker_card)
        self.actions -= 1
        return result


EYRIE_LEADERS = {
    "builder": ("recruit", "move"),
    "commander": ("move", "battle"),
    "charismatic": ("recruit", "battle"),
    "despot": ("move", "build"),
}
DECREE_ACTIONS = ("recruit", "move", "battle", "build")
CLEARING_SUITS = ("fox", "rabbit", "mouse")


@dataclass(frozen=True, eq=False)
class Vizier:
    suit: str = "bird"


class EyrieDecree:
    def __init__(self, leader):
        if leader not in EYRIE_LEADERS:
            raise ValueError(f"Unknown Eyrie leader: {leader}")
        self.columns = {action: [] for action in DECREE_ACTIONS}
        self.resolved = {action: [] for action in DECREE_ACTIONS}
        for action in EYRIE_LEADERS[leader]:
            self.columns[action].append(Vizier())

    def suits_needed(self, action):
        if action not in self.columns:
            raise ValueError(f"Unknown decree action: {action}")
        remaining = [card.suit for card in self.columns[action]]
        for suit in self.resolved[action]:
            remaining.remove(suit)
        return remaining

    def next_action(self):
        return next((action for action in DECREE_ACTIONS if self.suits_needed(action)), None)

    def record_resolution(self, action, clearing_suit):
        if clearing_suit not in CLEARING_SUITS:
            raise ValueError(f"Unknown clearing suit: {clearing_suit}")
        if action != self.next_action():
            raise ValueError("Decree actions must be resolved in order")
        remaining = self.suits_needed(action)
        if clearing_suit in remaining:
            self.resolved[action].append(clearing_suit)
        elif "bird" in remaining:
            self.resolved[action].append("bird")
        else:
            raise ValueError("The clearing does not match an unresolved decree card")

    def reset_resolutions(self):
        self.resolved = {action: [] for action in DECREE_ACTIONS}

    def bird_count(self):
        return sum(card.suit == "bird" for column in self.columns.values() for card in column)


class Eyrie:
    """Partial Eyrie rules: setup, decree bookkeeping, and turmoil."""

    def __init__(self, board, score, deck, hand, leader):
        self.board = board
        self.score = score
        self.deck = deck
        self.hand = hand
        self.leader = leader
        self.decree = EyrieDecree(leader)
        self.used_leaders = []
        self.cards_added = []

    def setup(self, corner):
        if corner not in OPPOSITE_CORNERS:
            raise ValueError("The first roost must be in a corner")
        if any(state.warriors["birds"] or any(piece.faction == "birds"
               for piece in state.buildings + state.tokens) for state in self.board.clearings.values()):
            raise ValueError("Eyrie pieces have already been placed")
        keeps = [n for n, state in self.board.clearings.items()
                 if any(piece.faction == "cats" and piece.kind == "keep"
                        for piece in state.tokens)]
        if keeps and (len(keeps) != 1 or keeps[0] not in OPPOSITE_CORNERS
                      or OPPOSITE_CORNERS[keeps[0]] != corner):
            raise ValueError("The first roost must be opposite the keep")
        clearing = self.board.clearings[corner]
        if clearing.available_slots < 1:
            raise ValueError("The roost needs an available building slot")
        clearing.add_building("birds", "roost")
        self.board.place_warriors(corner, "birds", 6)

    def start_birdsong(self):
        self.cards_added.clear()
        self.decree.reset_resolutions()

    def add_to_decree(self, action, card):
        if action not in DECREE_ACTIONS:
            raise ValueError(f"Unknown decree action: {action}")
        if card not in self.hand or not isinstance(card, Card):
            raise ValueError("Choose a card from the Eyrie hand")
        if len(self.cards_added) >= 2:
            raise ValueError("At most two cards can be added to the decree")
        if card.suit == "bird" and any(added.suit == "bird" for added in self.cards_added):
            raise ValueError("At most one bird card can be added each turn")
        self.hand.remove(card)
        self.decree.columns[action].append(card)
        self.cards_added.append(card)

    def can_start_daylight(self):
        return bool(self.cards_added) or not self.hand

    def _check_decree_clearing(self, action, number):
        if not self.can_start_daylight():
            raise ValueError("Add a card to the decree before daylight")
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        if self.decree.next_action() != action:
            raise ValueError("Decree actions must be resolved in order")
        suit = self.board.clearings[number].clearing.suit
        needed = self.decree.suits_needed(action)
        if suit not in needed and "bird" not in needed:
            raise ValueError("The clearing does not match an unresolved decree card")
        return suit

    def recruit(self, number):
        suit = self._check_decree_clearing("recruit", number)
        clearing = self.board.clearings[number]
        if not any(piece.faction == "birds" and piece.kind == "roost"
                   for piece in clearing.buildings):
            raise ValueError("Recruitment requires a roost")
        count = 2 if self.leader == "charismatic" else 1
        on_board = sum(state.warriors["birds"] for state in self.board.clearings.values())
        if on_board + count > 20:
            raise ValueError("Not enough Eyrie warriors remain")
        self.board.place_warriors(number, "birds", count)
        self.decree.record_resolution("recruit", suit)

    def move(self, source, destination, count, alliance=None, outrage_card=None):
        suit = self._check_decree_clearing("move", source)
        if alliance is not None and alliance.deck is not self.deck:
            raise ValueError("The Alliance must share the deck")
        self.board.move_warriors("birds", source, destination, count,
                                alliance=alliance, hand=self.hand, outrage_card=outrage_card)
        self.decree.record_resolution("move", suit)

    def build(self, number):
        suit = self._check_decree_clearing("build", number)
        clearing = self.board.clearings[number]
        roosts = sum(piece.faction == "birds" and piece.kind == "roost"
                     for state in self.board.clearings.values() for piece in state.buildings)
        if roosts >= 7:
            raise ValueError("No roosts remain")
        if clearing.ruler() != "birds" or clearing.available_slots < 1:
            raise ValueError("Building a roost requires rule and an available slot")
        if any(piece.kind == "roost" and piece.faction == "birds"
               for piece in clearing.buildings):
            raise ValueError("A clearing cannot contain more than one roost")
        if any(piece.kind == "keep" and piece.faction == "cats"
               for piece in clearing.tokens):
            raise ValueError("A roost cannot be built in the keep clearing")
        clearing.add_building("birds", "roost")
        self.decree.record_resolution("build", suit)

    def battle(self, number, defender, rolls=None, defender_score=None,
               attacker_pieces=(), defender_pieces=(),
               attacker_card=None, defender_card=None,
               attacker_improvements=(), defender_improvements=(),
               opponent_score=None, scores=None):
        """Resolve an Eyrie decree battle and record the clearing suit."""
        suit = self._check_decree_clearing("battle", number)
        if attacker_card is not None:
            if attacker_card not in self.hand:
                raise ValueError("Choose an Ambush card from the Eyrie hand")
            if attacker_card.kind != "ambush":
                raise ValueError("Choose an Ambush card")
        if defender_score is None:
            defender_score = opponent_score
        if defender_score is None and scores is not None:
            defender_score = scores.get(defender)
        if defender_score is None:
            defender_score = FactionScore()
        if rolls is None:
            rolls = (random.randint(0, 3), random.randint(0, 3))
        result = resolve_battle(
            self.board.clearings[number], "birds", defender,
            self.score, defender_score, rolls,
            attacker_pieces=attacker_pieces,
            defender_pieces=defender_pieces,
            attacker_card=attacker_card,
            defender_card=defender_card,
            attacker_improvements=attacker_improvements,
            defender_improvements=defender_improvements,
        )
        if attacker_card is not None:
            self.deck.discard(attacker_card)
            self.hand.remove(attacker_card)
        self.decree.record_resolution("battle", suit)
        return result

    def turmoil(self, new_leader):
        used = self.used_leaders + [self.leader]
        if len(used) == len(EYRIE_LEADERS):
            used = []
        if new_leader not in EYRIE_LEADERS or new_leader in used:
            raise ValueError("Choose an available leader")
        cards = [card for column in self.decree.columns.values()
                 for card in column if not isinstance(card, Vizier)]
        if len(set(cards)) != len(cards) or any(
            card not in self.deck.cards or card in self.deck.draw_pile
            or card in self.deck.discard_pile
            or card in self.deck.available_dominance.values()
            for card in cards
        ):
            raise ValueError("Decree contains an invalid card")
        birds = self.decree.bird_count()
        for card in cards:
            self.deck.discard(card)
        if self.score.dominance is None:
            self.score.points = max(0, self.score.points - birds)
        self.used_leaders = used
        self.leader = new_leader
        self.decree = EyrieDecree(new_leader)
        self.cards_added.clear()


SYMPATHY_COSTS = (1, 1, 1, 2, 2, 2, 3, 3, 3, 3)
SYMPATHY_POINTS = (0, 1, 1, 1, 2, 2, 3, 4, 4, 4)


class WoodlandAlliance:
    """Partial Woodland Alliance rules for supporters, sympathy, and revolt."""

    def __init__(self, board, score, deck, hand):
        self.board = board
        self.score = score
        self.deck = deck
        self.hand = hand
        self.supporters = []
        self.officers = 0
        self.setup_done = False

    def _has_base(self):
        return any(piece.faction == "mice" and piece.kind == "base"
                   for state in self.board.clearings.values() for piece in state.buildings)

    def _add_supporter(self, card):
        if not self._has_base() and len(self.supporters) >= 5:
            self.deck.discard(card)
        else:
            self.supporters.append(card)

    def setup(self):
        if self.setup_done:
            raise ValueError("Woodland Alliance is already set up")
        for card in self.deck.draw(3):
            self._add_supporter(card)
        self.setup_done = True

    def mobilize(self, card):
        if card not in self.hand:
            raise ValueError("Choose a card from the Alliance hand")
        self._add_supporter(card)
        self.hand.remove(card)

    def validate_outrage(self, hand, suit, card):
        if suit not in CLEARING_SUITS:
            raise ValueError("Unknown clearing suit")
        matching = [candidate for candidate in hand if candidate.matches(suit)]
        if matching and card not in matching:
            raise ValueError("Choose a matching card to give to the Alliance")
        if not matching and card is not None:
            raise ValueError("No matching card is available")
        if card is not None and (card not in self.deck.cards
                                 or card in self.deck.draw_pile
                                 or card in self.deck.discard_pile
                                 or card in self.deck.available_dominance.values()
                                 or card in self.supporters):
            raise ValueError("The outrage card is not available in the hand")

    def outrage(self, hand, suit, card=None):
        self.validate_outrage(hand, suit, card)
        if card is None:
            for drawn in self.deck.draw():
                self._add_supporter(drawn)
        else:
            self._add_supporter(card)
            hand.remove(card)

    def sympathetic_clearings(self):
        return [
            number for number, state in self.board.clearings.items()
            if any(token.faction == "mice" and token.kind == "sympathy"
                   for token in state.tokens)
        ]

    def sympathy_cost(self, number):
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        count = len(self.sympathetic_clearings())
        if count >= len(SYMPATHY_COSTS):
            raise ValueError("No sympathy tokens remain")
        state = self.board.clearings[number]
        martial_law = any(state.warriors[faction] >= 3 for faction in ("cats", "birds"))
        return SYMPATHY_COSTS[count] + int(martial_law)

    def _validate_supporters(self, cards, suit, count):
        if len(cards) != count or len(set(cards)) != len(cards):
            raise ValueError("Choose the required number of distinct supporters")
        if any(card not in self.supporters or not card.matches(suit) for card in cards):
            raise ValueError("Supporters must match the clearing's suit")
        if any(card not in self.deck.cards or card in self.deck.draw_pile
               or card in self.deck.discard_pile
               or card in self.deck.available_dominance.values() for card in cards):
            raise ValueError("Supporters contain an invalid card")

    def _discard_supporters(self, cards):
        for card in cards:
            self.deck.discard(card)
            self.supporters.remove(card)

    def warrior_supply(self):
        on_board = sum(state.warriors["mice"] for state in self.board.clearings.values())
        remaining = 10 - on_board - self.officers
        if remaining < 0:
            raise ValueError("More Alliance warriors are in use than in the supply")
        return remaining

    def spread_sympathy(self, number, cards):
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        state = self.board.clearings[number]
        sympathetic = self.sympathetic_clearings()
        if number in sympathetic:
            raise ValueError("The clearing already has sympathy")
        if any(token.faction == "cats" and token.kind == "keep" for token in state.tokens):
            raise ValueError("Sympathy cannot be placed in the keep clearing")
        if sympathetic and not any(number in adjacent_clearings(n) for n in sympathetic):
            raise ValueError("Sympathy must spread to an adjacent clearing")
        cards = list(cards)
        self._validate_supporters(cards, state.clearing.suit, self.sympathy_cost(number))
        self._discard_supporters(cards)
        state.add_token("mice", "sympathy")
        self.score.gain(SYMPATHY_POINTS[len(sympathetic)])

    def revolt(self, number, cards):
        if number not in self.board.clearings:
            raise ValueError("Unknown clearing")
        state = self.board.clearings[number]
        suit = state.clearing.suit
        sympathetic = self.sympathetic_clearings()
        if number not in sympathetic:
            raise ValueError("Revolt requires a sympathetic clearing")
        if any(other.clearing.suit == suit and any(
            piece.faction == "mice" and piece.kind == "base"
            for piece in other.buildings
        ) for other in self.board.clearings.values()):
            raise ValueError("The base for this suit is already on the board")
        surviving_buildings = sum(piece.faction == "mice" for piece in state.buildings)
        if surviving_buildings + int(state.clearing.ruin) >= state.clearing.slots:
            raise ValueError("There will be no room for the base")
        cards = list(cards)
        self._validate_supporters(cards, suit, 2)
        supply = self.warrior_supply()
        recruited = min(supply, sum(
            self.board.clearings[n].clearing.suit == suit for n in sympathetic
        ))
        self._discard_supporters(cards)
        for faction in ("cats", "birds"):
            state.warriors[faction] = 0
        removed = [piece for piece in state.buildings + state.tokens if piece.faction != "mice"]
        state.buildings[:] = [piece for piece in state.buildings if piece.faction == "mice"]
        state.tokens[:] = [piece for piece in state.tokens if piece.faction == "mice"]
        self.score.gain(len(removed))
        if recruited:
            self.board.place_warriors(number, "mice", recruited)
        if supply > recruited:
            self.officers += 1
        state.add_building("mice", "base")
        return removed

    def train(self, card):
        if card not in self.hand:
            raise ValueError("Choose a card from the Alliance hand")
        base_suits = {
            state.clearing.suit for state in self.board.clearings.values()
            if any(piece.faction == "mice" and piece.kind == "base"
                   for piece in state.buildings)
        }
        if not any(card.matches(suit) for suit in base_suits):
            raise ValueError("The card must match a built base")
        if self.warrior_supply() == 0:
            raise ValueError("No Alliance warriors remain")
        self.deck.discard(card)
        self.hand.remove(card)
        self.officers += 1


class AllianceEvening:
    """Alliance military operations."""

    def __init__(self, alliance):
        self.alliance = alliance
        self.actions = alliance.officers

    def _require_action(self):
        if self.actions <= 0:
            raise ValueError("No military operations remain")

    def recruit(self, number):
        self._require_action()
        board = self.alliance.board
        if number not in board.clearings:
            raise ValueError("Unknown clearing")
        if not any(piece.faction == "mice" and piece.kind == "base"
                   for piece in board.clearings[number].buildings):
            raise ValueError("Recruitment requires an Alliance base")
        if self.alliance.warrior_supply() <= 0:
            raise ValueError("No Alliance warriors remain")
        board.place_warriors(number, "mice", 1)
        self.actions -= 1

    def move(self, source, destination, count):
        self._require_action()
        self.alliance.board.move_warriors("mice", source, destination, count)
        self.actions -= 1

    def battle(self, number, defender, rolls=None, defender_score=None,
               attacker_pieces=(), defender_pieces=(),
               attacker_card=None, defender_card=None,
               attacker_improvements=(), defender_improvements=(),
               opponent_score=None, scores=None):
        """Battle for the Woodland Alliance and spend one military operation."""
        self._require_action()
        if number not in self.alliance.board.clearings:
            raise ValueError("Unknown clearing")
        if attacker_card is not None:
            if attacker_card not in self.alliance.hand:
                raise ValueError("Choose an Ambush card from the Alliance hand")
            if attacker_card.kind != "ambush":
                raise ValueError("Choose an Ambush card")
        if defender_score is None:
            defender_score = opponent_score
        if defender_score is None and scores is not None:
            defender_score = scores.get(defender)
        if defender_score is None:
            defender_score = FactionScore()
        if rolls is None:
            rolls = (random.randint(0, 3), random.randint(0, 3))
        result = resolve_battle(
            self.alliance.board.clearings[number]
            if number in self.alliance.board.clearings else None,
            "mice", defender, self.alliance.score, defender_score, rolls,
            attacker_pieces=attacker_pieces,
            defender_pieces=defender_pieces,
            attacker_card=attacker_card,
            defender_card=defender_card,
            attacker_improvements=attacker_improvements,
            defender_improvements=defender_improvements,
        )
        if attacker_card is not None:
            self.alliance.deck.discard(attacker_card)
            self.alliance.hand.remove(attacker_card)
        self.actions -= 1
        return result

    def organize(self, number):
        self._require_action()
        board = self.alliance.board
        if number not in board.clearings:
            raise ValueError("Unknown clearing")
        state = board.clearings[number]
        sympathetic = self.alliance.sympathetic_clearings()
        if number in sympathetic:
            raise ValueError("The clearing already has sympathy")
        if len(sympathetic) >= len(SYMPATHY_POINTS):
            raise ValueError("No sympathy tokens remain")
        if state.warriors["mice"] <= 0:
            raise ValueError("Organizing requires an Alliance warrior")
        if any(token.faction == "cats" and token.kind == "keep" for token in state.tokens):
            raise ValueError("Sympathy cannot be placed in the keep clearing")
        state.warriors["mice"] -= 1
        state.add_token("mice", "sympathy")
        self.alliance.score.gain(SYMPATHY_POINTS[len(sympathetic)])
        self.actions -= 1


TURN_PHASES = ("birdsong", "daylight", "evening")
FACTIONS = frozenset(("cats", "birds", "mice", "racoon"))


class TurnLoop:
    """Coordinate phases after setup; callers execute and finish each faction's phase."""

    def __init__(self, board, scores, order):
        order = tuple(order)
        if not order or len(set(order)) != len(order) or set(order) != set(scores):
            raise ValueError("Turn order must contain each player exactly once")
        if not set(order).issubset(FACTIONS):
            raise ValueError("Unknown faction in turn order")
        if any(not isinstance(score, FactionScore) for score in scores.values()):
            raise ValueError("Each player needs a faction score")
        if len({id(score) for score in scores.values()}) != len(scores):
            raise ValueError("Players cannot share a faction score")
        self.board = board
        self.scores = dict(scores)
        self.order = order
        self.player_index = 0
        self.phase_index = 0
        self.round = 1
        self.winner = None
        self.win_type = None
        self._check_points()
        if self.winner is None:
            self._check_dominance()

    @property
    def current_player(self):
        return self.order[self.player_index]

    @property
    def phase(self):
        return TURN_PHASES[self.phase_index]

    @property
    def finished(self):
        return self.winner is not None

    def _require_turn(self, faction):
        if self.finished:
            raise ValueError("The game has finished")
        if faction != self.current_player:
            raise ValueError("It is not this faction's turn")

    def _check_points(self):
        winners = [faction for faction in self.order if self.scores[faction].won_on_points()]
        if len(winners) > 1:
            raise RuntimeError("Multiple point winners; resolve scoring one effect at a time")
        if winners:
            self.winner = winners[0]
            self.win_type = "points"

    def _check_dominance(self):
        faction = self.current_player
        if self.scores[faction].won_on_birdsong(self.board, faction):
            self.winner = faction
            self.win_type = "dominance"

    def perform(self, faction, action, *args, **kwargs):
        """Perform one rules effect and check all players for a point victory."""
        self._require_turn(faction)
        if not callable(action):
            raise ValueError("A callable game action is required")
        try:
            return action(*args, **kwargs)
        finally:
            self._check_points()

    def finish_phase(self, faction):
        """Finish a validated phase; the faction rules must decide when it may end."""
        self._require_turn(faction)
        self._check_points()
        if self.finished:
            return
        self.phase_index += 1
        if self.phase_index == len(TURN_PHASES):
            self.phase_index = 0
            self.player_index += 1
            if self.player_index == len(self.order):
                self.player_index = 0
                self.round += 1
            self._check_dominance()


class CatComputer:
    """Choose one implemented cats daylight action; this is not a full-turn AI."""

    def __init__(self, game, daylight):
        if game.board is not daylight.board or game.scores.get("cats") is not daylight.score:
            raise ValueError("The cats' actions must use the game's board and score")
        self.game = game
        self.daylight = daylight

    def step(self):
        self.game._require_turn("cats")
        if self.game.phase != "daylight":
            raise ValueError("Cats AI can only act during daylight")
        turn = self.daylight
        if turn.actions <= 0:
            return None

        for number, clearing in sorted(turn.board.clearings.items()):
            if clearing.warriors["cats"] < 1:
                continue
            defenders = [
                faction for faction in ("birds", "mice")
                if clearing.warriors[faction] or any(
                    piece.faction == faction
                    for piece in clearing.buildings + clearing.tokens
                )
            ]
            if defenders:
                defender = max(
                    defenders,
                    key=lambda faction: (
                        clearing.warriors[faction],
                        sum(piece.faction == faction
                            for piece in clearing.buildings + clearing.tokens),
                    ),
                )
                defender_score = self.game.scores.get(defender)
                if defender_score is None:
                    return None
                rolls = (0, 0)
                attack_hits, defend_hits = battle_hits(
                    clearing.warriors["cats"],
                    clearing.warriors[defender],
                    defender,
                    rolls,
                )
                attacker_cardboard = [
                    piece for piece in clearing.buildings + clearing.tokens
                    if piece.faction == "cats"
                ]
                defender_cardboard = [
                    piece for piece in clearing.buildings + clearing.tokens
                    if piece.faction == defender
                ]
                attacker_losses = min(
                    defend_hits,
                    len(attacker_cardboard) + clearing.warriors["cats"],
                ) - min(defend_hits, clearing.warriors["cats"])
                defender_losses = min(
                    attack_hits,
                    len(defender_cardboard) + clearing.warriors[defender],
                ) - min(attack_hits, clearing.warriors[defender])
                self.game.perform(
                    "cats", turn.battle, number, defender,
                    rolls, defender_score,
                    tuple(attacker_cardboard[:max(0, attacker_losses)]),
                    tuple(defender_cardboard[:max(0, defender_losses)]),
                )
                return f"Battled {defender} in clearing {number}"

        candidates = []
        for number, clearing in sorted(turn.board.clearings.items()):
            if clearing.ruler() != "cats" or clearing.available_slots < 1:
                continue
            available = list(turn.connected_wood(number).elements())
            for kind in CAT_BUILDINGS:
                built = len(turn._buildings(kind))
                if built >= len(CAT_BUILDING_COSTS):
                    continue
                cost = CAT_BUILDING_COSTS[built]
                if len(available) >= cost:
                    candidates.append((CAT_BUILDING_POINTS[kind][built], number, kind,
                                       sorted(available)[:cost]))
        if candidates:
            _, number, kind, wood = max(candidates, key=lambda candidate: candidate[0])
            self.game.perform("cats", turn.build, number, kind, wood)
            return f"Built {kind} in clearing {number}"

        recruiters = turn._buildings("recruiter")
        on_board = sum(state.warriors["cats"] for state in turn.board.clearings.values())
        if on_board > 25:
            raise ValueError("More cat warriors are on the board than in the supply")
        count = min(25 - on_board, len(recruiters))
        if not turn.recruited and count:
            selected = sorted(recruiters)[:count]
            self.game.perform("cats", turn.recruit, selected)
            return "Recruited cat warriors"

        wood_count = sum(
            token.faction == "cats" and token.kind == "wood"
            for clearing in turn.board.clearings.values() for token in clearing.tokens
        )
        if wood_count > 8:
            raise ValueError("More wood tokens are on the board than in the supply")
        if wood_count < 8:
            for number in sorted(turn._buildings("sawmill")):
                suit = turn.board.clearings[number].clearing.suit
                cards = [card for card in turn.hand if card.matches(suit)]
                if cards:
                    card = min(cards, key=lambda item: item.suit == "bird")
                    self.game.perform("cats", turn.overwork, number, card)
                    return f"Overworked sawmill in clearing {number}"
        return None


class EyrieComputer:
    """Choose supported decree actions."""

    def __init__(self, game, eyrie, alliance=None):
        if game.board is not eyrie.board or game.scores.get("birds") is not eyrie.score:
            raise ValueError("The Eyrie's actions must use the game's board and score")
        if alliance is not None and (alliance.board is not eyrie.board
                                     or alliance.deck is not eyrie.deck):
            raise ValueError("The Alliance must share the board and deck")
        self.game = game
        self.eyrie = eyrie
        self.alliance = alliance

    def step(self):
        self.game._require_turn("birds")
        if self.game.phase != "daylight":
            raise ValueError("Eyrie AI can only act during daylight")
        faction = self.eyrie
        if not faction.can_start_daylight():
            raise ValueError("Add a card to the decree before daylight")
        action = faction.decree.next_action()
        if action is None:
            return None
        if action == "battle":
            states = sorted(faction.board.clearings.items())
            for number, state in states:
                if state.warriors["birds"] < 1:
                    continue
                defenders = [
                    defender for defender in ("cats", "mice")
                    if state.warriors[defender] or any(
                        piece.faction == defender
                        for piece in state.buildings + state.tokens
                    )
                ]
                if not defenders:
                    continue
                defender = max(
                    defenders,
                    key=lambda candidate: (
                        state.warriors[candidate],
                        sum(piece.faction == candidate
                            for piece in state.buildings + state.tokens),
                    ),
                )
                defender_score = self.game.scores.get(defender)
                if defender_score is None:
                    continue
                ambush = next((card for card in faction.hand
                               if card.kind == "ambush"
                               and card.matches(state.clearing.suit)), None)
                rolls = (0, 0)
                attack_hits, defend_hits = battle_hits(
                    state.warriors["birds"],
                    state.warriors[defender],
                    defender,
                    rolls,
                )
                attacker_cardboard = [
                    piece for piece in state.buildings + state.tokens
                    if piece.faction == "birds"
                ]
                defender_pieces = tuple(
                    piece for piece in state.buildings + state.tokens
                    if piece.faction == defender
                )
                attacker_losses = min(
                    defend_hits,
                    len(attacker_cardboard) + state.warriors["birds"],
                ) - min(defend_hits, state.warriors["birds"])
                defender_losses = min(
                    attack_hits,
                    len(defender_pieces) + state.warriors[defender],
                ) - min(attack_hits, state.warriors[defender])
                self.game.perform(
                    "birds", faction.battle, number, defender,
                    rolls, defender_score,
                    tuple(attacker_cardboard[:max(0, attacker_losses)]),
                    defender_pieces[:max(0, defender_losses)],
                )
                return f"Battled {defender} in clearing {number}"
            return None
        needed = faction.decree.suits_needed(action)
        matches = lambda state: state.clearing.suit in needed or "bird" in needed
        states = sorted(faction.board.clearings.items())
        if action == "recruit":
            required = 2 if faction.leader == "charismatic" else 1
            supply = 20 - sum(state.warriors["birds"] for _, state in states)
            for number, state in states:
                if supply >= required and matches(state) and any(
                    piece.faction == "birds" and piece.kind == "roost"
                    for piece in state.buildings
                ):
                    self.game.perform("birds", faction.recruit, number)
                    return f"Recruited in clearing {number}"
        elif action == "move":
            blocked_by_outrage = False
            for source, state in states:
                if not state.warriors["birds"] or not matches(state):
                    continue
                for destination in adjacent_clearings(source):
                    target = faction.board.clearings[destination]
                    if "birds" not in (state.ruler(), target.ruler()):
                        continue
                    if any(token.faction == "mice" and token.kind == "sympathy"
                           for token in target.tokens):
                        if self.alliance is None:
                            blocked_by_outrage = True
                            continue
                        matching_cards = [card for card in faction.hand
                                          if card.matches(target.clearing.suit)]
                        card = min(matching_cards, key=lambda item: item.suit == "bird") \
                            if matching_cards else None
                        self.game.perform("birds", faction.move, source, destination, 1,
                                          self.alliance, card)
                    else:
                        self.game.perform("birds", faction.move, source, destination, 1)
                    return f"Moved from clearing {source} to {destination}"
            if blocked_by_outrage:
                raise ValueError("An Alliance is required to resolve outrage")
        elif action == "build":
            roosts = sum(piece.faction == "birds" and piece.kind == "roost"
                         for _, state in states for piece in state.buildings)
            for number, state in states:
                if (roosts < 7 and matches(state) and state.ruler() == "birds"
                    and state.available_slots > 0
                    and not any(piece.faction == "birds" and piece.kind == "roost"
                                for piece in state.buildings)
                    and not any(token.faction == "cats" and token.kind == "keep"
                                for token in state.tokens)):
                    self.game.perform("birds", faction.build, number)
                    return f"Built roost in clearing {number}"
        return None


def main():
    try:
        import pygame
    except ImportError:
        raise SystemExit("Pygame is required: python3 -m pip install pygame")

    pygame.init()
    try:
        screen = pygame.display.set_mode((1140, 720))
        pygame.display.set_caption("Root - Python map preview (not playable)")
        font = pygame.font.Font(None, 24)
        small = pygame.font.Font(None, 20)
        title = pygame.font.Font(None, 32)
        clock = pygame.time.Clock()
        colors = {"fox": "#c46a49", "mouse": "#dcb86c", "rabbit": "#d9cedd"}
        selected = None
        running = True

        def text(value, x, y, color="#f1eee1", size=font):
            screen.blit(size.render(value, True, color), (x, y))

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for number, (x, y) in POSITIONS.items():
                        if pygame.Rect(x, y, 145, 74).collidepoint(event.pos):
                            selected = number
                            break

            screen.fill("#182821")
            text("ROOT / THE WOODLANDS", 24, 18, "#edc975", title)
            text("Map preview only - click a clearing for details.", 26, 50, "#b6c8b7", small)
            for a, b in PATHS:
                ax, ay = POSITIONS[a]
                bx, by = POSITIONS[b]
                pygame.draw.line(screen, "#768b70", (ax + 72, ay + 37), (bx + 72, by + 37))
            for number, clearing in CLEARINGS.items():
                x, y = POSITIONS[number]
                rect = pygame.Rect(x, y, 145, 74)
                pygame.draw.rect(screen, "#263c30", rect)
                pygame.draw.rect(screen, "#edc975" if selected == number else colors[clearing.suit], rect, 2)
                text(f"{number}  {clearing.suit.capitalize()}", x + 7, y + 5, colors[clearing.suit])
                text(f"Slots: {clearing.slots}", x + 7, y + 29, size=small)
                text("Ruin" if clearing.ruin else "No ruin", x + 7, y + 49, "#b6c8b7", small)
            for name, (x, y) in FOREST_POSITIONS.items():
                pygame.draw.rect(screen, "#50725d", (x, y, 42, 28))
                text(name, x + 8, y + 4)

            pygame.draw.rect(screen, "#23342c", (740, 0, 400, 720))
            text("Python port - in progress", 758, 20, "#edc975", title)
            text("This is a map preview, not a playable game.", 758, 65, size=small)
            text("Rules, turns, and AI are not connected yet.", 758, 90, size=small)
            if selected is not None:
                clearing = CLEARINGS[selected]
                text(f"Clearing {selected}: {clearing.suit}", 758, 150)
                text(f"Building slots: {clearing.slots}", 758, 180)
                text(f"Ruin: {'yes' if clearing.ruin else 'no'}", 758, 210)
                text("Paths: " + ", ".join(map(str, adjacent_clearings(selected))), 758, 240)
            text("Escape closes the preview.", 24, 685, "#b6c8b7", small)
            pygame.display.flip()
            clock.tick(30)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
