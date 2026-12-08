#!/usr/bin/env python3
"""Writes the illustrations and badges of README.md into docs/images/.

Everything is drawn here from plain shapes, the animated mascots included: none of the artwork used
by the bar is copied, since its license does not allow redistribution. Run it again after changing anything below.
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "docs/images"
BG, PANEL, LINE, FG, MUTED = "#101116", "#181a22", "#343746", "#f8f8f2", "#6272a4"
CORAL, CORAL_DIM, CYAN, GREEN, PURPLE = "#ff6e6e", "#7a3d46", "#8be9fd", "#50fa7b", "#bd93f9"
FONT = "JetBrains Mono, ui-monospace, Menlo, Consolas, monospace"

# 5x7 letters of the banner
LETTERS = {
    "c": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "l": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "a": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "w": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "d": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
}


def rect(x, y, w, h, fill, stroke=None):
    border = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{border}/>'


def text(x, y, value, fill=FG, size=14, anchor="start", bold=False):
    weight = ' font-weight="bold"' if bold else ""
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{FONT}" font-size="{size}" '
            f'text-anchor="{anchor}"{weight}>{escape(value)}</text>')


def box(x, y, w, h, title):
    """A btop-like box: the title sits on its top line."""
    return (rect(x, y, w, h, "none", CORAL_DIM) + rect(x + 12, y - 8, 9 * len(title) + 12, 16, BG)
            + text(x + 18, y + 5, title, CORAL, 13, bold=True))


def blink(values, seconds, begin=0):
    """Shows the parent element only in the steps marked 1."""
    shown = ";".join("inline" if v else "none" for v in values)
    return (f'<animate attributeName="display" values="{shown}" dur="{seconds}s" begin="{begin}s" '
            f'calcMode="discrete" repeatCount="indefinite"/>')


def mascot(x, y, unit, mood="idle", travel=0, seconds=8):
    """A mascot on a 12x9 grid with its top left corner at x, y. Moods: walk, work, wait, idle,
    sleep. With "travel" it paces that many pixels to the right and back."""
    def block(column, row, w, h, fill=CORAL):
        return rect(column * unit, row * unit, w * unit, h * unit, fill)

    body = [block(2, 1, 8, 5), block(0, 3, 2, 2)]
    # the right arm goes up to call for attention
    if mood == "wait":
        body.append(f'<g>{block(10, 3, 2, 2)}{blink((1, 0), 0.8)}</g>')
        body.append(f'<g>{block(10, 1, 2, 2)}{blink((0, 1), 0.8)}</g>')
    else:
        body.append(block(10, 3, 2, 2))
    if mood == "sleep":
        body += [block(3, 3, 2, 0.5, BG), block(7, 3, 2, 0.5, BG)]
    else:
        # open, with a short blink
        body.append(f'<g>{block(3.5, 2, 1, 2, BG)}{block(7.5, 2, 1, 2, BG)}'
                    f'{blink((1, 1, 1, 1, 1, 1, 1, 0), 3.2)}</g>')
    columns = (2.5, 4, 7, 8.5)
    if mood == "walk":
        for step, begin in ((0, (1, 0)), (1, (0, 1))):
            legs = "".join(block(c, 6, 1, 3 if i % 2 == step else 2) for i, c in enumerate(columns))
            body.append(f'<g>{legs}{blink(begin, 0.36)}</g>')
    else:
        body += [block(c, 6, 1, 3) for c in columns]
    if mood == "work":
        for i in range(3):
            body.append(f'<g>{block(3.5 + i * 2, -1.5, 1, 1)}'
                        f'{blink([int(n >= i) for n in range(3)], 1.2)}</g>')
    if mood == "sleep":
        for i in range(2):
            body.append(f'<g>{text((10 + i * 2) * unit, (1 - i * 2) * unit, "z", FG, 3 * unit, bold=True)}'
                        f'{blink([int(n >= i) for n in range(3)], 1.8)}</g>')
    move = ""
    if travel:
        move = (f'<animateTransform attributeName="transform" type="translate" additive="sum" '
                f'values="0 0;{travel} 0;0 0" dur="{seconds}s" repeatCount="indefinite"/>')
    return f'<g transform="translate({x} {y})" shape-rendering="crispEdges"><g>{move}{"".join(body)}</g></g>'


def save(name, width, height, parts):
    OUT.mkdir(parents=True, exist_ok=True)
    body = "\n".join("    " + part for part in parts)
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n{body}\n</svg>')


def banner():
    parts = [rect(0, 0, 880, 200, BG)]
    x = 245
    for letter in "clawd":
        for row, line in enumerate(LETTERS[letter]):
            for column, dot in enumerate(line):
                if dot == "#":
                    parts.append(rect(x + column * 12, 38 + row * 12, 11, 11, CORAL))
        x += 80
    parts += [mascot(30, 128, 5, "walk", 90, 7), mascot(752, 128, 5, "sleep"),
              mascot(118, 40, 4, "wait"), mascot(702, 40, 4, "work")]
    parts.append(text(440, 163, "the control room of the mascots in your waybar", MUTED, 18, "middle"))
    save("banner", 880, 200, parts)


def overview():
    parts = [rect(0, 0, 880, 250, BG), rect(20, 24, 840, 40, PANEL, LINE),
             text(40, 49, "1  2  3", MUTED), text(845, 49, "21:00", FG, anchor="end")]
    for x, name in ((200, "left"), (420, "middle"), (640, "right")):
        mood, travel = {"left": ("walk", 60), "middle": ("wait", 0), "right": ("sleep", 0)}[name]
        parts += [mascot(x - 1, 35, 2, mood, travel, 6), text(x + 11, 88, name, MUTED, 12, "middle"),
                  f'<path d="M{x + 11} 100 V150" stroke="{CORAL_DIM}" stroke-width="2" '
                  f'stroke-dasharray="4 4"/>']
    for x, title, line in ((90, "session", "working: run"), (340, "session", "waiting for you"),
                           (590, "session", "idle")):
        parts += [box(x, 162, 200, 60, title), text(x + 100, 198, line, FG, 13, "middle")]
    save("overview", 880, 250, parts)


def window():
    parts = [rect(0, 0, 880, 380, BG, CORAL_DIM), rect(16, 14, 108, 24, CORAL),
             text(70, 31, "¹claudes", BG, anchor="middle", bold=True),
             text(136, 31, "²personalities"), text(282, 31, "³behavior"),
             text(862, 31, "21:00:00", MUTED, anchor="end")]
    for i, (place, state, color) in enumerate((("left", "working", GREEN), ("middle", "idle", MUTED),
                                                ("right", "waiting", CYAN))):
        x = 16 + i * 286
        mood = {"working": "work", "idle": "sleep", "waiting": "wait"}[state]
        parts += [box(x, 62, 276, 160, place), mascot(x + 18, 90, 3, mood),
                  text(x + 70, 102, ("Claudinho", "Claudemir", "Claudete")[i], bold=True),
                  text(x + 70, 122, state, color, 13)]
        for n, height in enumerate((8, 14, 22, 30, 18, 26, 34, 12, 20, 28, 16, 10, 24, 32, 14, 6)):
            h = max(4, (height + i * 11) % 38) if state != "idle" else 4
            parts.append(rect(x + 20 + n * 15, 200 - h, 9, h, CORAL if h > 18 else CORAL_DIM))
    parts.append(box(16, 244, 848, 118, "commands"))
    for i, name in enumerate(("focus terminal", "play", "call home", "throw off", "visit")):
        x = 36 + i * 164
        parts += [rect(x, 270, 150, 30, PANEL, LINE), text(x + 75, 290, name, FG, 13, "middle")]
    parts.append(text(36, 340, "1-3 switch tabs    q quit", MUTED, 13))
    save("window", 880, 380, parts)


def architecture():
    parts = [rect(0, 0, 880, 300, BG)]
    for x, title, lines in ((20, "clawd app", ("clawd.py", "this repository")),
                            (340, "shared files", ("clawd.conf", "clawd-cmd", "clawd-slots",
                                                   "clawd-info/")),
                            (660, "waybar", ("modules/clawd", "scripts/clawd.sh"))):
        parts.append(box(x, 60, 200, 180, title))
        parts += [text(x + 100, 108 + i * 30, line, FG, 14, "middle") for i, line in enumerate(lines)]
    for x, y, label, color in ((226, 120, "writes ›", CORAL), (226, 190, "‹ reads", CYAN),
                               (546, 120, "reads ›", CORAL), (546, 190, "‹ writes", CYAN)):
        parts.append(text(x + 54, y, label, color, 13, "middle"))
    save("architecture", 880, 300, parts)


def badge(name, label, value, color):
    left, right = 7 * len(label) + 14, 7 * len(value) + 14
    save(f"badge-{name}", left + right, 22, [
        rect(0, 0, left, 22, "#24292f"), rect(left, 0, right, 22, color),
        text(left / 2, 15, label, FG, 11, "middle"),
        text(left + right / 2, 15, value, BG, 11, "middle", True)])


banner()
overview()
window()
architecture()
badge("python", "python", "3", CYAN)
badge("gtk", "gtk", "3", GREEN)
badge("platform", "platform", "linux · wayland", PURPLE)
badge("waybar", "waybar", "companion", CORAL)
badge("status", "status", "personal project", "#ffb86c")