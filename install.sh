#!/usr/bin/env bash
# Installs clawd: launcher in ~/.local/bin, desktop entry (rofi, waydeck) and its icon.
# Usage: ./install.sh
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
ICONS="$HOME/.local/share/icons/hicolor"

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
cat > "$HOME/.local/bin/clawd" <<LAUNCH
#!/usr/bin/env bash
# clawd: the app of the waybar mascots
exec python3 "$SRC/clawd.py" "\$@"
LAUNCH
chmod +x "$HOME/.local/bin/clawd"

cat > "$HOME/.local/share/applications/org.archangel.Clawd.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Clawd
GenericName=Claude Mascots
Comment=Watch, command and shape the Claude mascots of the bar
Exec=$HOME/.local/bin/clawd
Icon=org.archangel.Clawd
Terminal=false
Categories=Utility;
StartupWMClass=org.archangel.Clawd
Keywords=claude;mascot;waybar;archangel
ENTRY

# the icon is the idle mascot, scaled with hard edges and centered in a square
python3 - "$ICONS" <<'ICON'
import sys
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

frames = Path.home() / ".config/waybar/icons"
first = (frames / "clawd.frames").read_text().split("idle ", 1)[1].split()[0]
sprite = GdkPixbuf.Pixbuf.new_from_file(str(frames / f"clawd-idle-{first}.png"))
for size in (32, 48, 128, 256):
    scale = max(1, size // max(sprite.get_width(), sprite.get_height()))
    big = sprite.scale_simple(sprite.get_width() * scale, sprite.get_height() * scale,
                              GdkPixbuf.InterpType.NEAREST)
    canvas = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)
    canvas.fill(0)
    big.copy_area(0, 0, big.get_width(), big.get_height(), canvas,
                  (size - big.get_width()) // 2, (size - big.get_height()) // 2)
    out = Path(sys.argv[1]) / f"{size}x{size}/apps"
    out.mkdir(parents=True, exist_ok=True)
    canvas.savev(str(out / "org.archangel.Clawd.png"), "png", [], [])
ICON
# an older icon cache would hide the new icon
[[ ! -f "$ICONS/icon-theme.cache" ]] || gtk-update-icon-cache -f -t "$ICONS" >/dev/null
echo "done: clawd installed"