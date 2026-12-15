#!/usr/bin/env bash
# Instala un reloj automático local en macOS (launchd) como respaldo cada hora.
set -euo pipefail

PROJECT_DIR="/Users/christopherrodriguez/.gemini/antigravity/scratch/yt-shorts-factory"
PLIST_PATH="$HOME/Library/LaunchAgents/com.redaxion.yt-shorts-factory.plist"

cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.redaxion.yt-shorts-factory</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PROJECT_DIR/.venv/bin/python</string>
    <string>$PROJECT_DIR/main.py</string>
    <string>cloud-cycle</string>
    <string>--candidates</string>
    <string>1</string>
    <string>--top</string>
    <string>1</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$PROJECT_DIR</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>STORY_PROVIDER</key>
    <string>gemini</string>
    <key>IMAGE_PROVIDER</key>
    <string>auto</string>
  </dict>
  <key>StartInterval</key>
  <integer>3600</integer>
  <key>RunAtLoad</key>
  <true/>
  <key>StandardOutPath</key>
  <string>$PROJECT_DIR/data/launchd.log</string>
  <key>StandardErrorPath</key>
  <string>$PROJECT_DIR/data/launchd.err.log</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load "$PLIST_PATH"
echo "Reloj automático macOS instalado y activo cada 60 minutos ($PLIST_PATH)."
