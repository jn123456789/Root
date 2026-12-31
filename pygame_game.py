"""Pygame interface to the existing Root rules engine."""

import argparse
import json
import queue
import subprocess
import threading
from pathlib import Path

from main import FOREST_POSITIONS, PATHS, POSITIONS


ROOT = Path(__file__).resolve().parent
FACTIONS = ("cats", "birds", "mice", "racoon")


class Engine:
    def __init__(self, humans):
        if isinstance(humans, str):
            humans = [humans]
        try:
            self.process = subprocess.Popen(
                ["ruby", str(ROOT / "bin" / "pygame-engine"), json.dumps(humans)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                text=True, encoding="utf-8", bufsize=1,
            )
        except FileNotFoundError as error:
            raise SystemExit("Ruby is required to run the rules engine") from error
        self.commands = queue.Queue()
        self.results = queue.Queue()
        self.pending = False
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _worker(self):
        try:
            while True:
                command = self.commands.get()
                if command is None:
                    return
                self.process.stdin.write(json.dumps(command) + "\n")
                self.process.stdin.flush()
                line = self.process.stdout.readline()
                if not line:
                    raise RuntimeError("Rules engine exited unexpectedly; see terminal for details")
                self.results.put(json.loads(line))
        except (OSError, ValueError, RuntimeError) as error:
            self.results.put({"status": "error", "error": str(error)})

    def send(self, action, **args):
        if self.pending:
            return False
        self.pending = True
        self.commands.put({"action": action, **args})
        return True

    def receive(self):
        try:
            state = self.results.get_nowait()
        except queue.Empty:
            return None
        self.pending = False
        return state

    def close(self):
        self.commands.put(None)
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.thread.join(timeout=2)
        self.process.stdin.close()
        self.process.stdout.close()


def setup_screen(pygame, screen, default_faction):
    font = pygame.font.Font(None, 32)
    title = pygame.font.Font(None, 52)
    small = pygame.font.Font(None, 24)
    humans = {faction: faction == default_faction for faction in FACTIONS}
    selected = 0
    clock = pygame.time.Clock()
    row_rects = [pygame.Rect(320, 175 + index * 75, 500, 60) for index in range(4)]
    start = pygame.Rect(320, 500, 500, 60)

    def toggle(index):
        faction = FACTIONS[index]
        humans[faction] = not humans[faction]

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % 5
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % 5
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if selected == 4:
                        return [faction for faction in FACTIONS if humans[faction]]
                    toggle(selected)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for index, rect in enumerate(row_rects):
                    if rect.collidepoint(event.pos):
                        selected = index
                        toggle(index)
                        break
                if start.collidepoint(event.pos):
                    return [faction for faction in FACTIONS if humans[faction]]

        screen.fill("#182821")
        screen.blit(title.render("ROOT", True, "#edc975"), (320, 55))
        screen.blit(font.render("Choose players", True, "#f1eee1"), (320, 115))
        for index, faction in enumerate(FACTIONS):
            rect = row_rects[index]
            pygame.draw.rect(screen, "#546e50" if selected == index else "#334c3c", rect)
            screen.blit(font.render(faction.capitalize(), True, "#f1eee1"), (rect.x + 18, rect.y + 17))
            label = "Human" if humans[faction] else "AI"
            screen.blit(font.render(label, True, "#edc975"), (rect.right - 125, rect.y + 17))
        pygame.draw.rect(screen, "#546e50" if selected == 4 else "#334c3c", start)
        screen.blit(font.render("Start game", True, "#f1eee1"), (start.x + 18, start.y + 17))
        screen.blit(small.render("Click or use Up/Down and Enter to toggle. All-AI games are supported.",
                                 True, "#b6c8b7"), (320, 590))
        pygame.display.flip()
        clock.tick(30)


def run(faction="racoon"):
    try:
        import pygame
    except ImportError as error:
        raise SystemExit("Pygame is required: python3 -m pip install pygame") from error

    pygame.init()
    engine = None
    try:
        screen = pygame.display.set_mode((1140, 720))
        pygame.display.set_caption("Root")
        font = pygame.font.Font(None, 24)
        small = pygame.font.Font(None, 20)
        title = pygame.font.Font(None, 32)
        clock = pygame.time.Clock()
        humans = setup_screen(pygame, screen, faction)
        if humans is None:
            return
        engine = Engine(humans)
        engine.send("advance")
        state = {"status": "running", "locations": [], "scores": [], "options": [], "panels": {}}
        selected = scroll = modal_scroll = 0
        modal = None
        handoff = None
        viewer = None
        rows = []
        colors = {"fox": "#c46a49", "mouse": "#dcb86c", "rabbit": "#d9cedd"}

        def text(value, x, y, color="#f1eee1", size=font):
            screen.blit(size.render(str(value), True, color), (x, y))

        def wrap(value, width, size=font):
            result = []
            for paragraph in str(value).split("\n"):
                line = ""
                for word in paragraph.split():
                    candidate = f"{line} {word}".strip()
                    if line and size.size(candidate)[0] > width:
                        result.append(line)
                        line = word
                    else:
                        line = candidate
                result.append(line)
            return result

        def choose(index):
            if state["status"] == "prompt" and 0 <= index < len(state["options"]):
                engine.send("choose", index=index)

        running = True
        while running:
            handoff_started = False
            update = engine.receive()
            if update is not None:
                state = update
                selected = scroll = 0
                if state["status"] in ("prompt", "hand") and state.get("faction") != viewer:
                    viewer = state["faction"]
                    handoff = viewer if len(humans) > 1 else None
                    handoff_started = bool(handoff)
                    modal = None
                if state["status"] == "hand":
                    modal = "revealed"
                    modal_scroll = 0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif handoff:
                    if not handoff_started and ((event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE))
                            or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1)):
                        handoff = None
                    elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        running = False
                    continue
                elif event.type == pygame.KEYDOWN:
                    if modal:
                        if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                            if modal == "revealed":
                                engine.send("dismiss")
                            modal = None
                        elif event.key == pygame.K_DOWN:
                            modal_scroll += 3
                        elif event.key == pygame.K_UP:
                            modal_scroll = max(0, modal_scroll - 3)
                    elif event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key in (pygame.K_i, pygame.K_h, pygame.K_l, pygame.K_d, pygame.K_q):
                        modal = {pygame.K_i: "info", pygame.K_h: "hand", pygame.K_l: "history",
                                 pygame.K_d: "discard", pygame.K_q: "quests"}[event.key]
                        modal_scroll = 0
                    elif event.key in (pygame.K_UP, pygame.K_DOWN) and state.get("options"):
                        selected = max(0, min(len(state["options"]) - 1, selected +
                                              (-1 if event.key == pygame.K_UP else 1)))
                        if selected < len(rows):
                            top, height = rows[selected]
                            if top < 190:
                                scroll = max(0, scroll - (190 - top))
                            elif top + height > 670:
                                scroll += top + height - 670
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        choose(selected)
                elif event.type == pygame.MOUSEWHEEL:
                    if modal:
                        modal_scroll = max(0, modal_scroll - event.y * 3)
                    else:
                        scroll = max(0, scroll - event.y * 100)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not modal:
                    x, y = event.pos
                    if x >= 756 and 190 <= y < 670:
                        for index, (top, height) in enumerate(rows):
                            if top <= y < top + height - 4:
                                choose(index)
                                break
                    elif x < 740:
                        for node in state.get("locations", []):
                            pos = FOREST_POSITIONS.get(node["id"]) if node["forest"] else POSITIONS.get(node["id"])
                            if pos and pygame.Rect(*pos, *( (42, 28) if node["forest"] else (145, 74) )).collidepoint(x, y):
                                matching = [i for i, option in enumerate(state.get("options", []))
                                            if option["location"] == node["id"]]
                                if len(matching) == 1:
                                    choose(matching[0])
                                else:
                                    modal = node
                                    modal_scroll = 0
                                break

            if state["status"] == "running" and not engine.pending:
                engine.send("advance")

            screen.fill("#182821")
            text("ROOT / THE WOODLANDS", 24, 18, "#edc975", title)
            text("Click a highlighted location to choose it, or another for details.", 26, 50, "#b6c8b7", small)
            for a, b in PATHS:
                ax, ay = POSITIONS[a]
                bx, by = POSITIONS[b]
                pygame.draw.line(screen, "#768b70", (ax + 72, ay + 37), (bx + 72, by + 37))
            choices = [option["location"] for option in state.get("options", [])]
            for node in state.get("locations", []):
                node_id = node["id"]
                if node["forest"]:
                    x, y = FOREST_POSITIONS[node_id]
                    pygame.draw.rect(screen, "#edc975" if node_id in choices else "#50725d", (x, y, 42, 28))
                    text(str(node_id) + ("*" if node["pieces"]["warriors"] else ""), x + 8, y + 4)
                    continue
                x, y = POSITIONS[node_id]
                color = colors[node["suit"]]
                pygame.draw.rect(screen, "#263c30", (x, y, 145, 74))
                pygame.draw.rect(screen, "#edc975" if node_id in choices else color, (x, y, 145, 74), 2)
                text(f"{node_id}  {node['suit'].capitalize()}", x + 7, y + 5, color)
                warriors = {}
                for piece in node["pieces"]["warriors"]:
                    faction_name = piece["faction"]
                    warriors[faction_name] = warriors.get(faction_name, 0) + 1
                text(" ".join(f"{key[0].upper()}:{value}" for key, value in warriors.items()) or "Warriors: none",
                     x + 7, y + 28, size=small)
                pieces = node["pieces"]["buildings"] + node["pieces"]["tokens"]
                label = ", ".join(str(piece["type"]) for piece in pieces) or "No buildings/tokens"
                while label and small.size(label)[0] > 132:
                    label = label[:-1]
                text(label, x + 7, y + 49, "#b6c8b7", small)

            text("I: faction boards  H: hand  L: history  D: discard  Q: quests", 24, 676, "#b6c8b7", small)
            text("Up/Down and Enter to choose. Mouse wheel scrolls. Esc exits.", 24, 697, "#b6c8b7", small)
            pygame.draw.rect(screen, "#23342c", (740, 0, 400, 720))
            text((state.get("faction") or "AI game").capitalize(), 758, 18, "#edc975", title)
            text("    ".join(f"{s['faction'][0].upper()}: {s['points']}" for s in state.get("scores", [])),
                 758, 52, "#b6c8b7", small)
            status = state["status"]
            message = (state.get("prompt") if status == "prompt" else
                       f"Game error: {state.get('error')}" if status == "error" else
                       "Game over. Open history with L." if status == "finished" else
                       "The game is thinking...")
            for i, line in enumerate(wrap(message, 355)):
                text(line, 758, 90 + i * 20)
            rows = []
            if status == "prompt":
                y = 190 - scroll
                screen.set_clip((752, 190, 388, 480))
                for index, option in enumerate(state["options"]):
                    lines = wrap(option["label"], 350)
                    height = max(38, len(lines) * 19 + 14)
                    pygame.draw.rect(screen, "#546e50" if index == selected else "#334c3c",
                                     (756, y, 368, height - 4))
                    for i, line in enumerate(lines):
                        text(line, 764, y + 7 + i * 19)
                    rows.append((y, height))
                    y += height
                screen.set_clip(None)
                scroll = min(scroll, max(0, y + scroll - 670))
                text("Mouse wheel: scroll choices", 758, 687, "#b6c8b7", small)
            if modal:
                pygame.draw.rect(screen, "#101b16", (35, 40, 1070, 640))
                if isinstance(modal, dict):
                    node = modal
                    heading = f"{'Forest' if node['forest'] else 'Clearing'} {node['id']}"
                    lines = [f"Suit: {node['suit']}", f"Paths: {', '.join(map(str, node['adjacent']))}"]
                    if not node["forest"]:
                        lines += [f"Available building slots: {node['slots']}", f"Ruled by: {node['ruler'] or 'none'}"]
                    for label, pieces in node["pieces"].items():
                        descriptions = [f"{piece['faction'] or ''} {piece['type']}".strip() for piece in pieces]
                        lines.append(f"{label.capitalize()}: {', '.join(descriptions) or 'none'}")
                else:
                    heading = {"info": "Faction boards", "hand": "Your hand", "history": "Game history",
                               "discard": "Discard pile", "quests": "Active quests", "revealed": "Revealed hand"}[modal]
                    lines = state.get("panels", {}).get(modal, [])
                text(heading, 58, 60, "#edc975", title)
                visible = [part for line in lines for part in wrap(line, 990)]
                modal_scroll = min(modal_scroll, max(0, len(visible) - 26))
                screen.set_clip((58, 100, 1024, 540))
                for i, line in enumerate(visible[modal_scroll:]):
                    text(line, 58, 105 + i * 20)
                screen.set_clip(None)
                text("Up/Down or mouse wheel: scroll    Enter / Esc: close", 58, 665)
            if handoff:
                screen.fill("#182821")
                text("Pass the device", 410, 260, "#edc975", title)
                text(f"{handoff.capitalize()} player: press Enter or click when ready.", 350, 315)
            pygame.display.flip()
            clock.tick(30)
    finally:
        if engine is not None:
            engine.close()
        pygame.quit()


def main():
    parser = argparse.ArgumentParser(description="Play Root using the pygame interface")
    parser.add_argument("faction", nargs="?", choices=FACTIONS,
                        default="racoon")
    args = parser.parse_args()
    run(args.faction)


if __name__ == "__main__":
    main()
