#!/bin/bash
# PhantomEar — Desktop Integration Installer
# Installs icon, desktop file, and sets up venv for Bazzite/Fedora/GNOME
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_ID="phantomear"

echo "🔧 Installing PhantomEar desktop integration..."

# 1. Install icon (SVG → hicolor theme)
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
mkdir -p "$ICON_DIR"
cp "$APP_DIR/icon.svg" "$ICON_DIR/${APP_ID}.svg"
echo "  ✅ Icon installed"

# 2. Install .desktop file with correct Exec path
DESKTOP_DIR="$HOME/.local/share/applications"
mkdir -p "$DESKTOP_DIR"
DESKTOP_FILE="$DESKTOP_DIR/${APP_ID}.desktop"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Name=PhantomEar
Name[ar]=فانتوم إير
GenericName=Stealth Meeting AI
GenericName[ar]=مساعد الاجتماعات الشبح
Comment=Real-time AI-powered stealth meeting assistant
Comment[ar]=مساعد اجتماعات ذكي يعمل في الوقت الفعلي
Exec=${APP_DIR}/run.sh
Icon=${APP_ID}
Type=Application
Terminal=false
Categories=AudioVideo;Audio;Utility;
StartupNotify=false
StartupWMClass=system_widget
Keywords=meeting;AI;transcribe;stealth;phantom;مقابلة;مساعد;
EOF
chmod +x "$DESKTOP_FILE"
echo "  ✅ Desktop file installed"

# 3. Remove old meeting-assistant desktop file if it exists
OLD_DESKTOP="$DESKTOP_DIR/meeting-assistant.desktop"
if [ -f "$OLD_DESKTOP" ]; then
    rm "$OLD_DESKTOP"
    echo "  🗑  Removed old meeting-assistant.desktop"
fi

# 4. Set up venv if not already present
if [ ! -f "$APP_DIR/venv/bin/activate" ]; then
    echo "  📦 Creating Python virtual environment..."
    python3 -m venv "$APP_DIR/venv"
    source "$APP_DIR/venv/bin/activate"
    pip install --quiet -r "$APP_DIR/requirements.txt"
    echo "  ✅ Dependencies installed"
else
    echo "  ✅ Venv already exists"
fi

# 5. Ensure run.sh is executable
chmod +x "$APP_DIR/run.sh"

# 6. Update icon cache
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo ""
echo "✅ PhantomEar installed successfully!"
echo "   You can now launch it from the GNOME app grid or run: $APP_DIR/run.sh"
