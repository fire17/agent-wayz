#!/bin/sh
# Lets Codex and Claude Code find Agent Wayz: one link to the command, one to each skill.
# It copies nothing, downloads nothing, changes no settings, and never replaces anything that is not its own. ./install.sh --remove takes the links away again.
here="$(cd "$(dirname "$0")" && pwd -P)"
bin="${XDG_BIN_HOME:-$HOME/.local/bin}"
skills="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"

link() {  # FROM TO
  if [ "$(readlink "$2" 2>/dev/null)" = "$1" ]; then
    [ "$remove" ] && rm "$2" && echo "removed: $2" || echo "ok:      $2"
  elif [ "$remove" ]; then return 0
  elif [ -e "$2" ] || [ -L "$2" ]; then echo "left as it is: $2 is something else"
  else mkdir -p "$(dirname "$2")" && ln -s "$1" "$2" && echo "linked:  $2"
  fi
}

[ "$1" = "--remove" ] && remove=1
link "$here/bin/waze" "$bin/waze"
for s in "$here"/skills/*/; do s="${s%/}"; link "$s" "$skills/$(basename "$s")"; done
link "$here/skills/agent-wayz" "$HOME/.agents/skills/agent-wayz"
[ "$remove" ] && { echo "Your maps are still in ~/.agentwaze."; exit 0; }
echo
"$here/bin/waze" doctor
