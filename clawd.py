#!/usr/bin/env python3
"""clawd — the mascots of the waybar (modules/clawd): watch, command and shape them.

A GTK3 window styled after btop in the mascots' coral: boxes with the title set in their top line,
numbered tabs (keys 1-3, q quits), block meters and a dot graph of what each one has been doing.
Palette and font come from ~/.config/waybar/scripts/menu-ui.py. Pages:

  Claudes        the three places on the bar: what each session is doing, focus its terminal,
                 play an animation, call it home, throw it off the bar, invite a visitor
  Personalities  create, edit and delete them, and choose who takes each place
  Behavior       walking, falling and timing settings, always-on and what gets built

Files shared with the bar (see ~/.config/waybar/docs/02-modulos.md):
  ~/.config/clawd/clawd.conf                 settings and personalities (written here)
  $XDG_RUNTIME_DIR/clawd-cmd                 commands to scripts/clawd.sh (appended here)
  $XDG_RUNTIME_DIR/clawd-slots, clawd-info/  who is where and doing what (read here)
"""

import collections
import configparser
import importlib.util
import json
import os
import subprocess
import time
from pathlib import Path

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

GLib.set_prgname("org.archangel.Clawd")  # window class (app id), before GTK starts

WAYBAR = Path.home() / ".config/waybar"
_spec = importlib.util.spec_from_file_location("menu_ui", WAYBAR / "scripts/menu-ui.py")
ui = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ui)

from gi.repository import Gdk, GdkPixbuf, Gtk, Pango, PangoCairo  # noqa: E402

FONT, FG, BG, LINE, MUTED = ui.FONT, ui.FG, ui.BG, ui.LINE, ui.MUTED
CORAL = "#ff6e6e"  # the mascots' color, as in their tooltip
CORAL_DIM = "#7a3d46"  # low end of the meters and graphs, border of the boxes
CREAM = "#f8f8f2"
HISTORY = 120  # seconds of activity kept for the graphs

RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
CONF = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "clawd/clawd.conf"
STATE = Path.home() / ".local/state/archangel"
ALWAYS_FLAG = STATE / "clawd-always"
CMD_FILE, SLOTS_FILE, INFO_DIR = RUNTIME / "clawd-cmd", RUNTIME / "clawd-slots", RUNTIME / "clawd-info"

SLOTS = 5  # as in modules/clawd/main.c and scripts/clawd.sh
PLACES = ("Left", "Right", "Middle", "Mid left", "Mid right")  # where the home of each slot is
PLAY_S = 10  # how long an animation asked here lasts
VISIT_S = 600
REFRESH_MS = 1000

# key, label, default, min, max, step, shown as (divisor, unit)
SETTINGS = (
    ("Walking", (
        ("speed", "Speed", 45, 10, 150, 5, (1, "px/s")),
        ("walk_min_ms", "Shortest stroll", 3000, 500, 20000, 500, (1000, "s")),
        ("walk_max_ms", "Longest stroll", 9000, 1000, 30000, 500, (1000, "s")),
        ("pause_min_ms", "Shortest pause", 1500, 0, 10000, 500, (1000, "s")),
        ("pause_max_ms", "Longest pause", 4000, 500, 20000, 500, (1000, "s")),
        ("gravity", "Gravity", 600, 100, 2000, 50, (1, "px/s²")),
    )),
    ("Timing", (
        ("done_ms", "Celebration after a task", 5000, 1000, 20000, 500, (1000, "s")),
        ("sleep_ms", "Idle until asleep", 600000, 60000, 3600000, 60000, (60000, "min")),
        ("roam_min_ms", "Shortest roam (always-on)", 5000, 1000, 30000, 1000, (1000, "s")),
        ("roam_max_ms", "Longest roam (always-on)", 12000, 2000, 60000, 1000, (1000, "s")),
        ("favorite_chance", "Favorite gags chosen", 70, 0, 100, 5, (1, "%")),
    )),
)

# what the session runs -> label; the names are also those of the sprites, as in SITE_NAMES of
# modules/clawd/main.c
SITES = {"emulator": "emulator", "server": "server", "container": "containers",
         "build": "build / test", "command": "command"}
SITE_SPRITES = {"emulator": "phone", "server": "rack", "container": "stack", "build": "rocket",
                "command": "terminal"}

# animation -> label; the first group are the gags, which can be favorites
GAGS = {"coffee": "Coffee", "dance": "Dance", "nap": "Nap", "robot": "Robot", "deploy": "Deploy",
        "tokens": "Tokens", "prompt": "Prompt", "hallucinate": "Hallucinate", "context": "Context",
        "buffering": "Buffering", "lookaround": "Look around", "breathe": "Breathe",
        "reading": "Reading", "typing": "Typing", "writing": "Writing"}
MOVES = {"greeting": "Wave", "done": "Celebrate", "waiting": "Ask", "asleep": "Sleep",
         "walking": "Walk"}
ACTIONS = {"actread": "Read", "actwrite": "Write", "actsearch": "Search", "actweb": "Web",
           "actrun": "Run", "acttest": "Test", "actcommit": "Commit", "actplan": "Plan",
           "actagent": "Delegate", "acttool": "Tool", "actcompact": "Compact", "acterror": "Error"}

PERSONAS = {
    "claudinho": {"name": "Claudinho", "mood": "party animal", "pace": "1.35", "walk": "1.2",
                  "pause": "0.5", "favorites": "dance tokens coffee"},
    "claudete": {"name": "Claudete", "mood": "studious", "pace": "0.85", "walk": "1.0",
                 "pause": "1.4", "favorites": "reading writing typing deploy"},
    "claudemir": {"name": "Claudemir", "mood": "sleepy veteran", "pace": "0.65", "walk": "0.7",
                  "pause": "2.0", "favorites": "nap breathe coffee buffering"},
    "claudio": {"name": "Claudio", "mood": "curious", "pace": "1.1", "walk": "1.1",
                "pause": "0.9", "favorites": "lookaround prompt robot"},
    "claudia": {"name": "Claudia", "mood": "perfectionist", "pace": "1.0", "walk": "0.9",
                "pause": "1.1", "favorites": "typing context breathe"},
}

CSS = f"""
window.cl-window {{ background-color: {BG}; }}
.cl-window label {{ font: 10pt "{FONT}"; color: {FG}; }}
.cl-window label.cl-muted {{ color: {MUTED}; }}
.cl-window button {{ background: transparent; border: none; border-radius: 0; box-shadow: none;
    text-shadow: none; padding: 1px 6px; min-height: 0; min-width: 0; outline: none; }}
.cl-window button:hover {{ background: {LINE}; }}
.cl-window button.cl-on {{ background: {CORAL}; }}
.cl-window button.cl-on label {{ color: {BG}; font-weight: bold; }}
.cl-window button.cl-pick {{ border: 1px solid {LINE}; padding: 3px 8px; }}
.cl-window button.cl-picked {{ border-color: {CORAL}; background: {LINE}; }}
.cl-window button:disabled label {{ color: {LINE}; }}
.cl-window entry {{ font: 10pt "{FONT}"; color: {FG}; background: transparent; border: none;
    border-bottom: 1px solid {CORAL_DIM}; border-radius: 0; box-shadow: none; padding: 1px 4px;
    min-height: 0; caret-color: {CORAL}; }}
.cl-window entry:focus {{ border-bottom-color: {CORAL}; box-shadow: none; }}
scrollbar {{ background-color: transparent; border: none; }}
scrollbar slider {{ background-color: {CORAL_DIM}; border: none; border-radius: 0; min-width: 4px; }}
"""


# ---------- files ----------

def write(path, text):
    """Atomic, so the bar never reads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".new")
    temp.write_text(text)
    temp.replace(path)


def read(path):
    try:
        return path.read_text()
    except OSError:
        return ""


class Config:
    def __init__(self):
        self.ini = configparser.ConfigParser(interpolation=None, delimiters=("=",))
        try:
            self.ini.read(CONF)
        except configparser.Error:
            pass  # a broken file is replaced by the defaults on the next save
        for section in ("general", "slots", "sites"):
            if not self.ini.has_section(section):
                self.ini.add_section(section)
        if not self.ids():
            for ident, values in PERSONAS.items():
                self.ini[f"persona:{ident}"] = values
        # a file from before a slot existed gets that slot's own personality
        for slot, default in enumerate(PERSONAS):
            if not self.ini["slots"].get(f"slot{slot}") and default not in self.ids():
                self.ini[f"persona:{default}"] = PERSONAS[default]
        ids = self.ids()
        for slot, default in enumerate(PERSONAS):
            if self.ini["slots"].get(f"slot{slot}") not in ids:
                self.ini["slots"][f"slot{slot}"] = default if default in ids else ids[0]

    def ids(self):
        return [s.split(":", 1)[1] for s in self.ini.sections() if s.startswith("persona:")]

    def persona(self, ident):
        return self.ini[f"persona:{ident}"]

    def slot(self, i):
        return self.ini["slots"][f"slot{i}"]

    def number(self, key, default):
        try:
            return int(float(self.ini["general"].get(key, default)))
        except ValueError:
            return default

    def save(self):
        out = []
        for section in self.ini.sections():
            out.append(f"[{section}]")
            out += [f"{k}={v}" for k, v in self.ini[section].items()]
            out.append("")
        write(CONF, "\n".join(out).rstrip("\n"))

    def create(self, copy_of):
        n = 1
        while f"claude{n}" in self.ids():
            n += 1
        ident = f"claude{n}"
        values = dict(self.persona(copy_of))
        values["name"] = f"Claude {n}"
        self.ini[f"persona:{ident}"] = values
        self.save()
        return ident

    def delete(self, ident):
        self.ini.remove_section(f"persona:{ident}")
        for i in range(SLOTS):
            if self.slot(i) == ident:
                self.ini["slots"][f"slot{i}"] = self.ids()[0]
        self.save()


# ---------- the bar ----------

def send(slot, *words):
    with open(CMD_FILE, "a") as f:
        f.write(" ".join(map(str, (slot, *words))) + "\n")


def slots_now():
    """[(pid, state)] per slot, as scripts/clawd.sh sees them."""
    out = [(0, "hidden")] * SLOTS
    for line in read(SLOTS_FILE).splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].isdigit() and int(parts[0]) < SLOTS:
            out[int(parts[0])] = (int(parts[1]), parts[2])
    return out


def bar_running():
    return subprocess.run(["pgrep", "-f", "scripts/clawd.sh"], capture_output=True).returncode == 0


def focus_terminal(pid):
    """Focuses the window of the terminal (or editor) the session runs in."""
    try:
        clients = json.loads(subprocess.run(["hyprctl", "clients", "-j"], capture_output=True,
                                            text=True, timeout=3).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    windows = {c["pid"]: c["address"] for c in clients}
    while pid > 1:
        if pid in windows:
            subprocess.run(["hyprctl", "dispatch", f'hl.dsp.focus({{ window = "address:{windows[pid]}" }})'],
                           capture_output=True, timeout=3)
            return True
        stat = read(Path(f"/proc/{pid}/stat"))
        if not stat:
            break
        pid = int(stat.rsplit(")", 1)[1].split()[1])
    return False


# ---------- sprites ----------

class Sprites:
    def __init__(self):
        self.frames, self.cache = {}, {}
        for line in read(WAYBAR / "icons/clawd.frames").splitlines():
            parts = line.split()
            if len(parts) == 3:
                self.frames.setdefault(parts[0], []).append((parts[1], int(parts[2])))
        self.frames["roam"] = self.frames.get("walking", [])

    def at(self, state, ms, scale):
        """The image of "state" at "ms" of its loop, None for a hidden or unknown one."""
        steps = self.frames.get(state)
        if not steps:
            return None
        ms %= sum(d for _n, d in steps)
        for number, duration in steps:
            ms -= duration
            if ms < 0:
                break
        name = "walking" if state == "roam" else state
        key = (name, number, scale)
        if key not in self.cache:
            try:
                image = GdkPixbuf.Pixbuf.new_from_file(str(WAYBAR / f"icons/clawd-{name}-{number}.png"))
            except GLib.Error:
                return None
            self.cache[key] = image.scale_simple(image.get_width() * scale, image.get_height() * scale,
                                                 GdkPixbuf.InterpType.NEAREST)
        return self.cache[key]


# ---------- widgets ----------

def label(text="", style=None, wrap=False):
    lbl = Gtk.Label(label=text, xalign=0)
    if style:
        lbl.get_style_context().add_class(style)
    if wrap:
        lbl.set_line_wrap(True)
    return lbl


def esc(text):
    return GLib.markup_escape_text(text)


def button(text, action, on=False):
    """A btop button: bare text with its first letter in coral, reversed when on."""
    b = Gtk.Button()
    b.set_can_focus(False)
    child = Gtk.Label()
    b.add(child)
    b.set_text = lambda t, on=False: child.set_markup(
        esc(t) if on else f"<span foreground='{CORAL}' weight='bold'>{esc(t[:1])}</span>{esc(t[1:])}")
    b.set_text(text, on)
    if on:
        b.get_style_context().add_class("cl-on")
    b.connect("clicked", lambda *_: action())
    return b


def blend(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(ui.rgb(a), ui.rgb(b)))


def draw_text(cr, markup, x, middle):
    """Pango markup left aligned at x, centered on the line "middle"; returns its width."""
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(f"{FONT} 10"))
    layout.set_markup(markup, -1)
    width, height = layout.get_pixel_size()
    cr.move_to(x, middle - height / 2)
    cr.set_source_rgb(*ui.rgb(FG))
    PangoCairo.show_layout(cr, layout)
    return width


class Panel(Gtk.Box):
    """A btop box: a thin square frame with its title set into the top line, "┐¹title┌"."""

    def __init__(self, title, number="", active=False, spacing=6):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.title, self.number, self.active = title, number, active
        self.inner = vbox(spacing)
        self.inner.set_margin_top(20)
        self.inner.set_margin_bottom(10)
        self.inner.set_margin_start(12)
        self.inner.set_margin_end(12)
        self.pack_start(self.inner, True, True, 0)
        self.connect("draw", self.on_draw)

    def add_row(self, widget):
        self.inner.pack_start(widget, False, False, 0)

    def on_draw(self, _w, cr):
        w, h, top = self.get_allocated_width(), self.get_allocated_height(), 9.5
        cr.set_line_width(1)
        cr.set_source_rgb(*ui.rgb(CORAL if self.active else CORAL_DIM))
        cr.rectangle(0.5, top, w - 1, h - top - 0.5)
        cr.stroke()
        markup = f"<span foreground='{CORAL}'>{self.number}</span><b>{esc(self.title)}</b>"
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription(f"{FONT} 10"))
        layout.set_markup(markup, -1)
        width = layout.get_pixel_size()[0]
        cr.set_source_rgb(*ui.rgb(BG))  # the gap in the line
        cr.rectangle(10, 0, width + 8, 20)
        cr.fill()
        cr.set_source_rgb(*ui.rgb(CORAL if self.active else CORAL_DIM))
        for x, inward in ((10.5, -4), (17.5 + width, 4)):
            cr.move_to(x + inward, top)
            cr.line_to(x, top)
            cr.line_to(x, top + 5)
            cr.stroke()
        draw_text(cr, markup, 14, top)
        return False


class Meter(Gtk.DrawingArea):
    """A slider drawn as btop's row of blocks, shading from dim to full coral."""

    BLOCK, GAP = 6, 2

    def __init__(self, value, low, high, step, on_change):
        super().__init__()
        self.value, self.low, self.high, self.step, self.on_change = value, low, high, step, on_change
        self.set_size_request(120, 14)
        self.set_hexpand(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", lambda _w, ev: self.at(ev.x))
        self.connect("motion-notify-event", lambda _w, ev: self.at(ev.x))
        self.connect("button-release-event", lambda *_: self.on_change(self.value, True) or True)
        self.connect("scroll-event", self.on_scroll)

    def set(self, value, final):
        value = max(self.low, min(self.high, self.low + round((value - self.low) / self.step) * self.step))
        self.value = value
        self.queue_draw()
        self.on_change(value, final)

    def at(self, x):
        self.set(self.low + (self.high - self.low) * x / max(1, self.get_allocated_width()), False)
        return True

    def on_scroll(self, _w, ev):
        if ev.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN):
            self.set(self.value + (self.step if ev.direction == Gdk.ScrollDirection.UP else -self.step), True)
            return True
        return False

    def on_draw(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        count = max(1, (w + self.GAP) // (self.BLOCK + self.GAP))
        lit = round(count * (self.value - self.low) / (self.high - self.low))
        for i in range(count):
            cr.set_source_rgb(*(blend(CORAL_DIM, CORAL, i / max(1, count - 1)) if i < lit else ui.rgb(LINE)))
            cr.rectangle(i * (self.BLOCK + self.GAP), (h - 10) // 2, self.BLOCK, 10)
            cr.fill()
        return False


class Graph(Gtk.DrawingArea):
    """What the session of a place has been doing, newest at the right, as btop's dot columns: no
    session, idle (1 dot), waiting for you (2), working (3), working with a tool (4)."""

    DOT, ROWS = 4, 4

    def __init__(self, history):
        super().__init__()
        self.history = history
        self.set_size_request(-1, self.DOT * self.ROWS)
        self.connect("draw", self.on_draw)

    def on_draw(self, _w, cr):
        w = self.get_allocated_width()
        columns = w // self.DOT
        values = list(self.history)[-columns:]
        values = [0] * (columns - len(values)) + values
        for i, level in enumerate(values):
            for row in range(self.ROWS):
                if row < level:
                    cr.set_source_rgb(*blend(CORAL_DIM, CORAL, row / (self.ROWS - 1)))
                elif row == 0:
                    cr.set_source_rgb(*ui.rgb(LINE))
                else:
                    continue
                cr.rectangle(i * self.DOT, (self.ROWS - 1 - row) * self.DOT, 2, 2)
                cr.fill()
        return False


def level_of(pid, state):
    """From the session itself, not from the animation: with always-on an idle one still plays."""
    if not pid:
        return 0
    try:
        status = json.loads(read(Path.home() / f".claude/sessions/{pid}.json")).get("status")
    except ValueError:
        status = None
    if status == "waiting":
        return 2
    if status == "busy":
        return 4 if state.startswith("act") else 3
    return 1


def vbox(spacing=8, margin=0):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
    box.set_border_width(margin)
    return box


def hbox(*widgets, spacing=8):
    box = Gtk.Box(spacing=spacing)
    for w in widgets:
        box.pack_start(w, False, False, 0)
    return box


def flow(widgets, per_line=6):
    grid = Gtk.FlowBox()
    grid.set_selection_mode(Gtk.SelectionMode.NONE)
    grid.set_max_children_per_line(per_line)
    grid.set_min_children_per_line(3)
    grid.set_homogeneous(True)
    grid.set_row_spacing(4)
    grid.set_column_spacing(4)
    for w in widgets:
        grid.add(w)
    return grid


def scrolled(child):
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.add(child)
    return sc


def slider_row(text, value, low, high, step, show, on_final):
    """"label ■■■■□□□ value": on_final runs once the pointer is released."""
    name, out = label(text), label(show(value))
    name.set_size_request(230, -1)
    out.set_size_request(80, -1)
    out.set_xalign(1)

    def changed(v, final):
        out.set_text(show(v))
        if final:
            on_final(v)

    row = Gtk.Box(spacing=12)
    row.pack_start(name, False, False, 0)
    row.pack_start(Meter(value, low, high, step, changed), True, True, 0)
    row.pack_start(out, False, False, 0)
    return row


def check_cell(text, on, on_toggle):
    """"■ text" or "□ text", the whole cell toggles."""
    mark = Gtk.Label(xalign=0)
    state = {"on": on}

    def paint():
        glyph, color = ("■", CORAL) if state["on"] else ("□", MUTED)
        mark.set_markup(f"<span foreground='{color}'>{glyph}</span> {esc(text)}")

    def press(*_):
        state["on"] = not state["on"]
        paint()
        on_toggle(state["on"])
        return True

    paint()
    box = Gtk.EventBox()
    box.add(mark)
    box.connect("button-press-event", press)
    return box


# ---------- window ----------

class App:
    PAGES = (("claudes", "claudes"), ("personas", "personalities"), ("behavior", "behavior"))

    def __init__(self):
        self.config, self.sprites = Config(), Sprites()
        if not CONF.exists():
            self.config.save()
        self.page, self.slot, self.persona = "claudes", 0, self.config.slot(0)
        self.live = []  # (image, state getter, scale) redrawn by animate()
        self.refreshers = []  # run every REFRESH_MS
        self.delete_armed = False
        self.history = [collections.deque(maxlen=HISTORY) for _ in range(SLOTS)]

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        win = self.win = Gtk.Window(title="Clawd")
        win.set_default_size(920, 680)
        win.get_style_context().add_class("cl-window")
        win.connect("destroy", Gtk.main_quit)
        win.connect("key-press-event", self.on_key)

        outer = vbox(6, 8)
        win.add(outer)
        head = Gtk.Box(spacing=4)
        self.tabs = {}
        for number, (ident, title) in zip("¹²³", self.PAGES):
            tab = Gtk.Button()
            tab.set_can_focus(False)
            tab.add(Gtk.Label())
            tab.number, tab.title = number, title
            tab.connect("clicked", lambda _b, i=ident: self.show(i))
            self.tabs[ident] = tab
            head.pack_start(tab, False, False, 0)
        self.clock = label()
        head.pack_end(self.clock, False, False, 4)
        outer.pack_start(head, False, False, 0)
        self.body = vbox(0)
        outer.pack_start(self.body, True, True, 0)

        foot = Gtk.Box(spacing=12)
        self.status = label("", "cl-muted")
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        foot.pack_start(self.status, True, True, 4)
        hints = Gtk.Label()
        hints.set_markup("   ".join(f"<span foreground='{CORAL}'>{k}</span> {v}"
                                    for k, v in (("1-3", "pages"), ("q", "quit"))))
        foot.pack_end(hints, False, False, 4)
        outer.pack_start(foot, False, False, 0)

        self.refresh()
        self.show("claudes")
        if not bar_running():
            self.say("The bar's mascots are not running: commands will not reach them")
        win.show_all()
        GLib.timeout_add(100, self.animate)
        GLib.timeout_add(REFRESH_MS, self.refresh)

    # ----- frame -----

    def say(self, text):
        self.status.set_text(text)

    def show(self, page):
        self.page = page
        for ident, tab in self.tabs.items():
            on = ident == page
            context = tab.get_style_context()
            context.add_class("cl-on") if on else context.remove_class("cl-on")
            color = BG if on else CORAL
            tab.get_child().set_markup(f"<span foreground='{color}'>{tab.number}</span>{tab.title}")
        self.render()

    def render(self):
        """Builds the current page again; the scroll position is kept."""
        old = self.body.get_children()
        position = 0
        if old and getattr(old[0], "page", None) == self.page:
            position = old[0].get_vadjustment().get_value()
        for child in old:
            child.destroy()
        self.live, self.refreshers, self.delete_armed = [], [], False
        content = vbox(4)
        getattr(self, f"page_{self.page}")(content)
        scroll = scrolled(content)
        scroll.page = self.page
        self.body.pack_start(scroll, True, True, 0)
        self.body.show_all()
        for refresher in self.refreshers:
            refresher()
        self.animate()
        if position:
            GLib.idle_add(scroll.get_vadjustment().set_value, position)

    def animate(self):
        ms = int(time.monotonic() * 1000)
        for image, state, scale in self.live:
            pixbuf = self.sprites.at(state(), ms, scale)
            if pixbuf is None:
                pixbuf = self.sprites.at("asleep", 0, scale)
                image.set_opacity(0.25)  # nobody there
            else:
                image.set_opacity(1)
            if pixbuf is not None:
                image.set_from_pixbuf(pixbuf)
        return True

    def refresh(self):
        for history, (pid, state) in zip(self.history, slots_now()):
            history.append(level_of(pid, state))
        self.clock.set_markup(f"<b>{time.strftime('%H:%M:%S')}</b>")
        for refresher in self.refreshers:
            refresher()
        return True

    def sprite(self, state, scale):
        image = Gtk.Image()
        image.set_size_request(40 * scale, 24 * scale)
        self.live.append((image, state, scale))
        return image

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.win.destroy()
            return True
        if isinstance(self.win.get_focus(), Gtk.Entry) or ev.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        key = chr(Gdk.keyval_to_unicode(ev.keyval) or 0)
        if key == "q":
            self.win.destroy()
        elif key in ("1", "2", "3"):
            self.show(self.PAGES[int(key) - 1][0])
        else:
            return False
        return True

    # ----- Claudes: live commands and sessions -----

    def page_claudes(self, box):
        tiles = Gtk.Box(spacing=6, homogeneous=True)
        graphs = []
        for slot in (0, 3, 2, 4, 1):  # as they stand on the bar
            name = self.config.persona(self.config.slot(slot)).get("name", "?")
            tile = Panel(PLACES[slot].lower(), active=slot == self.slot, spacing=4)
            tile.add_row(self.sprite(lambda s=slot: slots_now()[s][1], 3))
            pick = button(name, lambda s=slot: self.pick_slot(s), on=slot == self.slot)
            pick.set_halign(Gtk.Align.CENTER)
            tile.add_row(pick)
            graph = Graph(self.history[slot])
            graphs.append(graph)
            tile.add_row(graph)
            tiles.pack_start(tile, True, True, 0)
        box.pack_start(tiles, False, False, 0)

        slot = self.slot
        session = Panel("session")
        info = label("", wrap=True)
        info.set_selectable(True)
        session.add_row(info)
        focus = button("focus terminal", lambda: self.focus(slot))
        visit = button("invite visitor", lambda: self.command(slot, "Visitor on the way", "visit", VISIT_S))
        dismiss = button("stop / dismiss", lambda: self.command(slot, "Back to normal", "dismiss"))
        home = button("call home", lambda: self.command(slot, "Going home", "home"))
        fall = button("throw off the bar", lambda: self.command(slot, "Wheee", "fall"))
        session.add_row(hbox(focus, home, fall, visit, dismiss, spacing=4))
        box.pack_start(session, False, False, 0)

        for title, group in (("play", GAGS), ("move", MOVES), ("work", ACTIONS)):
            panel = Panel(title)
            panel.add_row(flow([button(text.lower(), lambda a=anim, t=text: self.command(
                slot, f"{t} for {PLAY_S} s", "play", a, PLAY_S)) for anim, text in group.items()]))
            box.pack_start(panel, False, False, 0)

        def update():
            pid, state = slots_now()[slot]
            focus.set_sensitive(bool(pid))
            visit.set_sensitive(not pid)
            home.set_sensitive(state != "hidden")
            fall.set_sensitive(state != "hidden")
            if pid:
                lines = read(INFO_DIR / str(pid)).strip().splitlines() or ["Claude Code"]
                lines = [f"Session: {lines[0]}"] + lines[1:]
            else:
                lines = ["Session: none"]
            doing = ACTIONS.get(state) or GAGS.get(state) or MOVES.get(state) or state
            lines.append(f"On the bar: {doing.lower()}")
            rows = []
            for line in lines:
                key, _sep, value = line.partition(": ")
                rows.append(f"<span foreground='{CORAL}'>{esc(key.lower()):<12}</span>{esc(value)}")
            info.set_markup("\n".join(rows))
            for graph in graphs:
                graph.queue_draw()

        self.refreshers.append(update)

    def pick_slot(self, slot):
        self.slot = slot
        self.render()

    def command(self, slot, done, *words):
        send(slot, *words)
        self.say(done)

    def focus(self, slot):
        pid = slots_now()[slot][0]
        self.say("Focused its terminal" if pid and focus_terminal(pid) else "No window found for that session")

    # ----- Personalities -----

    def page_personas(self, box):
        ids = self.config.ids()
        if self.persona not in ids:
            self.persona = ids[0]
        ident = self.persona
        persona = self.config.persona(ident)

        roster = Panel("personalities")
        roster.add_row(flow([button(self.config.persona(i).get("name", i), lambda i=i: self.edit(i),
                                    on=i == ident) for i in ids]
                            + [button("+ new", self.new_persona)], per_line=5))
        box.pack_start(roster, False, False, 0)
        identity = Panel("identity", active=True)
        box.pack_start(identity, False, False, 0)

        for key, title, limit in (("name", "name", 24), ("mood", "mood", 40)):
            entry = Gtk.Entry(text=persona.get(key, ""))
            entry.set_max_length(limit)
            name = label(title)
            name.set_size_request(230, -1)
            row = Gtk.Box(spacing=12)
            row.pack_start(name, False, False, 0)
            row.pack_start(entry, True, True, 0)
            identity.add_row(row)

            def commit(e, *_args, key=key):
                value = " ".join(e.get_text().split())
                if value and value != self.config.persona(ident).get(key):
                    self.config.persona(ident)[key] = value
                    self.config.save()
                    self.say("Saved")
                    if key == "name":
                        GLib.idle_add(self.render)
                return False

            entry.connect("activate", commit)
            entry.connect("focus-out-event", commit)

        for key, title, low, high in (("pace", "walking pace", 20, 300), ("walk", "stroll length", 20, 400),
                                      ("pause", "pause length", 10, 400)):
            try:
                value = round(float(persona.get(key, "1")) * 100)
            except ValueError:
                value = 100

            def store(v, key=key):
                persona[key] = f"{v / 100:.2f}"
                self.config.save()
                self.say("Saved")

            identity.add_row(slider_row(title, value, low, high, 5, lambda v: f"{v}%", store))

        gags = Panel("favorite gags (with always-on)")
        favorites = persona.get("favorites", "").split()
        checks = []
        for anim, text in GAGS.items():
            def toggle(on, anim=anim):
                chosen = [a for a in persona.get("favorites", "").split() if a != anim]
                if on:
                    chosen.append(anim)
                    for i in range(SLOTS):
                        if self.config.slot(i) == ident:
                            send(i, "play", anim, 3)
                persona["favorites"] = " ".join(chosen)
                self.config.save()
                self.say("Saved")

            checks.append(check_cell(text.lower(), anim in favorites, toggle))
        gags.add_row(flow(checks, per_line=4))
        box.pack_start(gags, False, False, 0)

        place = Panel("place on the bar")
        row = hbox(*[button(PLACES[i].lower(), lambda i=i: self.assign(i, ident),
                            on=self.config.slot(i) == ident) for i in (0, 2, 1)], spacing=4)
        delete = button("delete personality", lambda: self.delete(delete, ident))
        delete.set_sensitive(len(ids) > 1)
        row.pack_end(delete, False, False, 0)
        place.add_row(row)
        box.pack_start(place, False, False, 0)

    def edit(self, ident):
        self.persona = ident
        self.render()

    def new_persona(self):
        self.persona = self.config.create(self.persona)
        self.say("Created as a copy of the one selected")
        self.render()

    def assign(self, slot, ident):
        self.config.ini["slots"][f"slot{slot}"] = ident
        self.config.save()
        self.say(f"Now on the {PLACES[slot].lower()}")
        self.render()

    def delete(self, widget, ident):
        if not self.delete_armed:  # two clicks, as in the waydeck
            self.delete_armed = True
            widget.set_text("click again to delete", True)
            widget.get_style_context().add_class("cl-on")
            return
        self.config.delete(ident)
        self.say("Deleted")
        self.render()

    # ----- Behavior -----

    def page_behavior(self, box):
        def always(on):
            if on:
                STATE.mkdir(parents=True, exist_ok=True)
                ALWAYS_FLAG.touch()
            else:
                ALWAYS_FLAG.unlink(missing_ok=True)

        general = Panel("general")
        general.add_row(check_cell("always-on claudes", ALWAYS_FLAG.exists(), always))
        box.pack_start(general, False, False, 0)
        for title, settings in SETTINGS:
            panel = Panel(title.lower())
            for key, text, default, low, high, step, (divisor, unit) in settings:
                def store(v, key=key):
                    self.config.ini["general"][key] = str(v)
                    self.config.save()
                    self.say("Saved")

                panel.add_row(slider_row(text.lower(), self.config.number(key, default), low, high, step,
                                         lambda v, d=divisor, u=unit: f"{v / d:g} {u}", store))
            box.pack_start(panel, False, False, 0)
        box.pack_start(self.building_panel(), False, False, 0)
        reset = button("restore defaults", self.restore)
        reset.set_halign(Gtk.Align.START)
        general.add_row(reset)

    def building_panel(self):
        def toggle(on):
            self.config.ini["general"]["build"] = str(int(on))
            self.config.save()
            self.say("Saved")

        panel = Panel("building")
        panel.add_row(check_cell("claudes build what their sessions run",
                                 self.config.number("build", 1) != 0, toggle))
        for kind, text in SITES.items():
            chosen = self.config.ini["sites"].get(kind)
            if chosen not in SITES:
                chosen = kind
            name = label(text)
            name.set_size_request(230, -1)
            choices = [self.site_button(kind, sprite, sprite == chosen) for sprite in SITES]
            panel.add_row(hbox(name, *choices, spacing=4))
        return panel

    def site_button(self, kind, sprite, picked):
        pick = Gtk.Button()
        pick.set_can_focus(False)
        pick.set_tooltip_text(SITE_SPRITES[sprite])
        try:
            image = GdkPixbuf.Pixbuf.new_from_file(str(WAYBAR / f"icons/clawd-site{sprite}-0.png"))
            pick.add(Gtk.Image.new_from_pixbuf(image.scale_simple(
                image.get_width() * 2, image.get_height() * 2, GdkPixbuf.InterpType.NEAREST)))
        except GLib.Error:
            pick.add(Gtk.Label(label=SITE_SPRITES[sprite]))
        context = pick.get_style_context()
        context.add_class("cl-pick")
        if picked:
            context.add_class("cl-picked")

        def choose(*_):
            self.config.ini["sites"][kind] = sprite
            self.config.save()
            self.say("Saved")
            self.render()

        pick.connect("clicked", choose)
        return pick

    def restore(self):
        for section in ("general", "sites"):
            self.config.ini.remove_section(section)
            self.config.ini.add_section(section)
        self.config.save()
        self.say("Defaults restored; personalities were not touched")
        self.render()


def main():
    App()
    Gtk.main()


if __name__ == "__main__":
    main()