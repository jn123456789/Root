# frozen_string_literal: true

module RootGui
  # Bridges the synchronous rules engine to the window's event loop.
  class Display
    def initialize(player = nil)
      @player = player
    end

    def pick_option(key, options, player:, game:, info:)
      Fiber.yield([:prompt, key, options, info, player])
    end

    def render_game(_game, _player, _clearings)
      Fiber.yield([:render])
    end

    def be_shown_hand(hand)
      Fiber.yield([:hand, hand, @player])
    end
  end

  class ObserverComputer < Root::Players::Computer
    def render_game(*)
      Fiber.yield([:render])
    end
  end

  class Session
    FACTIONS = %i[cats birds mice racoon].freeze

    attr_reader :game, :player, :status, :key, :options, :info, :shown_hand, :error

    def initialize(faction, game: nil)
      humans = faction.is_a?(Array) ? faction : [faction]
      unless humans.uniq == humans && (humans - FACTIONS).empty?
        raise ArgumentError, "Unknown faction or duplicate: #{humans.inspect}"
      end

      @game = game || begin
        players = FACTIONS.map do |symbol|
          type = if humans.include?(symbol)
                   Root::Players::Human
                 elsif humans.empty? && symbol == FACTIONS.first
                   ObserverComputer
                 else
                   Root::Players::Computer
                 end
          type.for(symbol.to_s, symbol)
        end
        Root::Game.new(players: Root::Players::List.new(*players))
      end
      humans.each do |symbol|
        human = @game.players.fetch_player(symbol)
        raise ArgumentError, "No human player for faction: #{symbol}" unless human.is_a?(Root::Players::Human)

        human.display = Display.new(human)
      end
      @player = faction.is_a?(Array) || humans.empty? ? nil : @game.players.fetch_player(humans.first)
      @game.print_display = true
      @status = :running
      @response = nil
      @fiber = Fiber.new do
        @game.setup
        @game.run_game
        [:finished]
      end
    end

    def advance
      return unless status == :running

      event = @fiber.resume(@response)
      @response = nil
      case event.first
      when :prompt
        _, @key, @options, @info, @player = event
        @status = :prompt
      when :hand
        @shown_hand = event[1]
        @player = event[2]
        @status = :hand
      when :finished
        @status = :finished
      when :render
        # Continue on the next frame.
      else
        raise "Unexpected game event: #{event.inspect}"
      end
    rescue StandardError => e
      @error = e
      @status = :error
      warn e.full_message
    end

    def choose(index)
      return false unless status == :prompt && index.is_a?(Integer) &&
                          index >= 0 && index < options.length

      @response = index
      @status = :running
      true
    end

    def dismiss_hand
      return unless status == :hand

      @shown_hand = nil
      @status = :running
    end
  end
end
