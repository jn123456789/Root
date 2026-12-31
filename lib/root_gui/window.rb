# frozen_string_literal: true

module RootGui
  class Window < Gosu::Window
    WIDTH = 1140
    HEIGHT = 720
    PANEL_X = 740
    PANEL_WIDTH = 380
    LIST_TOP = 190
    LIST_BOTTOM = 670
    NODE_WIDTH = 145
    NODE_HEIGHT = 74
    POSITIONS = {
      1 => [30, 95], 5 => [245, 95], 2 => [565, 95],
      9 => [30, 245], 10 => [245, 220], 6 => [565, 245],
      4 => [30, 485], 12 => [245, 355], 11 => [405, 355],
      8 => [185, 515], 7 => [405, 515], 3 => [565, 485]
    }.freeze
    FOREST_POSITIONS = {
      A: [280, 180], B: [100, 195], C: [465, 205], D: [100, 425],
      E: [205, 450], F: [450, 455], G: [635, 430]
    }.freeze
    SUITS = { fox: 0xffc46a49, mouse: 0xffdcb86c, rabbit: 0xffd9cedd,
              forest: 0xff668775 }.freeze
    BACKGROUND = 0xff182821
    TEXT = 0xfff1eee1
    MUTED = 0xffb6c8b7
    GOLD = 0xffedc975

    def initialize(faction)
      super(WIDTH, HEIGHT, false)
      self.caption = "Root - #{faction.capitalize}"
      @session = Session.new(faction)
      @font = Gosu::Font.new(16)
      @small = Gosu::Font.new(13)
      @heading = Gosu::Font.new(23)
      @scroll = 0
      @selected = 0
      @modal = nil
      @modal_scroll = 0
      @rows = []
      @last_options = nil
    end

    def needs_cursor?
      true
    end

    def update
      @session.advance if @session.status == :running
      return if @last_options.equal?(@session.options)

      @last_options = @session.options
      @scroll = 0
      @selected = 0
    end

    def draw
      Gosu.draw_rect(0, 0, WIDTH, HEIGHT, BACKGROUND)
      draw_board
      draw_panel
      draw_modal if @modal || @session.status == :hand
    end

    def button_down(id)
      if @modal || @session.status == :hand
        modal_input(id)
        return
      end

      case id
      when Gosu::KbEscape then close
      when Gosu::KbI then open_modal(:info)
      when Gosu::KbH then open_modal(:hand)
      when Gosu::KbL then open_modal(:history)
      when Gosu::KbD then open_modal(:discard)
      when Gosu::KbQ then open_modal(:quests)
      when Gosu::KbUp then move_selection(-1)
      when Gosu::KbDown then move_selection(1)
      when Gosu::KbReturn, Gosu::KbSpace then select_option(@selected)
      when Gosu::MsWheelUp then scroll_options(-100)
      when Gosu::MsWheelDown then scroll_options(100)
      when Gosu::MsLeft then click
      end
    end

    private

    def draw_board
      text(@heading, 'ROOT  /  THE WOODLANDS', 24, 18, GOLD)
      text(@small, 'Click a clearing or forest for details. Gold borders are choices.', 26, 50, MUTED)
      board = @session.game.board
      board.clearings.each_value do |clearing|
        x, y = POSITIONS.fetch(clearing.priority)
        clearing.adjacents.each do |neighbor|
          next unless clearing.priority < neighbor.priority

          nx, ny = POSITIONS.fetch(neighbor.priority)
          Gosu.draw_line(x + NODE_WIDTH / 2, y + NODE_HEIGHT / 2, 0xff768b70,
                         nx + NODE_WIDTH / 2, ny + NODE_HEIGHT / 2, 0xff768b70, 0)
        end
      end
      board.clearings.each_value { |clearing| draw_clearing(clearing) }
      board.forests.each_value { |forest| draw_forest(forest) }
      text(@small, 'I: faction boards   H: your hand   L: history   D: discard   Q: quests', 24, 676, MUTED)
      text(@small, 'Click a choice, or use Up/Down and Enter. Esc closes the game.', 24, 695, MUTED)
    end

    def draw_clearing(clearing)
      x, y = POSITIONS.fetch(clearing.priority)
      highlighted = @session.status == :prompt && @session.options.include?(clearing)
      color = SUITS.fetch(clearing.suit)
      Gosu.draw_rect(x - 2, y - 2, NODE_WIDTH + 4, NODE_HEIGHT + 4, highlighted ? GOLD : color, 1)
      Gosu.draw_rect(x, y, NODE_WIDTH, NODE_HEIGHT, 0xff263c30, 2)
      text(@font, "#{clearing.priority}  #{clearing.suit.to_s.capitalize}", x + 7, y + 4, color, 3)
      warriors = clearing.meeples.group_by(&:faction).map do |faction, units|
        "#{faction.to_s[0].upcase}:#{units.length}"
      end.join(' ')
      text(@small, warriors.empty? ? 'Warriors: none' : warriors, x + 7, y + 26, TEXT, 3)
      pieces = (clearing.buildings + clearing.tokens).map(&:type).map(&:to_s)
      text(@small, fit(pieces.empty? ? 'No buildings/tokens' : pieces.join(', '), NODE_WIDTH - 12),
           x + 7, y + 46, MUTED, 3)
    end

    def draw_forest(forest)
      x, y = FOREST_POSITIONS.fetch(forest.priority)
      highlighted = @session.status == :prompt && @session.options.include?(forest)
      Gosu.draw_rect(x, y, 42, 28, highlighted ? GOLD : 0xff50725d, 2)
      units = forest.meeples.empty? ? '' : '*'
      text(@font, "#{forest.priority}#{units}", x + 8, y + 4, TEXT, 3)
    end

    def draw_panel
      Gosu.draw_rect(PANEL_X, 0, WIDTH - PANEL_X, HEIGHT, 0xff23342c, 1)
      player = @session.player
      text(@heading, player.faction_symbol.to_s.capitalize, PANEL_X + 18, 19, GOLD, 2)
      text(@small, scoreboard, PANEL_X + 18, 50, MUTED, 2)
      Gosu.draw_line(PANEL_X + 18, 76, MUTED, WIDTH - 20, 76, MUTED, 2)

      case @session.status
      when :prompt then draw_options
      when :finished then draw_status('Game over. Open history with L.')
      when :error then draw_status("Game error: #{@session.error.message}")
      else draw_status('The game is thinking...')
      end
    end

    def scoreboard
      @session.game.players.map do |player|
        "#{player.faction_symbol.to_s[0].upcase}: #{player.victory_points}"
      end.join('    ')
    end

    def draw_status(message)
      wrap(message, PANEL_WIDTH - 32).each_with_index do |line, index|
        text(@font, line, PANEL_X + 18, 100 + index * 21, TEXT, 2)
      end
    end

    def draw_options
      prompt = Root::Display::Messages::LIST.fetch(@session.key).fetch(:prompt) % @session.info.values
      wrap(prompt, PANEL_WIDTH - 36).each_with_index do |line, index|
        text(@font, line, PANEL_X + 18, 90 + index * 20, TEXT, 2)
      end
      text(@small, 'Choose an option (scroll for more)', PANEL_X + 18, 165, MUTED, 2)

      @rows = []
      y = LIST_TOP - @scroll
      Gosu.clip_to(PANEL_X + 12, LIST_TOP, PANEL_WIDTH, LIST_BOTTOM - LIST_TOP) do
        @session.options.each_with_index do |option, index|
          lines = wrap(option_label(option), PANEL_WIDTH - 46)
          height = [lines.length * 19 + 14, 38].max
          color = index == @selected ? 0xff546e50 : 0xff334c3c
          Gosu.draw_rect(PANEL_X + 16, y, PANEL_WIDTH - 16, height - 4, color, 2)
          lines.each_with_index do |line, line_index|
            text(@font, line, PANEL_X + 24, y + 7 + line_index * 19, TEXT, 3)
          end
          @rows << [y, height]
          y += height
        end
      end
      @content_height = y + @scroll - LIST_TOP
      text(@small, 'Mouse wheel: scroll choices', PANEL_X + 18, 687, MUTED, 2)
    end

    def option_label(option)
      if option == :none
        'Cancel / none'
      elsif option.is_a?(Root::Grid::Clearing)
        "#{option.forest? ? 'Forest' : 'Clearing'} #{option.priority} (#{option.suit})"
      elsif option.is_a?(Symbol)
        option.to_s.tr('_', ' ').capitalize
      else
        option.inspect.to_s.gsub(/\s+/, ' ')
      end
    end

    def click
      if mouse_x < PANEL_X
        location = @session.game.board.all_clearings.values.find do |node|
          if node.forest?
            x, y = FOREST_POSITIONS.fetch(node.priority)
            mouse_x.between?(x, x + 42) && mouse_y.between?(y, y + 28)
          else
            x, y = POSITIONS.fetch(node.priority)
            mouse_x.between?(x, x + NODE_WIDTH) && mouse_y.between?(y, y + NODE_HEIGHT)
          end
        end
        if location
          @location = location
          open_modal(:location)
        end
        return
      end
      return unless @session.status == :prompt &&
                    mouse_x >= PANEL_X + 16 && mouse_x < WIDTH - 4 &&
                    mouse_y >= LIST_TOP && mouse_y < LIST_BOTTOM

      index = @rows.index { |y, height| mouse_y >= y && mouse_y < y + height - 4 }
      select_option(index) if index
    end

    def select_option(index)
      @session.choose(index)
    end

    def move_selection(amount)
      return unless @session.status == :prompt

      @selected = [[@selected + amount, 0].max, @session.options.length - 1].min
      row = @rows[@selected]
      return unless row

      scroll_options(row[0] - LIST_TOP) if row[0] < LIST_TOP
      scroll_options(row[0] + row[1] - LIST_BOTTOM) if row[0] + row[1] > LIST_BOTTOM
    end

    def scroll_options(amount)
      maximum = [(@content_height || 0) - (LIST_BOTTOM - LIST_TOP), 0].max
      @scroll = [[@scroll + amount, 0].max, maximum].min
    end

    def open_modal(kind)
      @modal = kind
      @modal_scroll = 0
    end

    def modal_input(id)
      case id
      when Gosu::KbEscape, Gosu::KbReturn, Gosu::KbSpace
        @modal = nil
        @session.dismiss_hand
      when Gosu::KbDown, Gosu::MsWheelDown then @modal_scroll += 3
      when Gosu::KbUp, Gosu::MsWheelUp then @modal_scroll = [@modal_scroll - 3, 0].max
      when Gosu::MsLeft
        if mouse_y > 660
          @modal = nil
          @session.dismiss_hand
        end
      end
    end

    def draw_modal
      Gosu.draw_rect(35, 40, WIDTH - 70, HEIGHT - 80, 0xff101b16, 5)
      title, lines = modal_content
      text(@heading, title, 58, 60, GOLD, 6)
      visible = lines.flat_map { |line| wrap(line.to_s, WIDTH - 140) }
      @modal_scroll = [@modal_scroll, [visible.length - 26, 0].max].min
      Gosu.clip_to(58, 100, WIDTH - 116, 540) do
        visible.drop(@modal_scroll).each_with_index do |line, index|
          text(@font, line, 58, 105 + index * 20, TEXT, 6)
        end
      end
      text(@font, 'Up/Down or mouse wheel: scroll     Enter / Esc / click here: close', 58, 665, MUTED, 6)
    end

    def modal_content
      return ['Revealed hand', hand_lines(@session.shown_hand)] if @session.status == :hand

      case @modal
      when :info then ['Faction boards', faction_lines]
      when :hand then ['Your hand', hand_lines(@session.player.faction.hand)]
      when :discard then ['Discard pile', hand_lines(@session.game.deck.discard)]
      when :quests then ['Active quests', hand_lines(@session.game.active_quests)]
      when :history then ['Game history', history_lines]
      when :location then location_content
      end
    end

    def location_content
      node = @location
      title = "#{node.forest? ? 'Forest' : 'Clearing'} #{node.priority}"
      lines = ["Suit: #{node.suit}", "Paths: #{node.all_adjacents.map(&:priority).join(', ')}"]
      if node.clearing?
        lines << "Available building slots: #{node.available_slots}"
        lines << "Ruled by: #{node.ruled_by || 'none'}"
      end
      [[:warriors, node.meeples], [:buildings, node.buildings], [:tokens, node.tokens]].each do |label, pieces|
        descriptions = pieces.map do |piece|
          faction = piece.respond_to?(:faction) ? piece.faction : nil
          kind = label == :warriors ? 'warrior' : piece.type.to_s
          [faction, kind].compact.join(' ')
        end
        counts = descriptions.tally.map { |description, count| "#{description}: #{count}" }
        lines << "#{label.to_s.capitalize}: #{counts.empty? ? 'none' : counts.join(', ')}"
      end
      [title, lines]
    end

    def hand_lines(hand)
      return ['None'] if hand.empty?

      hand.flat_map do |card|
        next [card.inspect] unless card.respond_to?(:craft)

        craft = card.craft
        details = [card.inspect]
        details << "Craft: #{craft.join(', ')}" unless craft.empty?
        details << "Phase: #{card.phase}" unless card.phase.strip.empty?
        details << card.body unless card.body.strip.empty?
        details << ''
      end
    end

    def faction_lines
      lines = @session.game.players.flat_map do |player|
        info = player.faction.special_info(player == @session.player)
        player_lines = ["#{player.faction_symbol.to_s.upcase} - #{player.victory_points} VP"]
        info.each_value do |table|
          player_lines.concat(table[:title].to_s.split("\n")) if table[:title]
          player_lines << table[:headings].join(' | ') if table[:headings]
          table[:rows].each { |row| player_lines << Array(row).join(' | ') }
        end
        unless player.faction.improvements.empty?
          player_lines << 'Improvements:'
          player.faction.improvements.each { |card| player_lines << card.inspect }
        end
        player_lines << ''
      end
      lines << "Craftable items remaining: #{@session.game.board.items.join(', ')}"
      dominance = @session.game.dominance.map { |suit, value| "#{suit}: #{value[:status]}" }
      lines << "Dominance: #{dominance.join(', ')}"
      lines
    end

    def history_lines
      history = @session.game.history
      return ['No events yet.'] if history.empty?

      history.map do |entry|
        message = Root::Display::Messages::LIST.fetch(entry[:key]).fetch(:history) % entry[:opts].values
        "#{entry[:player]}  #{message}"
      end
    end

    def wrap(value, width)
      value.to_s.split("\n", -1).flat_map do |paragraph|
        words = paragraph.split(' ')
        next [''] if words.empty?

        words.each_with_object(['']) do |word, lines|
          candidate = lines.last.empty? ? word : "#{lines.last} #{word}"
          if @font.text_width(candidate) > width && !lines.last.empty?
            lines << word
          else
            lines[-1] = candidate
          end
        end
      end
    end

    def fit(value, width)
      result = value.dup
      result = result[0...-1] while !result.empty? && @small.text_width(result) > width
      result
    end

    def text(font, value, x, y, color, z = 2)
      font.draw_text(value.to_s, x, y, z, 1, 1, color)
    end
  end
end
