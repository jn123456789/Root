# frozen_string_literal: true

require 'root_gui/session'

RSpec.describe RootGui::Session do
  describe 'the display bridge' do
    let(:display) { RootGui::Display.new }

    it 'returns the selected index to the rules engine' do
      fiber = Fiber.new do
        display.pick_option(:test_option, %i[first second], player: nil, game: nil, info: {})
      end

      expect(fiber.resume).to eq([:prompt, :test_option, %i[first second], {}, nil])
      expect(fiber.resume(1)).to eq(1)
    end
  end

  it 'starts a real game and accepts a valid choice for every faction' do
    described_class::FACTIONS.each do |faction|
      session = described_class.new(faction)
      100.times do
        break if session.status != :running

        session.advance
      end

      expect(session.status).to eq(:prompt), "#{faction}: #{session.error}"
      expect(session.choose(-1)).to be false
      expect(session.choose(session.options.length)).to be false
      expect(session.choose(0)).to be true
      expect(session.status).to eq(:running)
    end
  end

  it 'rejects unknown factions' do
    expect { described_class.new(:unknown) }.to raise_error(ArgumentError, /Unknown faction/)
  end
end
