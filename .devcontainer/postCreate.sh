#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/workspaces/ubuntu"
VENV_PATH="$PROJECT_ROOT/.venv"
BASHRC_PATH="$HOME/.bashrc"
ACTIVATE_LINE='if [ -f /workspaces/ubuntu/.venv/bin/activate ]; then source /workspaces/ubuntu/.venv/bin/activate; fi'

cd "$PROJECT_ROOT"

if [ ! -d "$VENV_PATH" ]; then
  python3 -m venv "$VENV_PATH"
fi

source "$VENV_PATH/bin/activate"
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

if [ -f "$BASHRC_PATH" ] && ! grep -Fq "$ACTIVATE_LINE" "$BASHRC_PATH"; then
  {
    echo
    echo "# Auto-activate project virtualenv"
    echo "$ACTIVATE_LINE"
  } >> "$BASHRC_PATH"
fi
