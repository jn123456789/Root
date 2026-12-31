# Root

This is my take on a digital version of Root.

This version is complete in terms of all base game mechanics, but the AI could be improved.

It works, I'm happy with it as a learning exercise, but it's no longer supported.

Stay tuned for more info on my next related project!

## Gameplay

![Full Game Screen](./screenshots/full.png)

It's a full game run through, you start the game, it'll show you relevant information on each of the factions.

Whatever their game boards would normally display.

The Cats for example, show how many more buildings they have on their track, the Birds have their decree.

After that it'll take you through a guided through version of the game, you'll see all your available actions, can cancel actions, use cards, the whole jingle jangle.

## The Why

![Look at all that code coverage](./screenshots/test_cov.png)

This was honestly just me wanting to build out a slightly more complex project that was in a different vein than a normal web app.

It was really fun building something that was more of a long runnng process, and building out a complicated system.

All while keeping the entire thing at 100% code coverage, and 100% branch coverage.

A commit never went below 99% code coverage. Or you know, rarely did. Don't hold me to this please.

## Installation

For the original Gosu interface, you'll need Ruby 2.7.8 (selected by
`.ruby-version` if you use rbenv), Bundler, and a graphical desktop. On Debian,
Ubuntu, or the Linux environment on a Chromebook, install the Gosu build
dependencies and project gems:

```sh
sudo apt update
sudo apt install build-essential libsdl2-dev libgl1-mesa-dev libgmp-dev libfontconfig1-dev
bundle config set --local path vendor/bundle
bundle config set --local without development
bundle install
```

Run these commands from the cloned repository. On other platforms, see the
[Gosu installation guide](https://github.com/gosu/gosu/wiki). To install the
development and test tools as well, run `bundle config unset --local without`
before `bundle install`.


## Usage

The pygame interface runs the existing Ruby rules engine as a local subprocess.
Python renders the board and sends choices to the engine; it does not use the
experimental, incomplete Python rules in `main.py`. Ruby and its `rainbow` and
`terminal-table` gems are therefore required alongside Python and pygame.

On Chromebook Linux, Debian, or Ubuntu, install Python and Pygame in a virtual
environment from the repository directory:

```sh
sudo apt update
sudo apt install python3 python3-venv ruby
gem install --user-install rainbow -v 3.0.0
gem install --user-install terminal-table -v 1.8.0
python3 -m venv .venv
.venv/bin/python -m pip install pygame
.venv/bin/python main.py cats
```

Alternatively, if you have `uv` installed, run `uv run --with pygame main.py`.
The home screen lets you set each faction to Human or AI, including an
all-AI game. Click a faction or use the arrow keys and Enter to toggle it,
then choose Start game. When control passes between human players, a handoff
screen hides private information until the next player is ready. An optional
argument (`cats`, `birds`, `mice`, or `racoon`) changes the initially selected
human faction; the default is `racoon`.

Choose options with the mouse or the arrow keys and Enter. Click a highlighted
clearing to select it, or another location for details. Use the mouse wheel to
scroll. Press `I`, `H`, `L`, `D`, or `Q` to view faction boards, your hand,
history, the discard pile, or quests. Escape closes a panel or exits.

Run the graphical game with:

```sh
bundle exec ruby bin/play-gui cats
```

Replace `cats` with `birds`, `mice`, or `racoon` to play that faction; omitting
the faction defaults to `racoon`. Click a choice in the right-hand panel, or
use the arrow keys and Enter. Use the mouse wheel to scroll long lists. Click
a clearing or forest for its details. Press `I` for faction boards, `H` for
your hand, `L` for history, `D` for the discard pile, and `Q` for active
quests. Escape closes a panel or exits the game.

The original terminal interface is still available with
`bundle exec ruby bin/play cats`.

## Contact Me

Feel free to open an issue!

## License

The gem is available as open source under the terms of the [MIT License](https://opensource.org/licenses/MIT).

## Code of Conduct

Everyone interacting in the root project's codebases, issue trackers, chat rooms and mailing lists is expected to follow the [code of conduct](https://github.com/[USERNAME]/root/blob/master/CODE_OF_CONDUCT.md).
