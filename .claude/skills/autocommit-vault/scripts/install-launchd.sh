#!/usr/bin/env bash
set -euo pipefail

INTERVAL_SECONDS="${1:-1800}"
VAULT_DIR="/path/to/your-vault"
SCRIPT="$VAULT_DIR/.claude/skills/autocommit-vault/scripts/autocommit-vault.py"
LABEL="com.your-username.second-brain.autocommit-vault"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
OUT_LOG="$HOME/Library/Logs/second-brain-autocommit-vault.out.log"
ERR_LOG="$HOME/Library/Logs/second-brain-autocommit-vault.err.log"

if [[ ! "$INTERVAL_SECONDS" =~ ^[0-9]+$ ]]; then
  echo "Uso: $0 [intervalo_em_segundos]" >&2
  exit 2
fi

if [[ ! -f "$SCRIPT" ]]; then
  echo "Script não encontrado: $SCRIPT" >&2
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$LABEL</string>

  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>$SCRIPT</string>
    <string>--repo</string>
    <string>$VAULT_DIR</string>
    <string>--push</string>
  </array>

  <key>WorkingDirectory</key>
  <string>$VAULT_DIR</string>

  <key>EnvironmentVariables</key>
  <dict>
    <key>HOME</key>
    <string>$HOME</string>
    <key>PATH</key>
    <string>/Users/you/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>GIT_TERMINAL_PROMPT</key>
    <string>0</string>
  </dict>

  <key>StartInterval</key>
  <integer>$INTERVAL_SECONDS</integer>

  <key>RunAtLoad</key>
  <true/>

  <key>StandardOutPath</key>
  <string>$OUT_LOG</string>

  <key>StandardErrorPath</key>
  <string>$ERR_LOG</string>
</dict>
</plist>
PLIST

chmod 644 "$PLIST"

if launchctl list | grep -q "$LABEL"; then
  launchctl unload "$PLIST" || true
fi

launchctl load "$PLIST"

echo "Autocommit instalado: $PLIST"
echo "Intervalo: $INTERVAL_SECONDS segundos"
echo "Logs:"
echo "  $OUT_LOG"
echo "  $ERR_LOG"
