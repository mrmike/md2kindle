#!/usr/bin/env bash
set -euo pipefail

# Install md2kindle skills into local AI agent skill directories via symlinks or copy.
# Usage:
#   ./scripts/install.sh [--copy] [--target all|agents|agy|claude|gemini|cursor|codex] [--no-send]

MODE="symlink"
TARGET="agents"
INCLUDE_SEND=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --copy) MODE="copy"; shift ;;
    --target) TARGET="${2:-agents}"; shift 2 ;;
    --no-send) INCLUDE_SEND=0; shift ;;
    -h|--help)
      echo "Usage: $0 [--copy] [--target agents|agy|claude|gemini|cursor|codex|all] [--no-send]"
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS=("md-to-epub")
if [[ $INCLUDE_SEND -eq 1 ]]; then
  SKILLS+=("send-to-kindle")
fi

install_into() {
  local dest_root="$1"
  mkdir -p "$dest_root"
  for skill in "${SKILLS[@]}"; do
    local src="$REPO_ROOT/skills/$skill"
    local dst="$dest_root/$skill"
    rm -rf "$dst"
    if [[ "$MODE" == "copy" ]]; then
      cp -R "$src" "$dst"
      echo "Copied   $skill -> $dst"
    else
      ln -s "$src" "$dst"
      echo "Linked   $skill -> $dst"
    fi
  done
}

case "$TARGET" in
  agents|codex) install_into "$HOME/.agents/skills" ;;
  agy)          install_into "$HOME/.gemini/config/skills" ;;
  claude)       install_into "$HOME/.claude/skills" ;;
  gemini)       install_into "$HOME/.gemini/skills" ;;
  cursor)       install_into "$HOME/.cursor/skills" ;;
  all)
    install_into "$HOME/.agents/skills"
    install_into "$HOME/.gemini/config/skills"
    install_into "$HOME/.claude/skills"
    install_into "$HOME/.gemini/skills"
    install_into "$HOME/.cursor/skills"
    ;;
  *)
    echo "Unknown target: $TARGET" >&2
    exit 2
    ;;
esac

echo "Done! Installed skills: ${SKILLS[*]}"
