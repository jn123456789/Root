# frozen_string_literal: true

# Our big boi Root module.
# Nothing really goes in here, I guess eventually a game.start will.
module Root
end

Gem
  .find_files('root/**/*.rb')
  .reject { |file| file.include?('/spec/') }
  .sort # Ruby 2.7 doesn't sort globs, and base classes must load first
  .each { |file| require file }
