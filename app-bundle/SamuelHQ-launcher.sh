#!/bin/bash
# Compatibility entry point for old shortcuts. The native app owns the board.
set -eu
app="$HOME/Applications/Samuel HQ.app"
executable="$app/Contents/MacOS/SamuelHQ"
if [ ! -x "$executable" ] || ! /usr/bin/file -b "$executable" | /usr/bin/grep -q Mach-O; then
  echo "Install the native Samuel HQ.app in ~/Applications to open the room board." >&2
  exit 1
fi
exec /usr/bin/open "$app"
