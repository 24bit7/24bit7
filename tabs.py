"""
24bit7 - tabs the app draws itself.

Windows draws ttk.Notebook tabs in its own flat style and ignores the colours an
app asks for. TabbedPane is a small stand-in that draws the tabs from plain
frames and labels, so every colour and line is under our control and looks the
same on any PC.

All the colours live in PALETTE below, in one place, so a second palette (a dark
mode, say) can be added later without hunting through the rest of the code.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from i18n import t, N_

PALETTE = {
    "tab_selected_bg": None,        # the selected tab takes the window's own colour (None)...
    "tab_selected_fg": "#1f4e9c",   # ...with logo-blue text
    "tab_bg":          "#c4c4c4",   # unselected tabs: mid grey
    "tab_fg":          "#1f4e9c",   # ...also with logo-blue text
    "line":            "#7d7d7d",   # tab outlines, the line under the tabs, the box round a panel
    "brand_blue":      "#1f4e9c",
    "brand_orange":    "#f28c28",
    "button_bg":       "#ffffff",   # Play buttons: white...
    "button_fg":       "#1f4e9c",   # ...logo-blue text...
    "button_outline":  "#c8c8c8",   # ...thin grey outline...
    "button_accent":   "#f28c28",   # ...orange bar along the bottom
    "button_hover":    "#fdf1e5",   # pale orange under the pointer
    "button_press":    "#f9dcbf",   # deeper orange while pressed
    "button_off_fg":   "#9a9a9a",   # greyed-out text (the bar goes to the outline grey)
    "button_quiet_bg": None,        # the quieter button (Show Credits): window colour (None)
}


# Colours the rest of the app uses. Light keeps Windows' own colours (None).
PALETTE.update({
    "window_bg":      None,
    "text":           None,
    "field_bg":       None,
    "text_secondary": "#555555",   # labels such as Zone and Output, the artist/album line
    "text_muted":     "#666666",   # the subtitle and hints
    "text_faint":     "#999999",   # placeholders such as "Thinking..."
    "link":           "#1f4e9c",   # Buy me a coffee
    "section_fg":     "#1f4e8c",   # Settings section titles
    "section_edge":   "#aab4c3",   # the thin line round each Settings section
    "help_fg":        "#666666",   # Settings help text
    "help_mark_bg":   "#8a97aa",   # the ? marks
    "help_mark_fg":   "#ffffff",
    "tooltip_bg":     "#ffffe0",   # the popup a ? shows
    "tooltip_fg":     "#000000",
    "ai_purple":      "#b000b0",   # magenta: anything that uses AI credits
    "amber":          "#b36b00",   # a warning that's still safe: the Now Playing row's Stop (9 Nov 2026)
    "red":            "#c62828",   # a step that can't be undone: Clear Playing Now
    "go":             "#2e7d32",   # the Search tab's Go, once artists are stacked (23 Nov 2026)
})
LIGHT = dict(PALETTE)
LIGHT.update({   # the redesign: a blue strip, #BFC3C9 header bars and inactive tabs, blue ticks
    "tab_selected_fg": "#1f4e8c", "tab_bg": "#bfc3c9", "tab_fg": "#1f4e8c", "line": "#c9ccd1",
    "window_bg": "#f3f4f6", "text": "#1a1a1a", "field_bg": "#ffffff",
    "text_secondary": "#4a4d52", "text_muted": "#5f6368", "text_faint": "#8a8f96",
    "section_fg": "#1f4e8c", "section_edge": "#c9ccd1", "help_mark_bg": "#1f4e8c", "help_mark_fg": "#ffffff",
    "strip_bg": "#1f4e8c", "strip_fg": "#ffffff", "head_bg": "#bfc3c9", "head_fg": "#1f4e8c",
    "tick_fill": "#1f4e8c", "tick_mark": "#ffffff", "tick_edge": "#6f737a", "tick_inside": "#ffffff",
    "field_fg": "#1a1a1a", "field_edge": "#9aa0a6", "select_bg": "#cfe0f5",
})
DARK = {
    "tab_selected_bg": None,
    "tab_selected_fg": None,
    "tab_bg":          "#000000",   # inactive tabs: absolute black
    "tab_fg":          None,
    "line":            "#2a2c30",   # borders take the buttons' grey
    "brand_blue":      None,   # the accent: set_accent fills this and the other ACCENT_KEYS
    "brand_orange":    "#f28c28",
    "button_bg":       "#2a2c30",
    "button_fg":       None,
    "button_outline":  "#2a2c30",
    "button_accent":   "#f28c28",
    "button_hover":    "#3a2f24",
    "button_press":    "#4a3a28",
    "button_off_fg":   "#6f737a",
    "button_quiet_bg": None,
    "window_bg":       "#1f2023",
    "text":            "#e3e3e3",
    "field_bg":        "#2a2c30",
    "text_secondary":  "#b8bcc2",
    "text_muted":      "#9aa0a6",
    "text_faint":      "#7d8288",
    "link":            None,
    "section_fg":      None,
    "section_edge":    "#2a2c30",
    "help_fg":         "#9aa0a6",
    "help_mark_bg":    "#000000",
    "help_mark_fg":    None,
    "tooltip_bg":      "#000000",
    "tooltip_fg":      None,
    "ai_purple":       "#ff33ff",   # bright magenta, so it reads on charcoal
    "amber":           "#ffb000",   # the console's note amber: the Now Playing row's Stop
    "red":             "#ff6b6b",   # the console's problem red: Clear Playing Now
    "go":              "#4cd964",   # the Search tab's Go
    # the redesign: a black strip, black header bars, green ticks, dark grey fields
    "strip_bg":        "#000000",
    "strip_fg":        None,
    "head_bg":         "#000000",
    "head_fg":         None,
    "tick_fill":       None,
    "tick_mark":       "#000000",
    "tick_edge":       "#9aa0a6",
    "tick_inside":     "#000000",
    "field_fg":        "#e3e3e3",
    "field_edge":      "#3a3d42",
    "select_bg":       "#3a3d42",
}
THEME = "light"
PALETTE["logo_bit"] = LIGHT["logo_bit"] = DARK["logo_bit"] = LIGHT["brand_orange"]   # the logo's "bit"; dark pairs it with the accent

# The accent (Settings > Other > Accent Colour): every green in the dark theme, and the console's
# green in both. The default was softened on 28 Oct 2026, as full-strength green glared on laptop screens.
DEFAULT_ACCENT = "#7bd88f"
ACCENT = DEFAULT_ACCENT
ACCENT_KEYS = ("tab_selected_fg", "tab_fg", "brand_blue", "button_fg", "link", "section_fg", "help_mark_fg",
               "tooltip_fg", "strip_fg", "head_fg", "tick_fill")
AI_HUE = 300          # magenta, kept for anything that uses AI credits
AI_HUE_GAP = 35       # an accent within this many degrees of it is moved to the edge
MIN_CONTRAST = 4.5    # against the buttons' grey, so accent text on a button reads


def _hex_rgb(colour):
    colour = colour.strip().lstrip("#")
    if len(colour) == 3:
        colour = "".join(c * 2 for c in colour)
    return tuple(int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(round(max(0.0, min(1.0, v)) * 255) for v in rgb)


def valid_colour(colour):
    """True for a #rrggbb (or #rgb) colour."""
    try:
        return isinstance(colour, str) and len(colour.strip().lstrip("#")) in (3, 6) and bool(_hex_rgb(colour))
    except ValueError:
        return False


def contrast(a, b):
    """The WCAG contrast ratio between two colours, 1 to 21."""
    def lum(colour):
        return sum(w * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
                   for w, v in zip((0.2126, 0.7152, 0.0722), _hex_rgb(colour)))
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def shade(colour, amount):
    """colour taken towards black: amount 1 keeps it, 0 is black."""
    return _rgb_hex(v * amount for v in _hex_rgb(colour))


def tint(colour, amount):
    """colour taken towards white: amount 0 keeps it, 1 is white."""
    return _rgb_hex(v + (1 - v) * amount for v in _hex_rgb(colour))


def stripe_colour(bg=None):
    """
    Every other row of a table (Ben, 11 Nov 2026): a shade off the page, lighter on a dark theme and darker on
    a light one, so a row is easy to follow across without lines between them.
    """
    bg = bg or PALETTE["window_bg"]
    r, g, b = _hex_rgb(bg)
    if 0.299 * r + 0.587 * g + 0.114 * b < 0.5:
        return tint(bg, 0.07)
    return shade(bg, 0.95)


def _hue_gap(h, centre):
    return abs((h - centre + 180) % 360 - 180)


def tidy_accent(colour):
    """
    The colour as it will be used: moved off magenta (which marks anything that uses AI
    credits) and lightened until it reads on the dark theme's buttons. A blank or broken
    value gives the default.
    """
    import colorsys
    if not valid_colour(colour):
        return DEFAULT_ACCENT
    h, l, s = colorsys.rgb_to_hls(*_hex_rgb(colour))
    hue = h * 360
    if s > 0.25 and _hue_gap(hue, AI_HUE) < AI_HUE_GAP:
        hue = AI_HUE + (AI_HUE_GAP if (hue - AI_HUE + 180) % 360 - 180 >= 0 else -AI_HUE_GAP)
    out = _rgb_hex(colorsys.hls_to_rgb(hue % 360 / 360, l, s))
    while contrast(out, DARK["button_bg"]) < MIN_CONTRAST and l < 1:
        l = min(1.0, l + 0.02)
        out = _rgb_hex(colorsys.hls_to_rgb(hue % 360 / 360, l, s))
    return out


def accent_change(picked, used):
    """Why tidy_accent changed a colour: "magenta" (moved off it), "lighter", or None if it didn't."""
    import colorsys
    if not valid_colour(picked) or _rgb_hex(_hex_rgb(picked)) == used:
        return None
    before = colorsys.rgb_to_hls(*_hex_rgb(picked))[0] * 360
    after = colorsys.rgb_to_hls(*_hex_rgb(used))[0] * 360
    return "magenta" if _hue_gap(before, after) > 2 else "lighter"


def logo_partner(accent):
    """
    The logo's "bit" beside an accent: the opposite hue, or the brand orange when the
    opposite would be magenta (the AI colour) or the accent is close to grey.
    """
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*_hex_rgb(accent))
    opposite = (h * 360 + 180) % 360
    if s < 0.2 or _hue_gap(opposite, AI_HUE) < 45:
        return LIGHT["brand_orange"]
    return tidy_accent(_rgb_hex(colorsys.hls_to_rgb(opposite / 360, l, s)))


# Seed on Playing Now has a colour of its own: teal, or a leaf green when the dark theme's accent is
# itself near teal, so the signal always reads against the accent (Ben, 2 Nov 2026). The light theme's
# colours are fixed (its blue is twenty degrees off teal and has always read fine), so it stays teal.
# Review Mode's orange is not covered: an orange accent is on the list.
SEED_TEAL = {"light": "#0e7490", "dark": "#22d3ee"}
SEED_GREEN = {"light": "#2f855a", "dark": "#4ade80"}
SEED_GAP = 15   # an accent within this many degrees of teal's hue is "near teal"


def _hue(colour):
    import colorsys
    h, _l, s = colorsys.rgb_to_hls(*_hex_rgb(colour))
    return h * 360, s


def seed_colour(theme, accent=None):
    """The Seed colour for a theme: teal, or leaf green on the dark theme when its accent (ACCENT if none) is near teal."""
    if theme != "dark":
        return SEED_TEAL["light"]
    accent_hue, s = _hue(tidy_accent(accent) if accent else ACCENT)
    near_teal = s >= 0.2 and _hue_gap(accent_hue, _hue(SEED_TEAL["dark"])[0]) <= SEED_GAP
    return SEED_GREEN["dark"] if near_teal else SEED_TEAL["dark"]


def chosen_row_colours(theme=None):
    """(fill, text) for the chosen row in Discover's tables: the dark theme's accent with black text, the light
    theme's logo blue with white (Ben, 13 Nov 2026). theme: "dark" or "light", else the one in use."""
    dark = (theme or THEME) == "dark"
    return (DARK if dark else LIGHT)["button_fg"], ("#000000" if dark else "#ffffff")


def set_accent(colour):
    """Sets the accent everywhere it's used. Call before apply_theme."""
    global ACCENT, MATRIX_FG, MATRIX_HI
    ACCENT = MATRIX_FG = tidy_accent(colour)
    MATRIX_HI = shade(ACCENT, 0.3)
    for key in ACCENT_KEYS:
        DARK[key] = ACCENT
    DARK["logo_bit"] = logo_partner(ACCENT)
    return ACCENT


set_accent(DEFAULT_ACCENT)


def _button_enter(event):
    """Old-style buttons light up under the pointer, like the newer ones."""
    w = event.widget
    try:
        if str(w.cget("state")) != "disabled" and getattr(w, "_rest_bg", None) is None:
            w._rest_bg = w.cget("background")
            w.configure(background=PALETTE["button_hover"])
    except (tk.TclError, AttributeError):
        pass


def _button_leave(event):
    w = event.widget
    rest = getattr(w, "_rest_bg", None)
    if rest is None:
        return
    w._rest_bg = None
    try:
        w.configure(background=rest)
    except tk.TclError:
        pass


def flat_classic_widgets(root):
    """
    Old-style Tk text boxes, number boxes, lists and buttons: a thin flat edge instead of
    3D shading, set once here so every one gets it, including any added later. Widgets
    that set their own relief or border keep it.
    """
    edge, faint = PALETTE["field_edge"], PALETTE["text_faint"]
    for cls in ("Entry", "Spinbox", "Listbox"):
        for key, value in (("relief", "flat"), ("highlightThickness", 1),
                           ("highlightBackground", edge), ("highlightColor", faint)):
            root.option_add(f"*{cls}.{key}", value)
    for key in ("buttonUpRelief", "buttonDownRelief"):
        root.option_add(f"*Spinbox.{key}", "flat")
    for key, value in (("relief", "flat"), ("highlightThickness", 1),
                       ("highlightBackground", edge), ("highlightColor", edge),
                       ("activeBackground", PALETTE["button_hover"])):
        root.option_add(f"*Button.{key}", value)
    root.bind_class("Button", "<Enter>", _button_enter, add="+")
    root.bind_class("Button", "<Leave>", _button_leave, add="+")


def apply_theme(root, name, accent=None):
    """
    Picks the palette for "light" or "dark", with the accent colour (blank for the
    default). Call straight after tk.Tk(), before
    any widgets are made. Sets default colours for every plain Tk widget and styles
    the ttk widgets for the theme; dark also darkens the Windows title bar.
    """
    global THEME
    THEME = "dark" if str(name).strip().lower() == "dark" else "light"
    set_accent(accent)
    PALETTE.clear()
    PALETTE.update(DARK if THEME == "dark" else LIGHT)
    bg, fg, field = PALETTE["window_bg"], PALETTE["text"], PALETTE["field_bg"]
    field_fg = PALETTE["field_fg"]
    root.configure(bg=bg)
    for key, value in (
            ("*Background", bg), ("*Foreground", fg),
            ("*activeBackground", field), ("*activeForeground", fg),
            ("*highlightBackground", bg), ("*highlightColor", PALETTE["line"]),
            ("*disabledForeground", PALETTE["text_faint"]),
            ("*selectBackground", PALETTE["select_bg"]), ("*selectForeground", fg),
            ("*insertBackground", fg), ("*troughColor", field),
            ("*Entry.Background", field), ("*Entry.Foreground", field_fg),
            ("*Entry.insertBackground", field_fg),
            ("*Spinbox.Background", field), ("*Spinbox.Foreground", field_fg),
            ("*Spinbox.insertBackground", field_fg),
            ("*Spinbox.buttonBackground", field), ("*Listbox.Background", field),
            ("*Text.Background", field), ("*Button.Background", PALETTE["button_bg"]),
            ("*Button.Foreground", PALETTE["button_fg"]),
            ("*Entry.readonlyBackground", bg), ("*Entry.disabledBackground", bg),
            ("*Spinbox.readonlyBackground", bg), ("*Spinbox.disabledBackground", bg),
            ("*Checkbutton.selectColor", field), ("*Radiobutton.selectColor", field)):
        root.option_add(key, value)
    flat_classic_widgets(root)
    if THEME == "dark":
        dark_title_bar(root)
    themed_ttk(root)


def dark_title_bar(window):
    """Asks Windows 10/11 to draw this window's title bar dark. Does nothing elsewhere."""
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        on = ctypes.c_int(1)
        for attribute in (20, 19):   # 20 on current Windows, 19 on early Windows 10 builds
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(on),
                                                          ctypes.sizeof(on)) == 0:
                break
    except Exception:
        pass

LINE_WIDTH = 1      # thickness of every line, at normal (100%) display scaling
TAB_GAP = 4         # space between tabs
SELECTED_RISE = 0   # how much taller the selected tab stands (0: all tabs the same height)


class TabbedPane(tk.Frame):
    """
    Used like ttk.Notebook for the parts 24bit7 needs:
      pane = TabbedPane(parent, font=..., pad=(x, y))
      page = tk.Frame(pane); pane.add(page, text="Play")
      pane.select()          -> name of the current page (compare with str(page))
      pane.select(page)      -> switch to that page
      pane.bind("<<NotebookTabChanged>>", handler)
    box=True draws the line round the page as well (the Now Playing / Search panel).
    Sizes are multiplied by the display scaling, so lines look the same thickness
    on a high-resolution screen as on a normal one.
    """

    def __init__(self, master, font, pad=(18, 8), box=False, indent=8, strip=False, even=False, **kw):
        self._strip_mode = strip   # the main window's top strip: tabs on a black (or blue) band
        if strip:
            kw.setdefault("bg", PALETTE.get("strip_bg") or master.cget("bg"))
        super().__init__(master, **kw)
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        self._px = lambda n: max(1, int(round(n * scale))) if n else 0
        self._font = font
        self._tk_font = tkfont.Font(root=self, font=font)   # for sizing the rounded tabs
        self._pad = (self._px(pad[0]), self._px(pad[1]))
        self._line = self._px(LINE_WIDTH)
        self._tabs, self._pages, self._current = [], [], None
        self._action = None   # a link at the end of the strip that isn't a tab ("+ Add Source")

        self._strip = tk.Frame(self, bg=self.cget("bg"))
        self._strip.pack(fill="x", padx=(self._px(indent), 0), pady=(self._px(8), 0) if strip else 0)
        self._underline = tk.Frame(self, height=self._line, bg=PALETTE["line"])   # the line under the tabs
        if not strip:   # on the strip the selected tab simply opens into the page
            self._underline.pack(fill="x")
        self._underline.bind("<Configure>", lambda e: self._place_gap(), add="+")
        # A short piece in the window colour laid over that line under the active
        # tab, so the tab opens into the area below like a folder tab
        self._gap = tk.Frame(self, height=self._line, bg=self.cget("bg"))
        self.bind("<Configure>", lambda e: self._place_gap(), add="+")
        self._box = self._line if box else 0
        self._holder = tk.Frame(self, bg=PALETTE["line"] if box else self.cget("bg"))
        self._holder.pack(fill="both", expand=True)
        # even=True: every page as tall as the tallest, so what's under the pane stays put when the tab
        # changes (Ben, 7 Nov 2026). A strut no wider than nothing holds the height; a page that grows past
        # it still gets its room, and even_out() resets it.
        self._strut = None
        if even:
            self._strut = tk.Frame(self._holder, width=0, height=0, bg=self._holder.cget("bg"))
            self._strut.pack(side="left", fill="y")
            self._evening = None
            self.bind("<Configure>", lambda e: e.widget is self and self._even_soon(), add="+")

    # --- the ttk.Notebook-style interface ---------------------------------

    def add(self, page, text=""):
        # The tab is a rounded image (outline on the top and both sides) with its text on top
        edge = tk.Frame(self._strip, bg=self._strip.cget("bg"))
        label = tk.Label(edge, text=text, font=self._font, compound="center", bd=0, highlightthickness=0,
                         padx=0, pady=0, bg=self._strip.cget("bg"), cursor="hand2")
        label.pack()
        edge.pack(side="left", anchor="s", padx=(0, self._px(TAB_GAP)))
        label.bind("<Button-1>", lambda e, p=page: self.select(p))
        edge.bind("<Configure>", lambda e: self._place_gap(), add="+")   # re-placed once Windows sizes it
        if self._action is not None:   # the link stays last
            self._action.pack_forget()
            self._action.pack(side="left", anchor="s")
        self._tabs.append(label)
        self._pages.append(page)
        if self._current is None:
            self.select(page)
        else:
            self._paint()

    def select(self, page=None):
        if page is None:
            return str(self._current) if self._current is not None else ""
        if isinstance(page, int):
            page = self._pages[page]
        if page is self._current:
            return None
        if self._current is not None:
            self._current.pack_forget()
        self._current = page
        page.pack(in_=self._holder, fill="both", expand=True, padx=self._box, pady=(0, self._box))
        page.lift()
        self._paint()
        self.even_out()
        self.event_generate("<<NotebookTabChanged>>")
        return None

    def even_out(self):
        """With even=True: the strut as tall as the tallest page asks to be, whichever is showing."""
        if self._strut is None or not self._pages:
            return
        self.update_idletasks()   # so each page's request is up to date, shown or not
        tallest = max(page.winfo_reqheight() for page in self._pages) + self._box
        if int(self._strut.cget("height")) != tallest:
            self._strut.config(height=tallest)

    def _even_soon(self):
        """A width change can rewrap a page's text: even out once things settle."""
        if self._evening is None:
            def run():
                self._evening = None
                self.even_out()
            self._evening = self.after_idle(run)

    def add_action(self, text, command):
        """A link at the end of the tab strip that isn't a tab: it runs command ('+ Add Source', 1 Dec 2026)."""
        if self._action is not None:
            self._action.destroy()
        self._action = tk.Label(self._strip, text=text, font=self._font, fg=PALETTE["button_fg"], bd=0,
                                bg=self._strip.cget("bg"), cursor="hand2", padx=self._pad[0], pady=self._pad[1])
        self._action.pack(side="left", anchor="s")
        self._action.bind("<Button-1>", lambda e: command())
        return self._action

    def pages(self):
        """The pages, in tab order."""
        return list(self._pages)

    def index(self):
        """Which tab is showing, counting from nought."""
        return self._pages.index(self._current) if self._current in self._pages else 0

    def remove(self, page, keep=False):
        """Takes a page and its tab away (Settings drops a device's tab when it goes). keep: the page itself is
        kept, to be added again (the Devices tab, while no phone answers)."""
        if page not in self._pages:
            return
        i = self._pages.index(page)
        self._tabs.pop(i).master.destroy()
        self._pages.pop(i)
        if page is self._current:
            page.pack_forget()
            self._current = None
            if self._pages:
                self.select(self._pages[0])
        if not keep:
            page.destroy()

    def rename(self, page, text):
        """Changes a page's tab text (a device renamed under Voice Commands)."""
        if page in self._pages:
            self._tabs[self._pages.index(page)].config(text=text)
            self._paint()

    # --- helpers ------------------------------------------------------------

    def tabs_width(self):
        """Width taken by the tab buttons, for anything that wants to sit beside them."""
        self.update_idletasks()
        return self._strip.winfo_reqwidth() + self._strip.winfo_x()

    def strip_height(self):
        self.update_idletasks()
        return self._strip.winfo_reqheight()

    def _paint(self):
        selected_bg = PALETTE["tab_selected_bg"] or (PALETTE.get("window_bg") or self.master.cget("bg")
                                                     if self._strip_mode else self.cget("bg"))
        line_h = self._tk_font.metrics("linespace")
        for label, page in zip(self._tabs, self._pages):
            on = page is self._current
            w = self._tk_font.measure(label.cget("text")) + 2 * self._pad[0] + 2 * self._line
            h = line_h + 2 * self._pad[1] + self._line + (self._px(SELECTED_RISE) if on else 0)
            if self._strip_mode:   # no outlines on the strip: off tabs are the strip, the selected one is the page
                fill = selected_bg if on else PALETTE["strip_bg"]
                shape = rounded_shape(self, w, h, self._px(CORNER), fill, fill, self._line, open_bottom=True)
                label.config(image=shape, fg=PALETTE["tab_selected_fg"] if on else PALETTE["strip_fg"])
                continue
            shape = rounded_shape(self, w, h, self._px(CORNER), selected_bg if on else PALETTE["tab_bg"],
                                  PALETTE["line"], self._line, open_bottom=True)
            label.config(image=shape, fg=PALETTE["tab_selected_fg"] if on else PALETTE["tab_fg"])

        self.after_idle(self._place_gap)

    def _place_gap(self):
        """Lays the window-coloured piece over the underline, inside the active tab's outline."""
        if self._strip_mode or self._current is None or self._current not in self._pages:
            self._gap.place_forget()
            return
        try:
            edge = self._tabs[self._pages.index(self._current)].master
            x = self._strip.winfo_x() + edge.winfo_x() + self._line
            width = edge.winfo_width() - 2 * self._line
            if width <= 0:
                return
            self._gap.place(x=x, y=self._underline.winfo_y(), width=width, height=self._line)
            self._gap.lift()
        except tk.TclError:
            pass


BUTTON_BAR = 3      # height of the orange bar under a button
CORNER = 6          # rounded corners on buttons and tabs (pixels at 100% scaling)

_SHAPES = {}        # drawn shapes, kept so Tk doesn't lose them


def _rgba(widget, colour):
    r, g, b = widget.winfo_rgb(colour)   # handles Windows' own names, such as SystemButtonFace
    return (r >> 8, g >> 8, b >> 8, 255)


SYMBOL_GAP = "  "   # between a click-through button's symbol and its value
_PIL_FONTS = {}


def _pil_font(px):
    """Segoe UI Bold at px pixels (the buttons' own font), for drawing text into a button's picture."""
    if px not in _PIL_FONTS:
        from PIL import ImageFont
        font = None
        for name in ("segoeuib.ttf", "seguisb.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
            try:
                font = ImageFont.truetype(name, max(6, px))
                break
            except OSError:
                continue
        _PIL_FONTS[px] = font or ImageFont.load_default()
    return _PIL_FONTS[px]


def symbol_layout(w, h, symbol, value, sym_font, val_font):
    """
    Where a symbol button's two parts go: ((symbol x, y), (value x, y)). The pair is centred
    across. The value sits on the font's height, as every button's text does, and the symbol
    is centred on the value's visual middle (the middle of its x-height), so an infinity sign
    reads level with "Off" rather than with the button.
    """
    gap_value = SYMBOL_GAP + value
    sym_w, val_w = sym_font.getlength(symbol), val_font.getlength(gap_value)
    x = (w - sym_w - val_w) / 2
    ascent, descent = val_font.getmetrics()
    val_y = (h - (ascent + descent)) / 2
    x_top, x_bottom = val_font.getbbox("x")[1], val_font.getbbox("x")[3]
    middle = val_y + (x_top + x_bottom) / 2
    left, top, right, bottom = sym_font.getbbox(symbol)
    sym_y = middle - (top + bottom) / 2
    return (round(x), round(sym_y)), (round(x + sym_w), round(val_y))


def symbol_shape(widget, w, h, radius, fill, edge, line, colour, symbol, value, sym_font, val_font):
    """A rounded button picture with a symbol and its value drawn in, so nothing sits on top of it."""
    key = ("symbol", w, h, radius, fill, edge, line, colour, symbol, value, sym_font.size, val_font.size)
    if key in _SHAPES:
        return _SHAPES[key]
    from PIL import Image, ImageDraw, ImageTk
    base = ImageTk.getimage(rounded_shape(widget, w, h, radius, fill, edge, line)).convert("RGBA")
    draw = ImageDraw.Draw(base)
    (sx, sy), (vx, vy) = symbol_layout(w, h, symbol, value, sym_font, val_font)
    rgba = _rgba(widget, colour)
    draw.text((sx, sy), symbol, font=sym_font, fill=rgba)
    draw.text((vx, vy), SYMBOL_GAP + value, font=val_font, fill=rgba)
    photo = ImageTk.PhotoImage(base, master=widget)
    _SHAPES[key] = photo
    return photo


def split_shape(widget, w, h, radius, fill, edge, line, bar, bar_h, split_x, divider="#000000"):
    """
    A rounded button picture cut in two at split_x, for a split button: the face and the arrow part
    are one shape, the bar runs the whole width, and a one-pixel line in `divider` stands between
    them, from the top edge down to the bar. Returns (left, right) as Tk images.
    """
    key = ("split", w, h, radius, fill, edge, line, bar, bar_h, split_x, divider)
    if key in _SHAPES:
        return _SHAPES[key]
    from PIL import ImageDraw, ImageTk
    whole = ImageTk.getimage(rounded_shape(widget, w, h, radius, fill, edge, line, bar, bar_h)).convert("RGBA")
    ImageDraw.Draw(whole).line((split_x, line, split_x, h - 1 - line - bar_h), fill=_rgba(widget, divider), width=1)
    pair = (ImageTk.PhotoImage(whole.crop((0, 0, split_x, h))), ImageTk.PhotoImage(whole.crop((split_x, 0, w, h))))
    _SHAPES[key] = pair
    return pair


def rounded_shape(widget, w, h, radius, fill, edge, line, bar=None, bar_h=0, open_bottom=False):
    """
    A rounded rectangle as a Tk image: an outline of width line in edge, filled with
    fill, optionally a bar along the bottom inside the curve. open_bottom leaves the
    bottom square with no outline (a tab sitting on the line under it). Drawn at four
    times the size and scaled down, so the corners are smooth.
    """
    key = (w, h, radius, fill, edge, line, bar, bar_h, open_bottom)
    if key in _SHAPES:
        return _SHAPES[key]
    from PIL import Image, ImageDraw, ImageTk
    s = 4
    big_w, big_h = w * s, h * s
    tail = radius * s * 2 if open_bottom else 0   # drawn past the bottom, then cut off

    def mask(inset):
        m = Image.new("L", (big_w, big_h + tail), 0)
        bottom = big_h + tail - 1 - (0 if open_bottom else inset)
        ImageDraw.Draw(m).rounded_rectangle((inset, inset, big_w - 1 - inset, bottom),
                                            radius=max(0, radius * s - inset), fill=255)
        return m.crop((0, 0, big_w, big_h))

    def layer(colour, m):
        part = Image.new("RGBA", (big_w, big_h), _rgba(widget, colour))
        part.putalpha(m)
        return part

    image = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
    image = Image.alpha_composite(image, layer(edge, mask(0)))
    inner = mask(line * s)
    image = Image.alpha_composite(image, layer(fill, inner))
    if bar and bar_h:
        strip = Image.new("L", (big_w, big_h), 0)
        ImageDraw.Draw(strip).rectangle((0, big_h - (line + bar_h) * s, big_w, big_h), fill=255)
        from PIL import ImageChops
        image = Image.alpha_composite(image, layer(bar, ImageChops.multiply(strip, inner)))
    photo = ImageTk.PhotoImage(image.resize((w, h), Image.LANCZOS), master=widget)
    _SHAPES[key] = photo
    return photo


def flow(frame, gap=4, within=None):
    """
    Lays frame's children out left to right, wrapping onto a new line when the room runs out, like words
    in a paragraph (2 Nov 2026: a Playlist Selection sentence with its boxes, or a row of sources, is
    wider than the page in German and on a narrow window, and Tk's pack can't wrap). The children are
    placed by pixel, so a second line's words don't line up in columns under the first's; the frame takes
    the size of what it holds. The room is the width of within (the box the frame sits in, by default its
    master) less the frame's own x in it and the box's padding. Re-laid whenever the box or a child changes
    size. Returns a function that re-lays by hand.
    """
    within = within or frame.master
    state = {"plan": None}
    try:
        pad = int(str(within.cget("padx")).split()[-1])
    except (tk.TclError, ValueError, IndexError):
        pad = 8

    def relayout(_e=None):
        try:
            room = within.winfo_width() - frame.winfo_x() - pad
            children = [w for w in frame.winfo_children() if w.winfo_manager() in ("pack", "grid", "place")]
            sizes = [(w, w.winfo_reqwidth(), w.winfo_reqheight()) for w in children]
        except tk.TclError:
            return
        if room < 40:
            room = 10 ** 6   # not laid out yet: one line, laid again on the first real width
        lines, line, x = [], [], 0
        for w, ww, wh in sizes:
            if line and x + ww > room:
                lines.append(line)
                line, x = [], 0
            line.append((w, ww, wh))
            x += ww + gap
        if line:
            lines.append(line)
        plan, y, widest = [], 0, 0
        for n, line in enumerate(lines):
            tall = max(wh for _w, _ww, wh in line)
            x = 0
            for w, ww, wh in line:
                plan.append((w, x, y + (tall - wh) // 2))
                x += ww + gap
            widest = max(widest, x - gap)
            y += tall + (3 if n < len(lines) - 1 else 0)
        if (plan, widest, y) == state["plan"]:
            return
        state["plan"] = (plan, widest, y)
        for w, _x, _y in plan:   # every packed or gridded child goes first: the managers can't share a frame
            if w.winfo_manager() == "pack":
                w.pack_forget()
            elif w.winfo_manager() == "grid":
                w.grid_forget()
        for w, px_, py_ in plan:
            w.place(x=px_, y=py_)
        frame.pack_propagate(False)
        frame.grid_propagate(False)
        frame.configure(width=max(1, widest), height=max(1, y))
    relayout()
    within.bind("<Configure>", relayout, add="+")
    for w in frame.winfo_children():   # a child that grows later (a source's score arriving) re-lays the line too
        w.bind("<Configure>", relayout, add="+")
    frame.reflow = relayout
    return relayout


SETTINGS_FONT_DEFAULT, SETTINGS_FONT_MIN, SETTINGS_FONT_MAX = 8, 6, 14
_FONT_KINDS = {"S24.body": (0, "normal"), "S24.bold": (0, "bold"), "S24.heading": (1, "bold"), "S24.small": (-1, "normal"),
               "S24.tiny": (-2, "normal"), "S24.tinybold": (-2, "bold")}   # tiny: the Preview, two points under the page
_FONTS = {}   # the Font objects, kept: a named font is deleted when its Python object goes


def settings_fonts(widget, size=None):
    """
    The named fonts the Settings screens are drawn in (3 Nov 2026): body, bold, heading (a point
    bigger, bold) and small (a point less), at the listener's size, so A- and A+ move every label at
    once. Made the first time for this interpreter; after that a size given resizes them, and None
    leaves them. Returns the body size.
    """
    for name, (step, weight) in _FONT_KINDS.items():
        key = (id(widget.tk), name)
        try:
            font = tkfont.nametofont(name, root=widget)
            if size is not None:
                font.configure(size=size + step)
        except tk.TclError:
            _FONTS[key] = tkfont.Font(root=widget, name=name, family="Segoe UI",
                                      size=(size if size is not None else SETTINGS_FONT_DEFAULT) + step, weight=weight)
    return tkfont.nametofont("S24.body", root=widget).cget("size")


_TTK_WITH_TEXT = ("TCheckbutton", "TRadiobutton", "TEntry", "TSpinbox", "TCombobox", "TLabel", "TButton", "TMenubutton")
_TK_WITH_TEXT = (tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton, tk.Entry, tk.Spinbox, tk.Listbox, tk.Menubutton)


def use_fonts(widget, body="S24.body"):
    """
    Gives every widget under widget that's still in Tk's default font the Settings body font: a classic
    widget through its font option, a ttk one through a style of its own ("S24." before its style) that
    sets only the font, so the theme's colours, layout and tick images carry over. A style with a size of
    its own (Big.TCheckbutton) is left alone. Safe to run again after a rebuild.
    """
    style = ttk.Style(widget)
    todo = [widget]
    while todo:
        w = todo.pop()
        todo.extend(w.winfo_children())
        try:
            if isinstance(w, ttk.Widget):
                cls = w.winfo_class()
                if cls in ("TEntry", "TSpinbox", "TCombobox"):   # the text widgets take a font of their own, not the style's
                    if str(w.cget("font")) in ("", "TkTextFont", "TkDefaultFont"):
                        w.configure(font=body)
                    continue
                if cls not in _TTK_WITH_TEXT:
                    continue
                st = str(w.cget("style")) or cls
                if st.startswith("S24.") or str(style.lookup(st, "font")) not in ("", "TkDefaultFont", "TkTextFont"):
                    continue   # done, or a style with a size of its own (Big.TCheckbutton); the base style only names Tk's default
                style.configure("S24." + st, font=body)
                w.configure(style="S24." + st)
            elif isinstance(w, _TK_WITH_TEXT) and str(w.cget("font")) in ("TkDefaultFont", "TkTextFont"):
                w.configure(font=body)
        except tk.TclError:
            pass


class FlatButton(tk.Frame):
    """
    A button drawn as a rounded image with its text on top, so its colours and shape
    look the same on any PC (Windows draws tk.Button its own way). Used like
    tk.Button for what 24bit7 needs:
      b = FlatButton(parent, text="...", command=handler, width=16, height=2)
      b.config(state="disabled") / b.config(state="normal")
    quiet=True gives the plainer version: window colour, grey outline, no orange bar.
    width and height are in characters and lines, as on tk.Button.
    """

    def __init__(self, master, text="", command=None, width=None, height=None, quiet=False,
                 accent=None, text_fg=None, arrow=False, arrow_command=None, fits=(), **kw):
        """fits: every text the button will show (Stop's other face is Clear Playing Now), so it's never narrower
        than the longest in the language in use (23 Nov 2026: German ran over the Now Playing row's edges)."""
        self._fits = tuple(fits) + ((text,) if fits else ())
        back = master.cget("bg")
        super().__init__(master, bg=back, **kw)
        self._arrow_command = arrow_command
        self._target = False     # drawn as a drop target (a playlist held over it, about to nest)
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        self._px = lambda n: max(1, int(round(n * scale)))
        self._command = command
        self._quiet = quiet
        self._accent = accent   # a bar colour other than orange (magenta: uses AI credits)
        self._text_fg = text_fg  # a text colour other than the usual, while the button can be pressed
        self._state = "normal"
        self._dim = False        # drawn like a disabled button but still clickable (the Play tab's unarmed playlists)
        self._armed = None       # a colour: drawn with a two-pixel edge and its text in that colour (Top-Up, 5 Nov 2026)
        self._inside = False
        self._pressed = False
        self._chars, self._lines = width, height
        self._bg = (PALETTE["button_quiet_bg"] or back) if quiet else PALETTE["button_bg"]
        self._font = tkfont.nametofont("TkDefaultFont").copy()   # bold, at the usual size
        self._font.configure(weight="bold")
        self._label = tk.Label(self, text=text, compound="center", font=self._font, bg=back,
                               fg=PALETTE["button_fg"], bd=0, highlightthickness=0, padx=0, pady=0,
                               cursor="hand2")
        self._label.pack(side="left")
        # a split button: an arrow part at the right (a parent playlist's menu), its own click
        self._arrow_w = self._px(24) if arrow else 0
        self._arrow = None
        self._arrow_off = False   # set_arrow(False): the arrow hidden, the face drawn across its place
        if arrow:
            self._arrow = tk.Label(self, text="\u25be", compound="center", font=self._font, bg=back,
                                   fg=PALETTE["button_fg"], bd=0, highlightthickness=0, padx=0, pady=0, cursor="hand2")
            self._arrow.pack(side="left")
            self._arrow.bind("<Enter>", self._on_enter)
            self._arrow.bind("<Leave>", self._on_leave)
            self._arrow.bind("<Button-1>", lambda e: self._arrow_command() if self._arrow_command and self._state == "normal" else None)
        self._size = self._measure(text)
        self._draw()
        for widget in (self, self._label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<ButtonRelease-1>", self._on_release)

    def _measure(self, text):
        """The button's size in pixels, from its width and height in characters and lines."""
        px, line = self._px, self._px(1)
        if self._chars:
            text_w = self._chars * self._font.measure("0")
            if self._fits:
                text_w = max(text_w, max(self._font.measure(x) for x in self._fits) + 2 * px(8))
        else:
            text_w = max(self._font.measure(part) for part in (text or " ").split("\n")) + 2 * px(8)
        lines = self._lines or max(1, (text or "").count("\n") + 1)
        text_h = lines * self._font.metrics("linespace")
        return text_w + px(6) + 2 * line + self._arrow_w, text_h + px(4) + 2 * line + px(BUTTON_BAR)

    def _draw(self):
        on = self._state == "normal"
        if on and self._pressed:
            fill = PALETTE["button_press"]
        elif on and self._inside:
            fill = PALETTE["button_hover"]
        else:
            fill = self._bg
        lit = on and not self._dim
        bar = None if self._quiet else ((self._accent or PALETTE["button_accent"]) if lit
                                        else PALETTE["button_outline"])
        w, h = self._size
        edge, line = (PALETTE["button_fg"], self._px(2)) if self._target else (PALETTE["button_outline"], self._px(1))
        fg = (self._text_fg or PALETTE["button_fg"]) if lit else PALETTE["button_off_fg"]
        if self._armed and lit:
            edge, line, fg = self._armed, self._px(2), self._armed
        if self._arrow is not None and not self._arrow_off:   # one shape, the bar across it, a black line before the arrow
            image, part = split_shape(self, w, h, self._px(CORNER), fill, edge, line, bar, self._px(BUTTON_BAR),
                                      w - self._arrow_w)
            self._arrow.config(image=part, fg=fg, cursor="hand2" if on else "")
        else:
            image = rounded_shape(self, w, h, self._px(CORNER), fill, edge, line, bar, self._px(BUTTON_BAR))
        self._label.config(image=image, fg=fg, cursor="hand2" if on else "")

    def config(self, cnf=None, **kw):
        redraw = False
        if "state" in kw:
            self._state = "disabled" if str(kw.pop("state")) == "disabled" else "normal"
            redraw = True
        if "dim" in kw:
            self._dim = bool(kw.pop("dim"))
            redraw = True
        if "target" in kw:
            self._target = bool(kw.pop("target"))
            redraw = True
        if "armed" in kw:
            self._armed = kw.pop("armed") or None
            redraw = True
        if "text" in kw:
            text = kw.pop("text")
            self._label.config(text=text)
            if not self._chars:
                self._size = self._measure(text)
            redraw = True
        if "command" in kw:
            self._command = kw.pop("command")
        if redraw:
            self._draw()
        if kw or cnf:
            return super().config(cnf, **kw)
        return None

    configure = config

    def set_arrow(self, on):
        """
        Shows or hides a split button's arrow, the button keeping its width (Play & Embellish with one amount
        left in Settings has nothing to choose from, Ben, 7 Nov 2026).
        """
        if self._arrow is None or self._arrow_off == (not on):
            return
        self._arrow_off = not on
        if on:
            self._arrow.pack(side="left")
        else:
            self._arrow.pack_forget()
        self._draw()

    def has_arrow(self):
        return self._arrow is not None and not self._arrow_off

    def set_pixel_width(self, width):
        """Draws the button this many pixels wide, as another button it lines up with (the JRiver Playlists tab)."""
        width = max(int(width), self._arrow_w + self._px(40))
        if width != self._size[0]:
            self._size = (width, self._size[1])
            self._draw()

    def cget(self, key):
        if key == "state":
            return self._state
        if key == "text":
            return self._label.cget("text")
        return super().cget(key)

    def _over(self):
        x, y = self.winfo_pointerxy()
        return self.winfo_containing(x, y) in (self, self._label, self._arrow)

    def _on_enter(self, _e):
        self._inside = True
        self._draw()

    def _on_leave(self, _e):
        if self._over():   # moving between the frame and the label still counts as inside
            return
        self._inside = self._pressed = False
        self._draw()

    def _on_press(self, _e):
        if self._state == "normal":
            self._pressed = True
            self._draw()

    def _on_release(self, _e):
        if self._state != "normal":
            return
        over = self._over()
        self._inside, self._pressed = over, False
        self._draw()
        if over and self._command:
            self._command()
            # A window the command opened (the Add a Playlist window, say) takes the pointer, and its grab
            # keeps the Leave event from arriving, so the button stayed lit after Cancel. Look again.
            if self.winfo_exists() and self._inside and not self._over():
                self._inside = False
                self._draw()


class InfoLine(tk.Text):
    """
    A line of text that can mix two styles, such as a grey "Artist:" before a name,
    and wraps like a label: it grows to as many lines as the text needs.
      line = InfoLine(parent, font=..., fg=..., prefix_font=...)
      line.show(("Artist: ", "prefix"), ("Chris Cornell", None))
    """

    PREFIX_FG = PALETTE["brand_orange"]

    def __init__(self, master, font, fg, prefix_font, tab=None):
        super().__init__(master, height=1, wrap="word", bd=0, highlightthickness=0, padx=0, pady=0,
                         bg=master.cget("bg"), fg=fg, font=font, cursor="arrow", takefocus=0)
        self.tag_configure("prefix", font=prefix_font, foreground=self.PREFIX_FG)
        self._tab = tab
        if tab:   # names after a tab start here, and wrapped lines continue from here
            self.config(tabs=(tab,))
            self.tag_configure("hang", lmargin2=tab)
        self.config(state="disabled")
        self.bind("<Configure>", lambda e: self.after_idle(self._fit), add="+")

    def show(self, *parts):
        """parts: (text, "prefix" or None) pairs, drawn one after another."""
        self.config(state="normal")
        self.delete("1.0", "end")
        hang = ("hang",) if self._tab and any("\t" in text for text, _ in parts) else ()
        for text, tag in parts:
            self.insert("end", text, ((tag,) if tag else ()) + hang)
        self.config(state="disabled")
        self.after_idle(self._fit)

    def _fit(self):
        """Sets the height to the number of lines the text wraps to."""
        try:
            n = self.count("1.0", "end-1c", "displaylines")
        except tk.TclError:
            return
        if isinstance(n, (tuple, list)):
            n = n[0] if n else 0
        lines = (n or 0) + 1
        if int(self.cget("height")) != lines:
            self.config(height=lines)


MATRIX_BG = "#000000"
MATRIX_FG = DEFAULT_ACCENT   # the console's colour, set by set_accent
MATRIX_HI = shade(DEFAULT_ACCENT, 0.3)   # a highlighted row in an open dropdown


def themed_ttk(root):
    """
    ttk widgets (dropdowns, tick boxes, the Discover table, scrollbars) in the theme's
    colours. Windows' own style ignores colours, so this switches ttk to Tk's "clam"
    style, which takes them. Tick boxes are drawn as images: filled with the theme's
    colour and a tick when ticked.
    """
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        return
    bg, text, edge = PALETTE["window_bg"], PALETTE["text"], PALETTE["line"]
    faint, panel = PALETTE["text_faint"], PALETTE["button_bg"]
    field, field_fg, field_edge = PALETTE["field_bg"], PALETTE["field_fg"], PALETTE["field_edge"]
    accent, hi = PALETTE["tab_fg"], PALETTE["select_bg"]
    style.configure(".", background=bg, foreground=text, bordercolor=edge, lightcolor=bg, darkcolor=bg,
                    troughcolor=bg, fieldbackground=field, selectbackground=hi,
                    selectforeground=text, insertcolor=field_fg, focuscolor=bg)
    style.map(".", foreground=[("disabled", faint)])
    # dropdowns
    style.configure("TCombobox", fieldbackground=field, background=field, foreground=field_fg,
                    arrowcolor=accent, bordercolor=field_edge, lightcolor=field, darkcolor=field,
                    selectbackground=field, selectforeground=field_fg)
    style.map("TCombobox",
              fieldbackground=[("readonly", field), ("disabled", bg)],
              foreground=[("disabled", faint), ("readonly", field_fg)],
              selectbackground=[("readonly", field)],
              selectforeground=[("readonly", field_fg)],
              background=[("pressed", hi), ("active", hi)],
              arrowcolor=[("disabled", faint)])
    try:
        scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
    except tk.TclError:
        scale = 1.0
    size = int(round(15 * scale))
    for kind in ("TCheckbutton", "TRadiobutton"):
        style.configure(kind, background=bg, foreground=text, indicatorbackground=PALETTE["tick_inside"],
                        indicatorforeground=PALETTE["tick_fill"], upperbordercolor=PALETTE["tick_edge"],
                        lowerbordercolor=PALETTE["tick_edge"], indicatorsize=size,
                        indicatormargin=(0, 0, int(round(6 * scale)), 0))
        style.map(kind, background=[("active", bg)], foreground=[("disabled", faint)],
                  indicatorbackground=[("selected", PALETTE["tick_fill"]), ("disabled", bg)],
                  indicatorforeground=[("disabled", faint)],
                  upperbordercolor=[("disabled", faint)], lowerbordercolor=[("disabled", faint)])
    try:   # a filled box with a real tick, instead of clam's cross
        off, on, off_dim, on_dim = _tick_images(root, size, scale, PALETTE["tick_edge"], faint)
        gap = int(round(6 * scale))
        style.element_create("Themed.Checkbutton.indicator", "image", off,
                             ("disabled selected", on_dim), ("disabled", off_dim), ("selected", on),
                             width=off.width() + gap, sticky="w")
        style.layout("TCheckbutton", [
            ("Checkbutton.padding", {"sticky": "nswe", "children": [
                ("Themed.Checkbutton.indicator", {"side": "left", "sticky": ""}),
                ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                    ("Checkbutton.label", {"sticky": "nswe"})]})]})])
    except tk.TclError:
        pass   # keep clam's own box
    # the Discover table: rows like the page, the heading like a Settings header bar
    style.configure("Treeview", background=bg, fieldbackground=bg, foreground=text,
                    bordercolor=edge, lightcolor=bg, darkcolor=bg)
    # the chosen row filled with the accent (dark, text black) or the logo blue (light, text white), so it's
    # plain which row you clicked (Ben, 13 Nov 2026); both are button_fg in their theme
    chosen_bg, chosen_fg = chosen_row_colours()
    style.map("Treeview", background=[("selected", chosen_bg)], foreground=[("selected", chosen_fg)])
    style.configure("Treeview.Heading", background=PALETTE["head_bg"], foreground=PALETTE["head_fg"],
                    bordercolor=edge, lightcolor=PALETTE["head_bg"], darkcolor=PALETTE["head_bg"], relief="flat")
    style.map("Treeview.Heading", background=[("active", PALETTE["head_bg"])],
              foreground=[("active", PALETTE["head_fg"])])
    # scrollbars, entry boxes, spin boxes, buttons
    style.configure("TScrollbar", background=panel, troughcolor=bg, arrowcolor=accent,
                    bordercolor=edge, lightcolor=panel, darkcolor=panel)
    style.map("TScrollbar", background=[("active", PALETTE["tab_bg"])])
    style.configure("TEntry", fieldbackground=field, foreground=field_fg, bordercolor=field_edge)
    # text boxes that match the dropdowns: thin flat border, no 3D shading,
    # the border brightens a touch while you type in it
    style.configure("Field.TEntry", fieldbackground=field, foreground=field_fg,
                    bordercolor=field_edge, lightcolor=field, darkcolor=field,
                    insertcolor=field_fg, selectbackground=hi, selectforeground=field_fg,
                    padding=(4, 2))
    style.map("Field.TEntry",
              bordercolor=[("focus", faint)],
              lightcolor=[("focus", field)], darkcolor=[("focus", field)],
              fieldbackground=[("disabled", bg)], foreground=[("disabled", faint)])
    style.configure("TSpinbox", fieldbackground=field, foreground=field_fg, arrowcolor=accent,
                    background=panel, bordercolor=field_edge)
    style.configure("TButton", background=panel, foreground=PALETTE["button_fg"])
    style.map("TButton", background=[("active", PALETTE["button_hover"])])
    # the list that drops down from a dropdown
    for key, value in (("*TCombobox*Listbox.background", field),
                       ("*TCombobox*Listbox.foreground", field_fg),
                       ("*TCombobox*Listbox.selectBackground", hi),
                       ("*TCombobox*Listbox.selectForeground", accent)):
        root.option_add(key, value)


def matrix_dropdowns(root):
    """Kept for anything that still calls it: the theme's ttk styling."""
    themed_ttk(root)


def _tick_images(root, size, scale, edge, dim):
    """
    Four tick box images (unticked, ticked, and both greyed out), drawn smooth with
    Pillow: unticked is a rounded square outline; ticked is filled with the theme's
    colour (green in dark, blue in light) with a bold tick in black or white.
    Kept on root so Tk doesn't lose them.
    """
    from PIL import Image, ImageDraw, ImageTk
    s = 4
    big = size * s
    radius = max(1, int(round(2.5 * scale))) * s
    line = max(1, int(round(scale))) * s
    stroke = max(2, int(round(2.2 * scale))) * s

    def rgb(colour):
        r, g, b = root.winfo_rgb(colour)
        return (r >> 8, g >> 8, b >> 8, 255)

    def box(outline, inside, tick):
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=radius, fill=rgb(outline))
        d.rounded_rectangle((line, line, big - 1 - line, big - 1 - line), radius=max(0, radius - line),
                            fill=rgb(inside))
        if tick:
            points = [(0.24 * big, 0.52 * big), (0.43 * big, 0.71 * big), (0.78 * big, 0.30 * big)]
            d.line(points, fill=rgb(tick), width=stroke, joint="curve")
        return ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS), master=root)

    fill, mark, inside = PALETTE["tick_fill"], PALETTE["tick_mark"], PALETTE["tick_inside"]
    images = (box(edge, inside, None), box(fill, fill, mark), box(dim, inside, None), box(dim, dim, inside))
    root._tick_images = images
    return images


def mix_colour(widget, colour, base, amount):
    """colour blended into base: amount 0 gives base, 1 gives colour. As a #rrggbb string."""
    a, b = _rgba(widget, colour), _rgba(widget, base)
    return "#%02x%02x%02x" % tuple(round(b[i] + (a[i] - b[i]) * amount) for i in range(3))


class ClickThrough(FlatButton):
    """
    A button that shows its setting as "Label: Value" and steps to the next value on a
    click, back round to the first after the last. A right-click steps back. It sizes to
    its text, so the row grows and shrinks as values change. Off (or the first value of a
    two-way choice, such as Play Mode) is drawn plain; any other value is lit in its colour.
      ClickThrough(parent, "Drift", var, ["Off", "Keep It Tight", "Spread"], command=handler)
    symbol=True draws the prefix as a symbol, bigger and bold, with the value beside it at the
    usual size ("∞  Wander" for Non-stop), instead of "Prefix: Value". Both are drawn into
    the button's picture, so a neighbour changing size can never paint over them.
    var holds the value in English ("Keep It Tight"), which code reads and sets; the button shows the
    prefix, the value and any label through t(), so it reads in the chosen language.
    For older code it also answers like the dropdown it replaced: set(), state(), instate(),
    selection_clear(), and <<ComboboxSelected>> runs the command.
    """

    SYMBOL_GROW = 1.6   # how much bigger the symbol is than the button text

    def __init__(self, master, prefix, variable, values, command=None, lit=None, plain=("Off",),
                 labels=None, symbol=False, **kw):
        self._var, self._values, self._prefix = variable, list(values), prefix
        self._symbol = bool(symbol and prefix)
        self._user_command = command
        self._lit = lit or {}             # value -> colour; values not listed use the button text colour
        self._plain = set(plain)          # values drawn plain
        self._labels = labels or {}       # value -> what the button says instead of "Prefix: Value"
        super().__init__(master, text=self._text(), command=lambda: self._step(1), quiet=True, height=1, **kw)
        for widget in (self, self._label):
            widget.bind("<Button-3>", lambda e: self._step(-1) if self._state == "normal" else None)
        self.bind("<<ComboboxSelected>>", lambda e: self._changed())
        variable.trace_add("write", lambda *a: self._refresh())
        if self._symbol:
            self._size = self._measure("")
            self._draw()

    def _measure(self, text):
        if not getattr(self, "_symbol", False):
            return super()._measure(text)
        px, line = self._px, self._px(1)
        sym_font, val_font = self._symbol_fonts()
        w = sym_font.getlength(self._prefix) + val_font.getlength(SYMBOL_GAP + t(self._var.get())) + 2 * px(8)
        h = self._font.metrics("linespace")   # the usual height, so the row stays level
        return int(w) + px(6) + 2 * line, h + px(4) + 2 * line + px(BUTTON_BAR)

    def _symbol_fonts(self):
        """The symbol's font (bigger, bold) and the value's (the button text's), in pixels, as PIL fonts."""
        size = self._font.actual("size")
        pixels = abs(size) if size < 0 else size * self.winfo_fpixels("1i") / 72.0
        return _pil_font(round(pixels * self.SYMBOL_GROW)), _pil_font(round(pixels))

    def cget(self, key):
        if key == "text" and getattr(self, "_symbol", False):
            return f"{self._prefix}: {self._var.get()}"
        return super().cget(key)

    def _text(self):
        if getattr(self, "_symbol", False):
            return ""   # drawn by the symbol and value labels instead
        value = self._var.get()
        if value in self._labels:
            return t(self._labels[value])
        return f"{t(self._prefix)}: {t(value)}" if self._prefix else t(value)

    def _step(self, by):
        value = self._var.get()
        i = self._values.index(value) if value in self._values else 0
        self._var.set(self._values[(i + by) % len(self._values)])
        self._changed()

    def _changed(self):
        if self._user_command:
            self._user_command()

    def _refresh(self):
        try:
            if getattr(self, "_symbol", False):   # the value changed: measure first, so the new text is never clipped
                self._size = self._measure("")
                self._draw()
            else:
                self.config(text=self._text())
        except tk.TclError:
            pass   # closing

    def _draw(self):
        on = self._state == "normal"
        value = self._var.get()
        back = self.master.cget("bg")
        base = PALETTE["button_quiet_bg"] or back
        if on and value not in self._plain:
            colour = self._lit.get(value) or PALETTE["button_fg"]
            fill, edge, text = mix_colour(self, colour, base, 0.16), colour, colour
        else:
            fill, edge = base, PALETTE["button_outline"]
            text = PALETTE["button_fg"] if on else mix_colour(self, PALETTE["text_muted"], back, 0.35)   # can't click: lighter still than Off
            if on and value in self._plain and self._prefix:
                text = mix_colour(self, PALETTE["text_muted"], back, 0.5)   # Off reads quieter than a lit value (Ben, 30 Oct: halfway to the background)
        if on and (self._inside or self._pressed):
            fill = mix_colour(self, edge if edge != PALETTE["button_outline"] else PALETTE["button_fg"],
                              base, 0.28 if self._pressed else 0.10)
        w, h = self._size
        if getattr(self, "_symbol", False):
            image = symbol_shape(self, w, h, self._px(CORNER), fill, edge, self._px(1), text,
                                 self._prefix, t(self._var.get()), *self._symbol_fonts())
        else:
            image = rounded_shape(self, w, h, self._px(CORNER), fill, edge, self._px(1))
        # a button with a note takes the question-mark pointer, as every title with a note does
        pointer = "question_arrow" if hasattr(self._label, "_tooltip") else "hand2"
        self._label.config(image=image, fg=text, cursor=pointer if on else "")

    # --- answering like the dropdown this replaced ---
    def set(self, value):
        self._var.set(value)

    def get(self):
        return self._var.get()

    def state(self, flags=None):
        if flags:
            for flag in flags:
                if flag == "disabled":
                    self.config(state="disabled")
                elif flag == "!disabled":
                    self.config(state="normal")
        return ("disabled",) if self._state == "disabled" else ()

    def instate(self, flags):
        disabled = self._state == "disabled"
        return all((not disabled) if f == "!disabled" else disabled if f == "disabled" else False for f in flags)

    def selection_clear(self):
        pass

    def event_generate(self, sequence, **kw):
        if sequence == "<<ComboboxSelected>>":   # as a dropdown would: run the command
            self._changed()
            return None
        return super().event_generate(sequence, **kw)


class TCombobox(ttk.Combobox):
    """
    A dropdown of fixed choices that stay English in code and show in the chosen language.
    Its textvariable, get(), set(), values and cget("values") all speak English, so code that
    saves or compares a choice ("Off", "Light") works unchanged; only what's on screen goes
    through t(). For lists of the user's own names (zones, playlists, profiles), use a plain
    ttk.Combobox: those are never translated.
    """

    def __init__(self, master, textvariable=None, values=(), **kw):
        self._en = textvariable if textvariable is not None else tk.StringVar(master)
        self._shown = tk.StringVar(master)
        self._choices = [str(v) for v in values]
        self._syncing = False
        super().__init__(master, textvariable=self._shown, values=[t(v) for v in self._choices], **kw)
        self._en.trace_add("write", lambda *a: self._from_english())
        self._shown.trace_add("write", lambda *a: self._from_shown())
        self._from_english()

    def _from_english(self):
        if self._syncing:
            return
        self._syncing = True
        try:
            self._shown.set(t(self._en.get()))
        finally:
            self._syncing = False

    def _from_shown(self):
        if self._syncing:
            return
        shown = self._shown.get()
        english = next((v for v in self._choices if t(v) == shown), shown)
        self._syncing = True
        try:
            self._en.set(english)
        finally:
            self._syncing = False

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict) and "values" in cnf:
            kw.update(cnf)
            cnf = None
        if "values" in kw:
            self._choices = [str(v) for v in kw["values"]]
            kw["values"] = [t(v) for v in self._choices]
        if cnf is None and not kw:
            return super().configure()
        out = super().configure(cnf, **kw)
        if "values" in kw:
            self._from_english()
        return out

    config = configure

    def __setitem__(self, key, value):
        if key == "values":
            self.configure(values=value)
        else:
            super().__setitem__(key, value)

    def cget(self, key):
        if key == "values":
            return tuple(self._choices)
        return super().cget(key)

    def __getitem__(self, key):
        return self.cget(key)

    def get(self):
        return self._en.get()

    def set(self, value):
        self._en.set(value)


FIRST_SHARE = 0.4   # the Album or Playlist box's share of its row; Play and Embellish split the rest


def row_shares(span, first_gap, gap, first=FIRST_SHARE):
    """
    Three widths across a span of pixels: (first, second, third), with first_gap after the first and gap after the
    second; the first takes its share (two fifths) and the other two split the rest equally, any odd pixel going to
    the first, so the three end exactly where the span does. The Playlists & Albums row: the Album or Playlist box,
    Play and Embellish. Equal thirds from 10 Nov 2026; the box a little wider from 13 Nov (Ben).
    """
    room = max(0, int(span) - first_gap - gap)
    each = (room - int(round(room * first))) // 2
    return room - 2 * each, each, each


class RoundedEntry(tk.Frame):
    """
    A text box with fully rounded ends, drawn like the buttons so it looks the same on any PC.
    Answers like a ttk.Entry for what 24bit7 uses: get, delete, insert, bind, focus_set, and
    textvariable. width is in characters, as on ttk.Entry. placeholder is a faint hint shown
    while the box is empty; it's drawn over the box, so it's never part of the text.
    """

    def __init__(self, master, width=30, font=("Segoe UI", 11), placeholder="", textvariable=None, **kw):
        back = master.cget("bg")
        super().__init__(master, bg=back, **kw)
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        px = lambda n: max(1, int(round(n * scale)))
        f = tkfont.Font(font=font)
        line = f.metrics("linespace")
        h = max(px(24), line + px(10))
        inset = px(10)   # text starts this far in from the left edge
        w = f.measure("0") * width + 2 * inset
        self._box_w, self._h, self._inset, self._line, self._px1 = w, h, inset, line, px(1)
        fill = PALETTE.get("field_bg") or "#ffffff"
        fg = PALETTE.get("field_fg") or PALETTE.get("text") or "#000000"
        edge = PALETTE.get("field_edge") or PALETTE["button_outline"]
        self._edges = (edge, PALETTE["button_fg"])
        self._shape = lambda colour: rounded_shape(self, self._box_w, self._h, px(CORNER), fill, colour, px(1))   # as the buttons
        self._back = tk.Label(self, image=self._shape(edge), bd=0, highlightthickness=0, bg=back)
        self._back.pack()
        options = {"textvariable": textvariable} if textvariable is not None else {}
        self.entry = tk.Entry(self, font=font, bd=0, relief="flat", highlightthickness=0, bg=fill, fg=fg,
                              insertbackground=fg, disabledbackground=fill, **options)
        place = dict(x=inset, y=(h - line) // 2 - px(1), width=w - 2 * inset, height=line + px(2))
        self.entry.place(**place)
        self._hint, self._var = None, textvariable
        if placeholder:
            self._hint = tk.Label(self, text=placeholder, font=font, bd=0, padx=0, pady=0, anchor="w", bg=fill,
                                  fg=PALETTE.get("text_faint") or "#999999", cursor="xterm")
            self._hint.bind("<Button-1>", lambda e: self.entry.focus_set())
            self._hint_at = place
            if textvariable is not None:
                textvariable.trace_add("write", lambda *a: self._sync_hint())
            self.entry.bind("<KeyRelease>", lambda e: self._sync_hint(), add="+")
        self._back.bind("<Button-1>", lambda e: self.entry.focus_set())
        self.entry.bind("<FocusIn>", lambda e: self._focus(True), add="+")
        self.entry.bind("<FocusOut>", lambda e: self._focus(False), add="+")
        self._sync_hint()

    def _focus(self, on):
        self._back.config(image=self._shape(self._edges[1 if on else 0]))
        self._sync_hint()

    def _sync_hint(self):
        if self._hint is None:
            return
        text = self._var.get() if self._var is not None else self.entry.get()   # the variable is ahead of the box
        try:
            empty = not text and self.focus_get() is not self.entry
        except (tk.TclError, KeyError):
            empty = not text
        if empty:
            self._hint.place(**self._hint_at)
        else:
            self._hint.place_forget()

    def get(self):
        return self.entry.get()

    def delete(self, first, last=None):
        self.entry.delete(first, last)
        self._sync_hint()

    def insert(self, index, text):
        self.entry.insert(index, text)
        self._sync_hint()

    def bind(self, sequence=None, func=None, add=None):
        return self.entry.bind(sequence, func, add)

    def focus_set(self):
        self.entry.focus_set()

    def set_pixel_height(self, height):
        """Draws the box this many pixels tall, never shorter than its text needs (the JRiver Playlists tab's box
        stands nearer the height of the buttons beside it)."""
        height = max(int(height), self._line + 4 * self._px1)
        if height == self._h:
            return
        self._h = height
        width, self._box_w = self._box_w, 0   # so set_pixel_width redraws and re-places at the new height
        self.set_pixel_width(width)

    def set_pixel_width(self, width):
        """Draws the box this many pixels wide (the JRiver Playlists tab stretches it to the buttons beside it)."""
        width = max(int(width), 4 * self._inset)
        if width == self._box_w:
            return
        self._box_w = width
        try:
            focused = self.focus_get() is self.entry
        except (tk.TclError, KeyError):
            focused = False
        self._back.config(image=self._shape(self._edges[1 if focused else 0]))
        place = dict(x=self._inset, y=(self._h - self._line) // 2 - self._px1, width=width - 2 * self._inset,
                     height=self._line + 2 * self._px1)
        self.entry.place(**place)
        if self._hint is not None:
            self._hint_at = place
            self._sync_hint()


# --- a small prompt for a name, in the app's own style ---------------------------------

GWL_STYLE, WS_CAPTION, SWP_FRAME = -16, 0x00C00000, 0x0027
DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND = 33, 2


def strip_title_bar(window):
    """Windows: takes a window's own title bar away (the app draws its own header, which is the
    handle) and asks Windows 11 for rounded corners. Does nothing elsewhere."""
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            return
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style & ~WS_CAPTION)
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_FRAME)
        pref = ctypes.c_int(DWMWCP_ROUND)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(pref),
                                                   ctypes.sizeof(pref))
    except Exception:
        pass   # not Windows, or an older one: a plain window, which is fine


def round_corners(window, radius, windll=None):
    """
    Rounded corners for a window of the app's own. Windows 11 draws them when asked (the DWM
    attribute); Windows 10 doesn't know the attribute, so there the window gets a rounded region
    of its own, which clips its corners the same way. Call it once the window has its final size.
    Returns "dwm", "region" or None. windll is for tests.
    """
    try:
        import ctypes
        windll = windll or ctypes.windll
        window.update_idletasks()
        hwnd = windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            return None
        pref = ctypes.c_int(DWMWCP_ROUND)
        if windll.dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(pref),
                                               ctypes.sizeof(pref)) == 0:
            return "dwm"
        import ctypes.wintypes
        rect = ctypes.wintypes.RECT()
        windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        region = windll.gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, 2 * radius, 2 * radius)
        windll.user32.SetWindowRgn(hwnd, region, True)   # Windows owns the region from here
        return "region"
    except Exception:
        return None


WM_NCLBUTTONDOWN, HTCAPTION = 0x00A1, 2


def native_drag(window, event, windll=None):
    """
    Hands a press on a window's own header to Windows as a title-bar drag, as the main window's
    chrome does: Windows then moves the whole window as one picture, so nothing inside smears.
    Posted, not sent, so Windows starts its move loop once Tk's handler has returned. Returns
    whether Windows took it (False elsewhere, where the caller moves the window itself). windll
    is for tests.
    """
    try:
        import ctypes
        from ctypes import wintypes
        windll = windll or ctypes.windll
        hwnd = windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            return False
        post = windll.user32.PostMessageW
        try:
            post.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
            post.restype = wintypes.BOOL
        except (AttributeError, TypeError):
            pass   # a stand-in in tests
        x, y = event.x_root & 0xFFFF, event.y_root & 0xFFFF
        windll.user32.ReleaseCapture()
        post(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, (y << 16) | x)
        return True
    except Exception:
        return False


class PickRow(tk.Canvas):
    """
    One row of a list to pick from (the Add a Playlist window, Settings > Playlists): its text, a
    widget at the left if wanted (a tick), and, when chosen, a rounded outline in the accent colour
    with no fill, redrawn at whatever width the row has. left is a function making the widget with
    the row as its parent.
    """

    def __init__(self, master, text, fg=None, bg=None, left=None, chosen=False, indent=0, fold=None, on_fold=None,
                 tag="", fit=False, edge=None, font=None, tag_font=None, fold_space=False, action="",
                 on_action=None, action_fg=None):
        """indent: pixels in from the left (a child row). fold: None, "open" or "closed" (a parent's arrow,
        on_fold called when clicked). tag: small text at the right ("default"). fit: ask for just the width
        the text and tag need, with five spaces between them (a drop-down sized to its rows); otherwise the
        row takes the width its list gives it. edge: the outline's colour when chosen (the accent if None).
        font, tag_font: the text's and the tag's (Segoe UI 10 and 8 unless given; Settings gives its named fonts).
        fold_space: a row with no arrow keeps the arrow's room, so its text lines up with rows that have one
        (Radio's station list, 7 Nov 2026).
        action: a strip at the right at the row's full height ("+ Add", "Remove"), on_action called when it's
        clicked, the rest of the row being the row's own click (Playlists & Albums' stack, 24 Nov 2026: a target
        as big as the row is tall, after Radio's arrow proved too small to hit); action_fg its text colour."""
        bg = bg or master.cget("bg")
        super().__init__(master, bg=bg, bd=0, highlightthickness=0)
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        self._px = lambda n: max(1, int(round(n * scale)))
        px = self._px
        self._font = font or ("Segoe UI", 10)
        self._tag_font = tag_font or ("Segoe UI", 8)
        self._h = tkfont.Font(root=self, font=self._font).metrics("linespace") + px(10)
        self.configure(height=self._h)
        self._bg, self._fg = bg, fg or PALETTE["text"]
        self._edge = edge
        self._chosen = bool(chosen)
        self._shape, self._shape_id = None, None
        self.indent, self.fold = indent, fold
        x = px(6) + indent
        self._fold_id, self._fold_box, self._strip = None, None, 0
        if fold is not None:
            # the arrow in a small box (Ben, 22 Nov 2026: Radio's list was janky, the arrow alone too small to hit).
            # Everything left of the name, at the row's full height, opens and closes; the rest of the row is
            # the row's own click
            self._fold_box, self._fold_id = fold_box(self, x + px(9), self._h // 2, px(15), fold == "open",
                                                     self._bg, self._tag_font)
            x += px(24)
            self._strip = x
            if on_fold is not None:
                self._on_fold, self._fold_pressed = on_fold, False
                strip = f"PickRowFold{id(self)}"   # ahead of the row's own bindings, so a click here stops here
                self.bind_class(strip, "<Button-1>", self._strip_press)
                self.bind_class(strip, "<ButtonRelease-1>", self._strip_release)
                self.bind_class(strip, "<Motion>", lambda e: self._light_fold(self.fold_at(e.x)))
                self.bind_class(strip, "<Leave>", lambda e: self._light_fold(False))
                self.bindtags((strip,) + self.bindtags())
        elif fold_space:
            x += px(24)
        self.left = left(self) if left is not None else None
        if self.left is not None:
            self.create_window(x, self._h // 2, window=self.left, anchor="w")
            x += self.left.winfo_reqwidth() + px(2)
        self._text_id = self.create_text(x + px(4), self._h // 2, text=text, anchor="w", font=self._font, fill=self._fg)
        self._tag_id = self.create_text(0, self._h // 2, text=tag, anchor="e", font=self._tag_font,
                                        fill=PALETTE["button_fg"])
        self._act_w, self._act_box, self._act_id, self._act_pressed = 0, None, None, False
        self._act_fg = action_fg or PALETTE["button_fg"]
        if action:
            self._act_w = tkfont.Font(root=self, font=self._tag_font).measure(action) + px(24)
            self._act_box = self.create_rectangle(0, 0, 0, 0, fill=bg, outline=bg)
            self._act_id = self.create_text(0, self._h // 2, text=action, anchor="center", font=self._tag_font,
                                            fill=self._act_fg)
            if on_action is not None:
                self._on_action = on_action
                strip = f"PickRowAction{id(self)}"   # ahead of the row's own bindings, as the fold strip is
                self.bind_class(strip, "<Button-1>", self._action_press)
                self.bind_class(strip, "<ButtonRelease-1>", self._action_release)
                self.bind_class(strip, "<Motion>", lambda e: self._light_action(self.action_at(e.x)))
                self.bind_class(strip, "<Leave>", lambda e: self._light_action(False))
                self.bindtags((strip,) + self.bindtags())
        if fit:
            text_w = tkfont.Font(root=self, font=self._font).measure(text + " " * 5)
            tag_w = tkfont.Font(root=self, font=self._tag_font).measure(tag) if tag else 0
            # a little over: drawn text runs wider than measured
            self.configure(width=x + px(4) + text_w + tag_w + px(14) + self._act_w)
        self.bind("<Configure>", lambda e: self._redraw(e.width))

    @property
    def chosen(self):
        return self._chosen

    @property
    def text(self):
        return self.itemcget(self._text_id, "text")

    @property
    def tag(self):
        return self.itemcget(self._tag_id, "text")

    def set_chosen(self, on):
        on = bool(on)
        if on != self._chosen:
            self._chosen = on
            self._redraw()

    def set_text(self, text):
        self.itemconfig(self._text_id, text=text)

    def fold_at(self, x):
        """True when a point is in the strip left of the name that opens and closes the row's children."""
        return self._fold_box is not None and 0 <= x < self._strip

    def set_fold(self, fold):
        """'open' or 'closed', redrawn in place (Radio's list updates without being built again)."""
        if self._fold_id is not None and fold in ("open", "closed"):
            self.fold = fold
            self.itemconfig(self._fold_id, text="▾" if fold == "open" else "▸")

    def _strip_press(self, e):
        if not self.fold_at(e.x):
            return None
        self._fold_pressed = True
        self._on_fold()
        return "break"

    def _strip_release(self, e):
        if self._fold_pressed:   # the press opened or closed: the release isn't the row's click
            self._fold_pressed = False
            return "break"
        return None

    def _light_fold(self, lit):
        try:
            light_fold_box(self, self._fold_box, self._fold_id, lit)
        except tk.TclError:
            pass

    @property
    def action(self):
        return self.itemcget(self._act_id, "text") if self._act_id is not None else ""

    def action_at(self, x):
        """True when a point is in the action strip at the row's right."""
        w = self.winfo_width()
        return self._act_id is not None and w - self._act_w <= x <= w

    def _action_press(self, e):
        if not self.action_at(e.x):
            return None
        self._act_pressed = True
        return "break"

    def _action_release(self, e):
        if not self._act_pressed:
            return None
        self._act_pressed = False
        if self.action_at(e.x):
            self._on_action()
        return "break"

    def _light_action(self, lit):
        """The strip filled in the hover colour, its text in the accent, while the mouse is in it."""
        if self._act_box is None:
            return
        try:
            self.itemconfig(self._act_box, fill=PALETTE["button_hover"] if lit else self._bg,
                            outline=PALETTE["button_outline"] if lit else self._bg)
            self.itemconfig(self._act_id, fill=PALETTE["button_fg"] if lit else self._act_fg)
        except tk.TclError:
            pass

    def _redraw(self, width=None):
        w = width or self.winfo_width()
        if w <= 1:
            return
        edge = (self._edge or PALETTE["button_fg"]) if self._chosen else self._bg
        self.coords(self._tag_id, w - self._px(10) - self._act_w, self._h // 2)
        if self._act_id is not None:
            p = self._px(3)
            self.coords(self._act_box, w - self._act_w + p, p, w - p, self._h - p)
            self.coords(self._act_id, w - self._act_w // 2, self._h // 2)
        self._shape = rounded_shape(self, w, self._h, self._px(CORNER), self._bg, edge, self._px(2))
        if self._shape_id is None:
            self._shape_id = self.create_image(0, 0, image=self._shape, anchor="nw")
            self.tag_lower(self._shape_id)
        else:
            self.itemconfig(self._shape_id, image=self._shape)


def fold_box(canvas, cx, cy, size, open_, bg, font):
    """
    A fold's arrow in a small rounded box, centred on (cx, cy), on a canvas (Ben, 22 Nov 2026): Radio's station
    lists and Settings' parent playlists. Returns (box, arrow) item ids, for light_fold_box and set_fold.
    """
    h = size // 2
    x0, y0, x1, y1, r = cx - h, cy - h, cx + h, cy + h, max(2, size // 4)
    points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
              x0, y1 - r, x0, y0 + r, x0, y0]
    box = canvas.create_polygon(points, smooth=True, fill=bg, outline=PALETTE["help_fg"], width=1)
    arrow = canvas.create_text(cx, cy, text="▾" if open_ else "▸", anchor="center", font=font,
                               fill=PALETTE["help_fg"])
    return box, arrow


def light_fold_box(canvas, box, arrow, lit):
    """The box and its arrow in the accent while the mouse is over the strip that opens and closes."""
    colour = PALETTE["button_fg"] if lit else PALETTE["help_fg"]
    canvas.itemconfig(box, outline=colour)
    canvas.itemconfig(arrow, fill=colour)


class FoldBox(tk.Canvas):
    """
    The fold box as a widget of its own, for a grid row (Settings' Radio Stations table): the whole cell opens
    and closes, at the row's full height, and lights while the mouse is in it.
    """

    def __init__(self, master, open_, command, font=None):
        bg = master.cget("bg")
        super().__init__(master, bg=bg, bd=0, highlightthickness=0, cursor="hand2")
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        self._px = lambda n: max(1, int(round(n * scale)))
        self._open, self._bg, self._font = bool(open_), bg, font or ("Segoe UI", 8)
        self._items = None
        self.configure(width=self._px(26), height=self._px(22))
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self._light(True))
        self.bind("<Leave>", lambda e: self._light(False))

    @property
    def is_open(self):
        return self._open

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), self._px(26)), max(self.winfo_height(), self._px(22))
        self._items = fold_box(self, w // 2, h // 2, self._px(15), self._open, self._bg, self._font)

    def _light(self, lit):
        if self._items:
            light_fold_box(self, *self._items, lit)


class PromptWindow(tk.Toplevel):
    """
    A small window of the app's own, in place of Tk's stock dialogs, which ignore the theme. A black
    header strip with the title (the drag handle, with a close mark at its right), a body a subclass
    fills in _body, then OK and Cancel drawn like the app's buttons (the OK text from ok_text).
    Enter is OK, Escape is Cancel. The answer is in .result: None for Cancel.
    """

    ok_text = "OK"

    def __init__(self, parent, title):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()   # built out of sight: shown once, dressed and in place, with no flicker
        self.result = None
        self._images = []
        try:
            scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        px = self._px = lambda n: max(1, int(round(n * scale)))
        bg = PALETTE.get("window_bg") or top.cget("bg")
        fg = PALETTE.get("text") or "#000000"
        line = PALETTE["line"]
        head_bg = PALETTE.get("head_bg") or bg
        head_fg = PALETTE.get("head_fg") or PALETTE["brand_blue"]
        self.title(title)
        self.transient(top)
        self.resizable(False, False)
        self.configure(bg=line, padx=px(1), pady=px(1))   # a one pixel edge in the line colour
        body = tk.Frame(self, bg=bg)
        body.pack(fill="both", expand=True)

        head = tk.Frame(body, bg=head_bg)
        head.pack(fill="x")
        name = tk.Label(head, text=title, font=("Segoe UI", 10, "bold"), bg=head_bg, fg=head_fg, padx=px(14),
                        pady=px(8), anchor="w")
        name.pack(side="left", fill="x", expand=True)
        close = tk.Label(head, text="✕", font=("Segoe UI", 10), bg=head_bg,
                         fg=PALETTE.get("text_faint") or "#999999", padx=px(14), cursor="hand2")
        close.pack(side="right", fill="y")
        close.bind("<Button-1>", lambda e: self.cancel())
        for w in (head, name):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
        if head_bg == bg:   # light: no black strip, so a line under the header instead
            tk.Frame(body, bg=line, height=px(1)).pack(fill="x")

        inner = tk.Frame(body, bg=bg, padx=px(18), pady=px(16))
        inner.pack(fill="both", expand=True)
        self._colours = (bg, fg, line)
        self._body(inner, bg, fg)
        buttons = tk.Frame(inner, bg=bg)
        buttons.pack(anchor="e", pady=(px(16), 0))
        self.cancel_button = self._button(buttons, t("Cancel"), self.cancel, bg, line)
        self.cancel_button.pack(side="left", padx=(0, px(8)))
        self.ok_button = self._button(buttons, t(self.ok_text), self.ok,
                                      PALETTE.get("field_bg") or PALETTE["button_bg"], PALETTE["button_accent"])
        self.ok_button.pack(side="left")

        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.after(10, lambda: self._show_over(top))

    def _body(self, inner, bg, fg):
        """A subclass builds the window's content here."""

    def _focus_first(self):
        """Where the keyboard goes once the window shows."""

    def set_ok_text(self, text):
        """Relabels the OK button (a tab that creates rather than adds)."""
        bg, _fg, line = self._colours
        parent = self.ok_button.master
        self.ok_button.destroy()
        self.ok_button = self._button(parent, text, self.ok, PALETTE.get("field_bg") or PALETTE["button_bg"],
                                      PALETTE["button_accent"])
        self.ok_button.pack(side="left")

    def refit(self):
        """Grown or shrunk to what it holds now, where it is, with its rounded corners redrawn at the new size
        (Windows 10 clips the window to a region set when it first showed: Save Playlist's first shot cut its lines
        off)."""
        self.update_idletasks()
        self.geometry(f"{self.winfo_reqwidth()}x{self.winfo_reqheight()}+{self.winfo_x()}+{self.winfo_y()}")
        self.update_idletasks()
        self.corners = round_corners(self, self._px(10))

    def _button(self, parent, text, command, fill, edge):
        """A rounded button drawn as an image with the text on top, as the AI Playlist window's."""
        px = self._px
        font = ("Segoe UI", 10, "bold")
        w = tkfont.Font(root=self, font=font).measure(text) + px(28)
        hover_fill = PALETTE["button_hover"]
        plain = rounded_shape(self, w, px(30), px(7), fill, edge, px(1))
        lit = rounded_shape(self, w, px(30), px(7), hover_fill, edge, px(1))
        self._images += [plain, lit]
        b = tk.Label(parent, text=text, image=plain, compound="center", font=font, bd=0,
                     bg=parent.cget("bg"), fg=PALETTE["button_fg"], cursor="hand2")
        b.bind("<Button-1>", lambda e: command())
        b.bind("<Enter>", lambda e: b.config(image=lit))
        b.bind("<Leave>", lambda e: b.config(image=plain))
        return b

    def _show_over(self, top):
        """Sized to its content, centred over the window that asked, then shown."""
        try:
            self.update_idletasks()
            w, h = self.winfo_reqwidth(), self.winfo_reqheight()
            x = top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)
            y = top.winfo_rooty() + max(0, (top.winfo_height() - h) // 3)
            self.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
            try:
                self.wm_attributes("-alpha", 0.0)   # shown invisible first, so the dressing happens unseen
            except tk.TclError:
                pass
            self.deiconify()
            self.update_idletasks()
            strip_title_bar(self)
            self.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")   # again: Windows moves it when the bar goes
            self.update_idletasks()
            self.corners = round_corners(self, self._px(10))
            try:
                self.wm_attributes("-alpha", 1.0)
            except tk.TclError:
                pass
            self.lift()
            self._focus_first()
        except tk.TclError:
            pass

    def _drag_start(self, event):
        """Windows moves the window itself (native_drag); elsewhere Tk does, from _drag_move."""
        self._drag = None
        if native_drag(self, event):
            return
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag_move(self, event):
        """One move per turn of the event loop, then a repaint, so the contents keep up with the frame."""
        if self._drag is None:
            return   # Windows has the drag
        dx, dy = self._drag
        self._drag_to = (event.x_root - dx, event.y_root - dy)
        if getattr(self, "_drag_job", None) is None:
            self._drag_job = self.after_idle(self._drag_apply)

    def _drag_apply(self):
        self._drag_job = None
        try:
            x, y = self._drag_to
            self.geometry(f"+{x}+{y}")
            self.update_idletasks()
        except (tk.TclError, AttributeError):
            pass

    def ok(self):
        self.result = True
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()


class NamePrompt(PromptWindow):
    """
    Asks for a name: the question, the name in a rounded box selected ready to type over, then OK
    and Cancel. The answer is in .result: the name typed, or None.
    """

    def __init__(self, parent, title, prompt, initial=""):
        self._prompt, self._initial = prompt, initial
        super().__init__(parent, title)

    def _body(self, inner, bg, fg):
        px = self._px
        tk.Label(inner, text=self._prompt, font=("Segoe UI", 10), bg=bg, fg=fg, anchor="w").pack(anchor="w",
                                                                                                  pady=(0, px(8)))
        self.box = RoundedEntry(inner, width=44, font=("Segoe UI", 10))
        self.box.pack(anchor="w")
        self.entry = self.box.entry
        if self._initial:
            self.entry.insert(0, self._initial)
            self.entry.select_range(0, "end")
            self.entry.icursor("end")
        self._extra(inner, bg, fg)   # a subclass's rows under the name

    def _extra(self, inner, bg, fg):
        """Nothing here: a subclass adds its own rows between the name box and the buttons."""

    def _focus_first(self):
        self.entry.focus_set()

    def ok(self):
        self.result = self.entry.get()
        self.destroy()


def ask_name(parent, title, prompt, initial=""):
    """Opens a NamePrompt over parent's window and waits. Returns the name typed, or None for Cancel,
    Escape or the close mark. Used like simpledialog.askstring, which it replaces."""
    win = NamePrompt(parent, title, prompt, initial)
    try:
        win.grab_set()
    except tk.TclError:
        pass
    win.wait_window()
    return win.result


# --- Select From Hits (Ben, 25 Nov 2026; a tick called Most Played until then) ----------------------------------

HITS_LABELS = {"off": N_("Select From Hits: Off"), "down": N_("Select From Hits ↓"), "both": N_("Select From Hits ↕")}
HITS_NOTE = N_("Picks at random from the artist's hits, so each build is different. A hit has at least three "
               "tenths of the listens of the artist's biggest song on ListenBrainz, so the Beatles have dozens and a "
               "one-hit wonder has one. ↓ gives fewer songs when an artist has fewer hits. ↕ also gives up to half "
               "as many again when they have plenty.")
HITS_NEEDS = N_("Needs a ListenBrainz token, which counts the hits. It's free: Settings > Keys.")


def hits_button(parent, variable, command=None):
    """Select From Hits as a click-through: Off, ↓ and ↕ (engine.HITS_MODES), variable holding off, down or both."""
    return ClickThrough(parent, "Select From Hits", variable, ["off", "down", "both"], command=command,
                        plain=("off",), labels=HITS_LABELS, lit={"down": PALETTE["go"], "both": PALETTE["go"]})


class ChoiceList:
    """
    A pop-up list under a widget (1 Dec 2026), for a playlist's Source and + Add Filter: each choice is a name
    with a line under it saying what it is. A choice that can't be made is grey, and its line says why, in
    amber, as the no-AI-key notes do. Opened by ChoiceList(owner, items, on_pick); closes on a pick, Escape, a
    click anywhere else, or when its owner goes.
      items: [(code, name, line, how)], how being "" (a choice), "off" (greyed, can't be picked), "ai" (magenta:
      it uses AI credits) or "rule" (a choice with a rule above it, set apart from the rest).
      chosen: the code of the one in use, shown in the accent colour.
    rows is {code: its frame} and pick(code) picks one, as a click does (a greyed one does nothing).
    """

    def __init__(self, owner, items, on_pick, chosen=None, width=360):
        self.owner, self.on_pick, self.items = owner, on_pick, list(items)
        self.rows, self._off = {}, {code for code, _n, _l, how in items if how == "off"}
        bg, fg, muted = PALETTE["field_bg"], PALETTE["text"], PALETTE["help_fg"]
        hover = mix_colour(owner, PALETTE["button_fg"], bg, 0.22)
        top = owner.winfo_toplevel()
        pop = self.pop = tk.Toplevel(top)
        pop.withdraw()
        pop.overrideredirect(True)
        pop.configure(bg=PALETTE["button_fg"], padx=1, pady=1)
        inner = tk.Frame(pop, bg=bg)
        inner.pack(fill="both", expand=True)
        try:
            scale = max(1.0, owner.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            scale = 1.0
        wrap = int(width * scale)
        for code, name, line, how in self.items:
            if how == "rule":
                tk.Frame(inner, height=1, bg=PALETTE["line"]).pack(fill="x", padx=6, pady=(4, 4))
            off = how == "off"
            row = tk.Frame(inner, bg=bg, cursor="" if off else "hand2")
            row.pack(fill="x", padx=3, pady=1)
            name_fg = muted if off else PALETTE["ai_purple"] if how == "ai" else PALETTE["button_fg"] if code == chosen else fg
            head = tk.Label(row, text=name, font=("Segoe UI", 10, "bold"), fg=name_fg, bg=bg, anchor="w")
            head.pack(fill="x", padx=8, pady=(4, 0))
            note = tk.Label(row, text=line, font=("Segoe UI", 9), fg=PALETTE["amber"] if off else muted,
                            bg=bg, anchor="w", justify="left", wraplength=wrap)
            note.pack(fill="x", padx=8, pady=(0, 4))
            row.code, row.name_label, row.line_label, row.off = code, head, note, off
            self.rows[code] = row
            if off:
                continue
            for w in (row, head, note):
                w.bind("<Enter>", lambda e, r=row: self._light(r, hover))
                w.bind("<Leave>", lambda e, r=row: self._light(r, bg))
                w.bind("<ButtonRelease-1>", lambda e, c=code: self.pick(c))
        pop.update_idletasks()
        w = max(pop.winfo_reqwidth(), owner.winfo_width(), wrap + int(24 * scale))
        h = pop.winfo_reqheight()
        x, y = owner.winfo_rootx(), owner.winfo_rooty() + owner.winfo_height() + 2
        if y + h > pop.winfo_screenheight() - 8:   # no room below: above the owner
            y = max(4, owner.winfo_rooty() - h - 2)
        x = max(4, min(x, pop.winfo_screenwidth() - w - 8))
        pop.geometry(f"{w}x{h}+{x}+{y}")
        pop.deiconify()
        pop.lift()
        self._top = top
        self._outside = top.bind("<Button-1>", self._clicked_elsewhere, add="+")
        self._escape = top.bind("<Escape>", lambda e: self.close(), add="+")
        pop.bind("<Escape>", lambda e: self.close())
        owner.bind("<Destroy>", lambda e: self.close(), add="+")

    @staticmethod
    def _light(row, colour):
        try:
            for w in (row, row.name_label, row.line_label):
                w.configure(bg=colour)
        except tk.TclError:
            pass

    @property
    def open(self):
        return self.pop is not None

    def _clicked_elsewhere(self, event):
        if self.pop is None:
            return
        try:
            inside = str(event.widget).startswith(str(self.pop))
        except tk.TclError:
            inside = False
        if not inside and event.widget is not self.owner:
            self.close()

    def pick(self, code):
        if code in self._off or code not in self.rows:
            return
        self.close()
        self.on_pick(code)

    def close(self):
        pop, self.pop = self.pop, None
        if pop is None:
            return
        for sequence, funcid in (("<Button-1>", self._outside), ("<Escape>", self._escape)):
            try:
                self._top.unbind(sequence, funcid)
            except tk.TclError:
                pass
        try:
            pop.destroy()
        except tk.TclError:
            pass
