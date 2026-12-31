# frozen_string_literal: true

module RootGui
  # Bridges the synchronous rules engine to the window's event loop.
  class Display
    def pick_option(key, options, player:, game:, info:)
      Fiber.yield([:prompt, key, options, info])
    end

    def render_game(_game, _player, _clearings)
      Fiber.yield([:render])
    end

    def be_shown_hand(hand)
      Fiber.yield([:hand, hand])
    end
  end

  class Session
    FACTIONS = %i[cats birds mice racoon].freeze

    attr_reader :game, :player, :status, :key, :options, :info, :shown_hand, :error

    def initialize(faction, game: nil)
      raise ArgumentError, "Unknown faction: #{faction}" unless FACTIONS.include?(faction)

      @game = game || Root::Game.with_faction_for_play(faction)
      @player = @game.players.fetch_player(faction)
      raise ArgumentError, "No player for faction: #{faction}" unless @player

      @player.display = Display.new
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
        _, @key, @options, @info = event
        @status = :prompt
      when :hand
        @shown_hand = event[1]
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
