"""TRAE Robot Character — tkinter Canvas debug renderer.

Converts the SVG path from trae-color.svg into tkinter Canvas primitives.
Use the sliders to tune scale, position, and colours.  The original
orange claw mascot is drawn alongside as a size reference.

Usage:  python design/trae_robot_canvas.py
"""

import tkinter as tk
from tkinter import ttk


# ========== SVG geometry (viewBox 0 0 24 24, parsed from trae-color.svg) ==========

# Subpath 1 — outer head polygon (clockwise)
HEAD_PTS = [
    (24.0, 20.541),
    (3.428, 20.541),
    (3.428, 17.115),
    (0.0, 17.115),
    (0.0, 3.4),
    (24.0, 3.4),
]

# Subpath 2 — face rectangle (counter-clockwise hole in SVG)
FACE = dict(x=3.428, y=6.827, w=17.144, h=10.288)  # h = 17.115 - 6.827

# Subpath 3 — left eye diamond
LEFT_EYE = [
    (12.001, 11.919),
    (9.576, 14.343),
    (7.152, 11.919),
    (9.576, 9.495),
]

# Subpath 4 — right eye diamond
RIGHT_EYE = [
    (18.858, 11.918),
    (16.434, 14.341),
    (14.009, 11.918),
    (16.434, 9.493),
]

# ========== original claw mascot reference ==========

CLAW_MASCOT_W = 92
CLAW_MASCOT_H = 78
CLAW_COLOURS = {
    "body":    "#B3451F",
    "tab":     "#9C3B1A",
    "leg":     "#A83F1C",
    "eye":     "#000000",
    "aura":    "#FFD447",
    "ring":    "#FFF29E",
}


# ========== coordinate helpers ==========

def svg_to_canvas(svg_xy, scale, ox, oy):
    """Convert a single SVG (x,y) to canvas (x,y)."""
    return (svg_xy[0] * scale + ox, svg_xy[1] * scale + oy)


def poly_to_canvas(points, scale, ox, oy):
    """Flatten a list of SVG (x,y) points to canvas coords."""
    flat = []
    for p in points:
        cx, cy = svg_to_canvas(p, scale, ox, oy)
        flat.extend((cx, cy))
    return flat


# ========== drawing functions ==========

def draw_trae_robot(canvas, cfg):
    """Draw the TRAE robot and return a dict of canvas item IDs."""
    ids = {}
    s = cfg["scale"]
    ox, oy = cfg["offset_x"], cfg["offset_y"]

    # head
    ids["head"] = canvas.create_polygon(
        *poly_to_canvas(HEAD_PTS, s, ox, oy),
        fill=cfg["c_head"], outline="", tags="trae"
    )

    # face
    fx, fy = svg_to_canvas((FACE["x"], FACE["y"]), s, ox, oy)
    fw = FACE["w"] * s
    fh = FACE["h"] * s
    ids["face"] = canvas.create_rectangle(
        fx, fy, fx + fw, fy + fh,
        fill=cfg["c_face"], outline="", tags="trae"
    )

    # left eye
    ids["left_eye"] = canvas.create_polygon(
        *poly_to_canvas(LEFT_EYE, s, ox, oy),
        fill=cfg["c_eye"], outline="", tags="trae"
    )

    # right eye
    ids["right_eye"] = canvas.create_polygon(
        *poly_to_canvas(RIGHT_EYE, s, ox, oy),
        fill=cfg["c_eye"], outline="", tags="trae"
    )

    # bounding box (dashed)
    bbox_svg_w = 24
    bbox_svg_h = 20.541  # max Y in the SVG
    bx, by = svg_to_canvas((0, 0), s, ox, oy)
    ids["bbox"] = canvas.create_rectangle(
        bx, by, bx + bbox_svg_w * s, by + bbox_svg_h * s,
        outline="#666666", dash=(4, 4), tags="trae"
    )

    # size label
    cx = bx + bbox_svg_w * s / 2
    cy = by - 10
    canvas.create_text(cx, cy, text=f"{int(bbox_svg_w*s)}x{int(bbox_svg_h*s)} px",
                       fill="#888888", font=("", 8), tags="trae")

    return ids


def draw_claw_mascot(canvas, ox, oy):
    """Draw the original orange claw mascot at given offset for size comparison.

    cj_overlay.py uses macOS coordinates (y increases upward from container
    bottom).  This function converts to tkinter (y increases downward from
    container top) by flipping each element's y via:
        tk_y = oy + (MASCOT_H - mac_y - element_height)
    """
    w, h = CLAW_MASCOT_W, CLAW_MASCOT_H
    c = CLAW_COLOURS

    # helper: mac_y (distance from container bottom) -> tk_y (distance from oy)
    def _ty(mac_y, elem_h):
        return oy + (h - mac_y - elem_h)

    # aura  (mac: y=-10, h=84)
    ay = _ty(-10, 84)
    canvas.create_oval(ox + 4, ay, ox + 4 + 84, ay + 84,
                       fill=c["aura"], outline="", tags="claw")
    # ring  (mac: y=-20, h=104)
    ry = _ty(-20, 104)
    canvas.create_oval(ox - 6, ry, ox - 6 + 104, ry + 104,
                       fill="", outline=c["ring"], width=1, tags="claw")
    # body  (mac: y=26, h=48) → tk_y = oy + (78-26-48) = oy+4
    by_ = _ty(26, 48)
    canvas.create_rectangle(ox + 12, by_, ox + 12 + 68, by_ + 48,
                            fill=c["body"], outline="", tags="claw")
    # tabs  (mac: y=34, h=30) → tk_y = oy + (78-34-30) = oy+14
    ty_ = _ty(34, 30)
    canvas.create_rectangle(ox + 4, ty_, ox + 4 + 12, ty_ + 30,
                            fill=c["tab"], outline="", tags="claw")
    canvas.create_rectangle(ox + 76, ty_, ox + 76 + 12, ty_ + 30,
                            fill=c["tab"], outline="", tags="claw")
    # legs  (mac: y=2, h=24) → tk_y = oy + (78-2-24) = oy+52
    ly = _ty(2, 24)
    for lx in [18, 34, 50, 66]:
        canvas.create_rectangle(ox + lx, ly, ox + lx + 8, ly + 24,
                                fill=c["leg"], outline="", tags="claw")
    # eyes  (mac: y=50, h=5) → tk_y = oy + (78-50-5) = oy+23
    ey = _ty(50, 5)
    canvas.create_oval(ox + 31 - 2.5, ey, ox + 31 + 2.5, ey + 5,
                       fill=c["eye"], outline="", tags="claw")
    canvas.create_oval(ox + 53 - 2.5, ey, ox + 53 + 2.5, ey + 5,
                       fill=c["eye"], outline="", tags="claw")

    # bounding box
    canvas.create_rectangle(ox, oy, ox + w, oy + h,
                            outline="#666666", dash=(4, 4), tags="claw")
    canvas.create_text(ox + w / 2, oy - 10, text=f"{w}x{h} px",
                       fill="#888888", font=("", 8), tags="claw")


# ========== main debug app ==========

class TraeRobotDebug:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("TRAE Robot — Canvas Debug")
        self.root.configure(bg="#1E1E1E")

        # default config
        self.cfg = {
            "scale": 3.3,
            "offset_x": 0.0,
            "offset_y": 0.0,
            "c_head": "#32F08C",
            "c_face": "#1A1A1A",
            "c_eye": "#C8FFE0",  # lighter green for contrast on dark face
        }

        self._build_ui()
        self._redraw()

    # -- UI construction ---------------------------------------------------

    def _build_ui(self):
        # main container
        main = ttk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # --- left: canvas ---
        canvas_frame = ttk.LabelFrame(main, text="Preview")
        canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            canvas_frame,
            width=600, height=480,
            bg="#2B2B2B", highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        # --- right: controls ---
        ctrl_frame = ttk.Frame(main, width=280)
        ctrl_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        ctrl_frame.pack_propagate(False)

        row = 0

        # scale
        ttk.Label(ctrl_frame, text="Scale").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.scale_var = tk.DoubleVar(value=self.cfg["scale"])
        scale_slider = ttk.Scale(ctrl_frame, from_=2.0, to=20.0,
                                 variable=self.scale_var, command=self._on_change)
        scale_slider.grid(row=row + 1, column=0, sticky="ew", pady=(0, 4))
        self.scale_label = ttk.Label(ctrl_frame, text=f"{self.cfg['scale']:.1f}x")
        self.scale_label.grid(row=row + 1, column=1, padx=4)
        row += 2

        # offset X
        ttk.Label(ctrl_frame, text="Offset X").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.ox_var = tk.DoubleVar(value=self.cfg["offset_x"])
        ox_slider = ttk.Scale(ctrl_frame, from_=-100.0, to=100.0,
                              variable=self.ox_var, command=self._on_change)
        ox_slider.grid(row=row + 1, column=0, sticky="ew", pady=(0, 4))
        self.ox_label = ttk.Label(ctrl_frame, text=f"{self.cfg['offset_x']:.0f}")
        self.ox_label.grid(row=row + 1, column=1, padx=4)
        row += 2

        # offset Y
        ttk.Label(ctrl_frame, text="Offset Y").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.oy_var = tk.DoubleVar(value=self.cfg["offset_y"])
        oy_slider = ttk.Scale(ctrl_frame, from_=-100.0, to=100.0,
                              variable=self.oy_var, command=self._on_change)
        oy_slider.grid(row=row + 1, column=0, sticky="ew", pady=(0, 4))
        self.oy_label = ttk.Label(ctrl_frame, text=f"{self.cfg['offset_y']:.0f}")
        self.oy_label.grid(row=row + 1, column=1, padx=4)
        row += 2

        # colour buttons
        ttk.Separator(ctrl_frame, orient=tk.HORIZONTAL).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1

        ttk.Label(ctrl_frame, text="Colours", font=("", 10, "bold")).grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1

        self._color_row(ctrl_frame, row, "Head", "c_head")
        row += 1
        self._color_row(ctrl_frame, row, "Face", "c_face")
        row += 1
        self._color_row(ctrl_frame, row, "Eyes", "c_eye")
        row += 1

        # preset buttons
        ttk.Separator(ctrl_frame, orient=tk.HORIZONTAL).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1

        ttk.Label(ctrl_frame, text="Presets", font=("", 10, "bold")).grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1

        presets_frame = ttk.Frame(ctrl_frame)
        presets_frame.grid(row=row, column=0, columnspan=2, sticky="ew", pady=4)
        ttk.Button(presets_frame, text="Match claw size (3.8x)",
                   command=lambda: self._preset("claw_size")).pack(fill=tk.X, pady=1)
        ttk.Button(presets_frame, text="Default green",
                   command=lambda: self._preset("default")).pack(fill=tk.X, pady=1)
        ttk.Button(presets_frame, text="Dark mode",
                   command=lambda: self._preset("dark")).pack(fill=tk.X, pady=1)
        row += 1

        # info
        ttk.Separator(ctrl_frame, orient=tk.HORIZONTAL).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1

        ttk.Label(ctrl_frame, text="TRAE robot from trae-color.svg",
                  font=("", 8), foreground="#888888").grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1
        ttk.Label(ctrl_frame, text="viewBox: 0 0 24 24",
                  font=("", 8), foreground="#888888").grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1
        ttk.Label(ctrl_frame, text="Claw mascot: 92×78 px",
                  font=("", 8), foreground="#888888").grid(
            row=row, column=0, columnspan=2, sticky="w")

        ctrl_frame.grid_columnconfigure(0, weight=1)

    def _color_row(self, parent, row, label, key):
        """Add a colour row: label + swatch + entry."""
        f = ttk.Frame(parent)
        f.grid(row=row, column=0, columnspan=2, sticky="ew", pady=2)

        ttk.Label(f, text=label, width=6).pack(side=tk.LEFT)

        swatch = tk.Canvas(f, width=18, height=18, bg=self.cfg[key],
                           highlightthickness=1, highlightbackground="#555555")
        swatch.pack(side=tk.LEFT, padx=4)

        var = tk.StringVar(value=self.cfg[key])
        entry = ttk.Entry(f, textvariable=var, width=10)
        entry.pack(side=tk.LEFT)
        entry.bind("<Return>", lambda e, k=key, v=var, s=swatch: self._set_color(k, v.get(), s))
        entry.bind("<FocusOut>", lambda e, k=key, v=var, s=swatch: self._set_color(k, v.get(), s))

        # store for later
        if not hasattr(self, "_color_widgets"):
            self._color_widgets = {}
        self._color_widgets[key] = (swatch, var)

    def _set_color(self, key, value, swatch):
        """Apply a colour from the text entry."""
        try:
            # basic hex validation
            v = value.strip()
            if not v.startswith("#"):
                v = "#" + v
            if len(v) == 7:
                int(v[1:], 16)  # validate
                self.cfg[key] = v
                swatch.configure(bg=v)
                self._redraw()
        except (ValueError, IndexError):
            pass  # ignore invalid

    def _on_change(self, *_):
        """Slider callback — update labels and redraw."""
        self.cfg["scale"] = self.scale_var.get()
        self.cfg["offset_x"] = self.ox_var.get()
        self.cfg["offset_y"] = self.oy_var.get()

        self.scale_label.configure(text=f"{self.cfg['scale']:.1f}x")
        self.ox_label.configure(text=f"{self.cfg['offset_x']:.0f}")
        self.oy_label.configure(text=f"{self.cfg['offset_y']:.0f}")

        self._redraw()

    def _preset(self, name):
        """Apply a named preset."""
        if name == "claw_size":
            # 24*3.3=79.2, 20.541*3.3≈67.8 → fits within 80x68
            self.scale_var.set(3.3)
            self.ox_var.set(0)
            self.oy_var.set(0)
        elif name == "default":
            self.scale_var.set(3.3)
            self.ox_var.set(0)
            self.oy_var.set(0)
            self.cfg["c_head"] = "#32F08C"
            self.cfg["c_face"] = "#1A1A1A"
            self.cfg["c_eye"] = "#C8FFE0"
            self._sync_color_widgets()
        elif name == "dark":
            self.scale_var.set(3.3)
            self.ox_var.set(0)
            self.oy_var.set(0)
            self.cfg["c_head"] = "#32F08C"
            self.cfg["c_face"] = "#1A1A1A"
            self.cfg["c_eye"] = "#32F08C"
            self._sync_color_widgets()

        self._on_change()

    def _sync_color_widgets(self):
        """Push cfg colours back to the UI widgets."""
        if hasattr(self, "_color_widgets"):
            for key, (swatch, var) in self._color_widgets.items():
                var.set(self.cfg[key])
                swatch.configure(bg=self.cfg[key])

    # -- redraw ------------------------------------------------------------

    def _redraw(self):
        """Clear canvas and redraw everything."""
        self.canvas.delete("all")

        cfg = self.cfg
        s = cfg["scale"]
        ox, oy = cfg["offset_x"], cfg["offset_y"]

        # center in canvas
        canvas_w = self.canvas.winfo_width() or 600
        canvas_h = self.canvas.winfo_height() or 480
        svg_w = 24 * s
        svg_h = 20.541 * s
        base_ox = (canvas_w - svg_w) / 2
        base_oy = (canvas_h - svg_h) / 2
        robot_cfg = dict(cfg, offset_x=base_ox + ox, offset_y=base_oy + oy)

        # draw TRAE robot
        draw_trae_robot(self.canvas, robot_cfg)

        # draw claw reference to the right
        claw_ox = base_ox + svg_w + 40 + ox
        claw_oy = base_oy + (svg_h - CLAW_MASCOT_H) / 2 + oy
        draw_claw_mascot(self.canvas, claw_ox, claw_oy)

        # label
        label_y = base_oy + svg_h + 20
        self.canvas.create_text(
            canvas_w / 2 - 40, label_y,
            text="TRAE Robot",
            fill="#32F08C", font=("", 11, "bold")
        )
        claw_label_x = claw_ox + CLAW_MASCOT_W / 2
        self.canvas.create_text(
            claw_label_x, label_y,
            text="Original Claw (92×78)",
            fill="#B3451F", font=("", 11, "bold")
        )

    def run(self):
        self.root.bind("<Configure>", lambda e: self._redraw() if e.widget == self.root else None)
        self.root.mainloop()


if __name__ == "__main__":
    TraeRobotDebug().run()
