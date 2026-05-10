"""Desktop overlay window with TRAE robot character and jump animation.

Replaces the macOS CJOverlayView.m + CJAppDelegate.m window management
using tkinter Canvas (cross-platform).

TRAE robot geometry is derived from trae-color.svg, converted to
3.3x scale (80×68 px) macOS-style coordinates.
"""

import os
import random
import sys
import tkinter as tk

from cj_debug import dbg


# ---------- geometry constants -----------------------------------------------

WIN_W = 220
WIN_H = 320

PEDESTAL_W = 104
PEDESTAL_H = 132
PEDESTAL_Y = 34

# TRAE robot container (80x68 px at 3.3x SVG scale)
MASCOT_W = 80
MASCOT_H = 68

# --- TRAE robot part geometry (macOS coords: x from container left, ----------
#     y from container bottom) -------------------------------------------------

# Head polygon – points from trae-color.svg subpath 1, scaled 3.3x
HEAD_PTS_MAC = [
    (79.2,  0.0),    # bottom right  (SVG: 24, 20.541)
    (11.31, 0.0),    # notch bottom  (SVG: 3.428, 20.541)
    (11.31, 11.31),  # notch top     (SVG: 3.428, 17.115)
    (0.0,   11.31),  # left upper    (SVG: 0, 17.115)
    (0.0,   56.57),  # top left      (SVG: 0, 3.4)
    (79.2,  56.57),  # top right     (SVG: 24, 3.4)
]

# Face rectangle (SVG subpath 2, hole in head shape)
FACE_X_MAC = 11.31        # SVG: 3.428 * 3.3
FACE_Y_MAC = 11.31        # bottom of face  (SVG: 20.541-17.115)*3.3
FACE_W_MAC = 56.57        # SVG: 17.144 * 3.3
FACE_H_MAC = 33.95        # SVG: 10.288 * 3.3

# Left eye diamond (SVG subpath 3, scaled 3.3x, macOS y)
LEFT_EYE_PTS_MAC = [
    (39.60, 28.45),   # top    (SVG: 12.001, 11.919)
    (31.60, 20.45),   # right  (SVG:  9.576, 14.343)
    (23.60, 28.45),   # bottom (SVG:  7.152, 11.919)
    (31.60, 36.45),   # left   (SVG:  9.576,  9.495)
]

# Right eye diamond (SVG subpath 4, scaled 3.3x, macOS y)
RIGHT_EYE_PTS_MAC = [
    (62.23, 28.46),   # top    (SVG: 18.858, 11.918)
    (54.23, 20.46),   # right  (SVG: 16.434, 14.341)
    (46.23, 28.46),   # bottom (SVG: 14.009, 11.918)
    (54.23, 36.46),   # left   (SVG: 16.434,  9.493)
]

# Aura (golden glow around robot, macOS coords)
AURA_W = 72
AURA_H = 72
AURA_X = 4
AURA_Y = -8

# Pulse ring
RING_W = 90
RING_H = 90
RING_X = -5
RING_Y = -17

# Shadow
SHADOW_W = 62
SHADOW_H = 14
SHADOW_Y = 28

# Message bubble
MSG_BG_W = 172
MSG_BG_H = 22
MSG_BG_Y = 8

# USB
USB_W = 18
USB_H = 22
USB_PLUG_W = 7
USB_PLUG_H = 12

# idle / jump / waiting offsets relative to pedestal top
IDLE_OFFSET = -30      # mascot center Y relative to pedestal max Y
WAITING_OFFSET = 2
JUMP_OFFSET = 50

# animation timing
JUMP_DURATION = 0.82  # seconds
FPS = 60

# ---------- colours ----------------------------------------------------------

C_PEDESTAL = "#91999E"
C_PEDESTAL_FACE = "#C9CFD6"
C_PEDESTAL_BUTTON = "#B5B9BF"
C_PEDESTAL_BUTTON_BORDER = "#FFFFFF"
C_PEDESTAL_GLOW = "#F58529"   # orange pedestal glow during jump

C_USB_BODY = "#ABADB3"
C_USB_PLUG = "#575C63"

# TRAE robot colours (always green, no jump colour change)
C_HEAD = "#32F08C"
C_FACE = "#1A1A1A"
C_EYE = "#32F08C"

C_SHADOW = "#000000"
C_MSG_BG = "#000000"
C_MSG_FG = "#FFFFFF"

C_AURA = "#FFD447"           # golden aura
C_RING = "#FFF29E"           # pulse ring

# transparent-colour key for borderless window
TRANS_KEY = "gray99"

# ---------- spinner verb list ------------------------------------------------

def _get_verbs_path():
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, "spinner_verbs_filtered.txt")
    return os.path.join(os.path.dirname(__file__), "spinner_verbs_filtered.txt")

_VERBS_PATH = _get_verbs_path()

def _load_spinner_verbs():
    try:
        with open(_VERBS_PATH, "r", encoding="utf-8") as f:
            verbs = [line.strip() for line in f if line.strip()]
        if verbs:
            return verbs
    except (OSError, IOError):
        pass
    return ["Working..."]

SPINNER_VERBS = _load_spinner_verbs()


# ---------- overlay window ---------------------------------------------------

class ClawOverlay:
    def __init__(self, on_activate=None, offset_x=0, offset_y=0, has_offset=False):
        self._on_activate = on_activate
        self._offset_x = offset_x
        self._offset_y = offset_y
        self._has_offset = has_offset

        self._anim_timer = None
        self._auto_reset_timer = None
        self._anim_data = None
        self._state_message = "目前无任务执行"

        self._make_window()

    # -- window creation ---------------------------------------------------

    def _make_window(self):
        self.root = tk.Toplevel()
        self.root.overrideredirect(True)
        self.root.geometry(f"{WIN_W}x{WIN_H}+{self._default_x()}+{self._default_y()}")
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", TRANS_KEY)

        self.canvas = tk.Canvas(
            self.root,
            width=WIN_W,
            height=WIN_H,
            bg=TRANS_KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()

        self._create_shapes()
        self._place_idle()

        # bindings
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self._drag_start_mouse = None
        self._drag_start_origin = None
        self._did_drag = False
        self._drag_threshold = 3  # px

        # keep window on top when screen layout changes
        self.root.bind("<FocusIn>", lambda e: self.root.attributes("-topmost", True))

    def _default_x(self):
        sw = self.root.winfo_screenwidth()
        x = sw - WIN_W - 24 + self._offset_x
        return max(0, min(x, sw - WIN_W))

    def _default_y(self):
        sh = self.root.winfo_screenheight()
        y = sh - WIN_H - 48 + self._offset_y  # ~taskbar height on Windows
        return max(0, min(y, sh - WIN_H))

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)

    def hide(self):
        self.root.withdraw()

    def destroy(self):
        self._cancel_animation("jump")
        self._cancel_animation("reset")
        self._cancel_auto_reset()
        if self.root:
            self.root.destroy()

    # -- shape creation ----------------------------------------------------

    def _create_shapes(self):
        c = self.canvas
        self._tagged = set()

        # shadow
        self._shadow = c.create_oval(0, 0, SHADOW_W, SHADOW_H,
                                     fill="", outline="", tags="shadow")
        self._tagged.add("shadow")

        # pedestal
        self._pedestal = c.create_rectangle(0, 0, PEDESTAL_W, PEDESTAL_H,
                                            fill=C_PEDESTAL, outline="", tags="pedestal")
        # pedestal face (lighter left strip)
        self._pedestal_face = c.create_rectangle(0, 0, 28, PEDESTAL_H,
                                                 fill=C_PEDESTAL_FACE, outline="", tags="pedestal")
        # pedestal glow (hidden in idle)
        gw = 54
        gh = 8
        self._pedestal_glow = c.create_rectangle(0, 0, gw, gh,
                                                 fill=C_PEDESTAL_GLOW, outline="", tags="glow")
        # pedestal button
        self._pedestal_button = c.create_rectangle(0, 0, 15, 15,
                                                   fill=C_PEDESTAL_BUTTON, outline=C_PEDESTAL_BUTTON_BORDER,
                                                   tags="pedestal")
        self._tagged.update(["pedestal", "glow"])

        # USB
        self._usb = c.create_rectangle(0, 0, USB_W, USB_H,
                                       fill=C_USB_BODY, outline="", tags="usb")
        self._usb_plug = c.create_rectangle(0, 0, USB_PLUG_W, USB_PLUG_H,
                                            fill=C_USB_PLUG, outline="", tags="usb")
        self._tagged.update(["usb"])

        # --- TRAE robot shapes ---

        # aura (golden glow, hidden in idle)
        self._aura = c.create_oval(0, 0, AURA_W, AURA_H,
                                   fill=C_AURA, outline="", tags="mascot")
        self._tagged.add("mascot")

        # ring (pulse ring, hidden in idle)
        self._ring = c.create_oval(0, 0, RING_W, RING_H,
                                   fill="", outline=C_RING, width=3, tags="mascot")

        # head (green polygon)
        self._head = c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                                      fill=C_HEAD, outline="", tags="mascot")

        # face (dark rectangle on top of head)
        self._face = c.create_rectangle(0, 0, 0, 0,
                                        fill=C_FACE, outline="", tags="mascot")

        # left eye (green diamond on face)
        self._eye_left = c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0,
                                          fill=C_EYE, outline="", tags="mascot")

        # right eye (green diamond on face)
        self._eye_right = c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0,
                                           fill=C_EYE, outline="", tags="mascot")

        # message
        self._msg_bg = c.create_rectangle(0, 0, MSG_BG_W, MSG_BG_H,
                                          fill=C_MSG_BG, outline="", tags="msg")
        self._msg_text = c.create_text(MSG_BG_W // 2, MSG_BG_H // 2,
                                       text="目前无任务执行",
                                       fill=C_MSG_FG, font=("", 10), tags="msg")
        self._tagged.add("msg")

        # hide glow effects at idle
        self._set_glow_state(0.0)

    # -- coordinate system ---------------------------------------------------
    # The original macOS code uses a bottom-left origin (y increases upward).
    # tkinter uses top-left origin (y increases downward).
    # All internal calculations stay in macOS space; _mac2tk_* helpers flip
    # values to tkinter when talking to the Canvas.

    def _mac2tk_y(self, mac_y):
        """Convert a macOS y (distance from window bottom) to tkinter y."""
        return WIN_H - mac_y

    def _mac2tk_rect_y(self, mac_y, height):
        """Convert a macOS rect origin.y to tkinter rect top y."""
        return WIN_H - mac_y - height

    # -- layout ------------------------------------------------------------

    def _center_x(self):
        return WIN_W / 2.0

    def _pedestal_x(self):
        return self._center_x() - PEDESTAL_W / 2.0

    # ---------- all these are macOS coordinates (measured from bottom) -----

    def _pedestal_bottom_mac(self):
        return PEDESTAL_Y

    def _pedestal_top_mac(self):
        return PEDESTAL_Y + PEDESTAL_H

    def _mascot_origin_x(self):
        return self._center_x() - MASCOT_W / 2.0

    def _mascot_idle_y_mac(self):
        return self._pedestal_top_mac() + IDLE_OFFSET

    def _mascot_waiting_y_mac(self):
        return self._pedestal_top_mac() + WAITING_OFFSET

    def _mascot_jump_y_mac(self):
        return self._pedestal_top_mac() + JUMP_OFFSET

    def _current_mascot_y_mac(self):
        """Read current mascot Y (macOS space) from the face rectangle.

        face_top_tk = WIN_H - mascot_y_mac - 11.3
        → mascot_y_mac = WIN_H - face_top_tk - 11.3
        """
        coords = self.canvas.coords(self._face)
        face_top_tk = coords[1]
        return WIN_H - face_top_tk - 11.3

    def _place_idle(self):
        self._place_static(self._mascot_idle_y_mac())
        self._set_glow_state(0.0)
        self._set_aura_ring_state(0.0, 1.0, 0.0, 1.0)
        self._set_shadow(1.0, 0.18)

    def _place_static(self, mascot_y_mac):
        """Layout all elements. Coordinates in macOS space (y from bottom)
        are flipped to tkinter space (y from top) before setting on Canvas."""
        c = self.canvas
        cx = self._center_x()
        px = self._pedestal_x()

        # pedestal
        ped_tk_y = self._mac2tk_rect_y(PEDESTAL_Y, PEDESTAL_H)
        c.coords(self._pedestal, px, ped_tk_y, px + PEDESTAL_W, ped_tk_y + PEDESTAL_H)
        c.coords(self._pedestal_face, px, ped_tk_y, px + 28, ped_tk_y + PEDESTAL_H)
        gw, gh = 54, 8
        gx = px + (PEDESTAL_W - gw) / 2.0
        gy = self._mac2tk_rect_y(self._pedestal_top_mac() - 6, gh)
        c.coords(self._pedestal_glow, gx, gy, gx + gw, gy + gh)
        # button
        btn_mac_y = PEDESTAL_Y + 14
        btn_tk_y = self._mac2tk_rect_y(btn_mac_y, 15)
        c.coords(self._pedestal_button, px + 14, btn_tk_y, px + 29, btn_tk_y + 15)

        # shadow
        sw_x = cx - SHADOW_W / 2.0
        sw_tk_y = self._mac2tk_rect_y(SHADOW_Y, SHADOW_H)
        c.coords(self._shadow, sw_x, sw_tk_y, sw_x + SHADOW_W, sw_tk_y + SHADOW_H)

        # USB
        usb_mac_bottom = PEDESTAL_Y + 16
        usb_x = px + PEDESTAL_W - 4
        usb_tk_y = self._mac2tk_rect_y(usb_mac_bottom, USB_H)
        c.coords(self._usb, usb_x, usb_tk_y, usb_x + USB_W, usb_tk_y + USB_H)
        plug_mac_bottom = usb_mac_bottom + 5
        plug_tk_y = self._mac2tk_rect_y(plug_mac_bottom, USB_PLUG_H)
        c.coords(self._usb_plug, usb_x - 5, plug_tk_y,
                 usb_x - 5 + USB_PLUG_W, plug_tk_y + USB_PLUG_H)

        # mascot container: macOS center y = mascot_y_mac
        mx = self._mascot_origin_x()
        mascot_top_tk = WIN_H - (mascot_y_mac + MASCOT_H / 2.0)

        # helper: mac_y (distance from container bottom) → tkinter y
        def _sub_tk_y(mac_sub_y, h):
            return mascot_top_tk + (MASCOT_H - (mac_sub_y + h))

        # aura
        c.coords(self._aura,
                 mx + AURA_X, _sub_tk_y(AURA_Y, AURA_H),
                 mx + AURA_X + AURA_W, _sub_tk_y(AURA_Y, AURA_H) + AURA_H)

        # ring
        c.coords(self._ring,
                 mx + RING_X, _sub_tk_y(RING_Y, RING_H),
                 mx + RING_X + RING_W, _sub_tk_y(RING_Y, RING_H) + RING_H)

        # head polygon
        head_flat = []
        for hx, hy in HEAD_PTS_MAC:
            head_flat.extend((mx + hx, _sub_tk_y(hy, 0)))
        c.coords(self._head, *head_flat)

        # face rectangle
        fy = _sub_tk_y(FACE_Y_MAC, FACE_H_MAC)
        c.coords(self._face,
                 mx + FACE_X_MAC, fy,
                 mx + FACE_X_MAC + FACE_W_MAC, fy + FACE_H_MAC)

        # left eye
        le_flat = []
        for ex, ey in LEFT_EYE_PTS_MAC:
            le_flat.extend((mx + ex, _sub_tk_y(ey, 0)))
        c.coords(self._eye_left, *le_flat)

        # right eye
        re_flat = []
        for ex, ey in RIGHT_EYE_PTS_MAC:
            re_flat.extend((mx + ex, _sub_tk_y(ey, 0)))
        c.coords(self._eye_right, *re_flat)

        # message
        msg_x = cx - MSG_BG_W / 2.0
        msg_tk_y = self._mac2tk_rect_y(MSG_BG_Y, MSG_BG_H)
        c.coords(self._msg_bg, msg_x, msg_tk_y, msg_x + MSG_BG_W, msg_tk_y + MSG_BG_H)
        c.coords(self._msg_text, msg_x + MSG_BG_W / 2.0, msg_tk_y + MSG_BG_H / 2.0)

    # -- visual effects ----------------------------------------------------

    def _set_shadow(self, scale_x, opacity):
        """Approximate shadow: scale width and change opacity via fill colour."""
        cx = self._center_x()
        base_w = SHADOW_W
        new_w = base_w * scale_x
        sx = cx - new_w / 2.0
        sy = self._mac2tk_rect_y(SHADOW_Y, SHADOW_H)
        self.canvas.coords(self._shadow, sx, sy, sx + new_w, sy + SHADOW_H)
        if opacity < 0.1:
            self.canvas.itemconfig(self._shadow, fill="", outline="")
        else:
            v = int(255 * (1.0 - opacity * 0.8))
            c = f"#{v:02x}{v:02x}{v:02x}"
            self.canvas.itemconfig(self._shadow, fill=c, outline="")

    def _set_glow_state(self, opacity):
        if opacity < 0.01:
            self.canvas.itemconfig(self._pedestal_glow, state="hidden")
        else:
            self.canvas.itemconfig(self._pedestal_glow, state="normal")

    def _set_aura_ring_state(self, aura_opacity, aura_scale, ring_opacity, ring_scale):
        """Show/hide aura and ring based on opacity thresholds, adjusting scale."""
        # aura
        if aura_opacity < 0.01:
            self.canvas.itemconfig(self._aura, state="hidden")
        else:
            self.canvas.itemconfig(self._aura, state="normal")
            self._scale_aura(aura_scale)

        # ring
        if ring_opacity < 0.01:
            self.canvas.itemconfig(self._ring, state="hidden")
        else:
            self.canvas.itemconfig(self._ring, state="normal")
            self._scale_ring(ring_scale)

    def _scale_aura(self, scale):
        mx = self._mascot_origin_x()
        my_mac = self._current_mascot_y_mac()
        mascot_top_tk = WIN_H - (my_mac + MASCOT_H / 2.0)
        aura_mac_bottom = my_mac - MASCOT_H / 2.0 + AURA_Y
        aura_mac_center_y = aura_mac_bottom + AURA_H / 2.0
        aura_tk_center_y = WIN_H - aura_mac_center_y
        orig_cx = mx + AURA_X + AURA_W / 2.0
        hw = (AURA_W * scale) / 2.0
        hh = (AURA_H * scale) / 2.0
        self.canvas.coords(self._aura,
                           orig_cx - hw, aura_tk_center_y - hh,
                           orig_cx + hw, aura_tk_center_y + hh)

    def _scale_ring(self, scale):
        mx = self._mascot_origin_x()
        my_mac = self._current_mascot_y_mac()
        ring_mac_bottom = my_mac - MASCOT_H / 2.0 + RING_Y
        ring_mac_center_y = ring_mac_bottom + RING_H / 2.0
        ring_tk_center_y = WIN_H - ring_mac_center_y
        orig_cx = mx + RING_X + RING_W / 2.0
        hw = (RING_W * scale) / 2.0
        hh = (RING_H * scale) / 2.0
        self.canvas.coords(self._ring,
                           orig_cx - hw, ring_tk_center_y - hh,
                           orig_cx + hw, ring_tk_center_y + hh)

    # ---------- animation -------------------------------------------------

    # -- state machine -----------------------------------------------------

    def set_working(self):
        """Show a random spinner verb without animation."""
        dbg("overlay", "set_working")
        verb = random.choice(SPINNER_VERBS)
        if verb and verb[-1] not in "?!.'\"":
            verb += "..."
        self._state_message = verb
        self.reset_to_idle(verb)

    def set_waiting_user(self, notification_msg=""):
        """Jump animation then show 等待用户操作."""
        dbg("overlay", "set_waiting_user msg=%s", notification_msg[:30] if notification_msg else "")
        self._state_message = "等待用户操作"
        self._play_jump(notification_msg or "Claude needs your input")

    def set_completed(self):
        """Jump animation then show 目前无任务执行."""
        self._state_message = "目前无任务执行"
        self._play_jump("当前任务完成！")

    def set_idle(self):
        """Show 目前无任务执行 without animation."""
        self._state_message = "目前无任务执行"
        self.reset_to_idle()

    def _play_jump(self, message):
        """Internal: start jump animation. Uses _state_message for settle."""
        dbg("overlay", "_play_jump start msg=%s", message[:30] if message else "")
        self._cancel_animation("jump")
        self._cancel_animation("reset")
        self._cancel_auto_reset()
        self._set_message(message)
        self.show()

        start_y = self._current_mascot_y_mac()
        jump_y = self._mascot_jump_y_mac()
        waiting_y = self._mascot_waiting_y_mac()

        total_frames = int(JUMP_DURATION * FPS)
        self._anim_data = {
            "type": "jump",
            "frame": 0,
            "total": total_frames,
            "start_y": start_y,
            "jump_y": jump_y,
            "waiting_y": waiting_y,
            "interval": int(1000.0 / FPS),
        }
        self._anim_step()

    def _anim_step(self):
        data = self._anim_data
        if data is None:
            return

        frame = data["frame"]
        total = data["total"]
        t = frame / total if total > 0 else 1.0

        if data["type"] == "jump":
            self._jump_frame(t)
        elif data["type"] == "reset":
            self._reset_frame(t)

        data["frame"] += 1
        if frame < total:
            self._anim_timer = self.root.after(data["interval"], self._anim_step)
        else:
            if data["type"] == "jump":
                self._jump_finish()
            elif data["type"] == "reset":
                self._reset_finish()

    def _jump_frame(self, t):
        """One frame of the jump animation (t in 0..1)."""
        start_y = self._anim_data["start_y"]
        jump_y = self._anim_data["jump_y"]
        waiting_y = self._anim_data["waiting_y"]

        # position: keyTimes [0, 0.42, 1.0]
        if t < 0.42:
            pt = t / 0.42
            eased = 1.0 - (1.0 - pt) ** 3  # ease-out
            y = start_y + (jump_y - start_y) * eased
        else:
            pt = (t - 0.42) / 0.58
            eased = pt ** 2  # ease-in approx
            y = jump_y + (waiting_y - jump_y) * eased

        self._place_static(y)

        # shadow scale: 1.0 → 0.76 → 1.02 (same keyTimes)
        if t < 0.42:
            ss = 1.0 + (0.76 - 1.0) * (t / 0.42)
        else:
            ss = 0.76 + (1.02 - 0.76) * ((t - 0.42) / 0.58)
        # shadow opacity: 0.18 → 0.08 → 0.18
        so = 0.18 + (0.08 - 0.18) * min(t / 0.42, 1.0) if t < 0.42 else 0.08 + (0.18 - 0.08) * ((t - 0.42) / 0.58)
        self._set_shadow(ss, so)

        # pedestal glow: 0 → 1 → 0 (fades out during descent, eased)
        if t < 0.42:
            go = t / 0.42
        else:
            pt = (t - 0.42) / 0.58
            go = 1.0 + (0.0 - 1.0) * (pt ** 2)  # ease-in: slow fade-out
        self._set_glow_state(go)

        # aura opacity: 0 → 0.95 → 0 (fades out during descent, eased)
        if t < 0.42:
            ao = (t / 0.42) * 0.95
        else:
            pt = (t - 0.42) / 0.58
            ao = 0.95 + (0.0 - 0.95) * (pt ** 2)  # ease-in: slow fade-out
        # aura scale: 0.78 → 1.18 → 0 (shrinks during descent, eased)
        if t < 0.42:
            asc = 0.78 + (1.18 - 0.78) * (t / 0.42)
        else:
            pt = (t - 0.42) / 0.58
            asc = 1.18 + (0.0 - 1.18) * (pt ** 2)  # ease-in: slow shrink
        self._set_aura_ring_state(ao, asc, 0.0, 1.0)

        # ring opacity: 0 → 0.82 → 0  (keyTimes [0, 0.38, 1.0])
        if t < 0.38:
            ro = (t / 0.38) * 0.82
        else:
            ro = 0.82 * (1.0 - (t - 0.38) / 0.62)
        # ring scale: 0.72 → 1.0 → 1.34 (keyTimes [0, 0.36, 1.0])
        if t < 0.36:
            rsc = 0.72 + (1.0 - 0.72) * (t / 0.36)
        else:
            rsc = 1.0 + (1.34 - 1.0) * ((t - 0.36) / 0.64)
        self._set_aura_ring_state(ao, asc, ro, rsc)

        # Note: TRAE robot stays green throughout — no body colour interpolation.

    def _jump_finish(self):
        self._anim_data = None
        self.reset_to_idle(self._state_message)

    # -- reset -------------------------------------------------------------

    def reset_to_idle(self, message="目前无任务执行"):
        self._cancel_animation("jump")
        self._cancel_animation("reset")
        self._cancel_auto_reset()
        self._set_message(message)

        start_y = self._current_mascot_y_mac()
        idle_y = self._mascot_idle_y_mac()

        # If already at idle position, just update message — no animation
        if abs(start_y - idle_y) < 1.0:
            return

        total_frames = int(0.28 * FPS)  # 280ms settle
        self._anim_data = {
            "type": "reset",
            "frame": 0,
            "total": total_frames,
            "start_y": start_y,
            "idle_y": idle_y,
            "interval": int(1000.0 / FPS),
            "start_glow": 0.0,
            "start_aura": 0.0,
        }
        self._anim_step()

    def _reset_frame(self, t):
        start_y = self._anim_data["start_y"]
        idle_y = self._anim_data["idle_y"]
        eased = 1.0 - (1.0 - t) ** 2  # ease-out
        y = start_y + (idle_y - start_y) * eased
        self._place_static(y)

        # fade glow, aura
        sg = self._anim_data.get("start_glow", 0.28)
        sa = self._anim_data.get("start_aura", 0.26)
        self._set_glow_state(sg * (1.0 - t))
        self._set_aura_ring_state(sa * (1.0 - t), 1.0, 0.0, 1.0)

        # shadow back to idle
        self._set_shadow(1.0, 0.18)

        # Note: TRAE robot stays green — no colour interpolation needed.

    def _reset_finish(self):
        self._place_idle()
        self._anim_data = None

    # -- utilities ---------------------------------------------------------

    def _set_message(self, text):
        if not text:
            text = "Claude Code is ready"
        if len(text) > 56:
            text = text[:53] + "..."
        self.canvas.itemconfig(self._msg_text, text=text)

    def _cancel_animation(self, typ):
        if self._anim_data and self._anim_data.get("type") == typ:
            self._anim_data = None
        if self._anim_timer:
            self.root.after_cancel(self._anim_timer)
            self._anim_timer = None

    def _cancel_auto_reset(self):
        if self._auto_reset_timer:
            self.root.after_cancel(self._auto_reset_timer)
            self._auto_reset_timer = None

    # -- drag --------------------------------------------------------------

    def _on_click(self, event):
        self._drag_start_mouse = (event.x_root, event.y_root)
        self._drag_start_origin = (self.root.winfo_x(), self.root.winfo_y())
        self._did_drag = False

    def _on_drag(self, event):
        if self._drag_start_mouse is None:
            return
        dx = event.x_root - self._drag_start_mouse[0]
        dy = event.y_root - self._drag_start_mouse[1]
        if abs(dx) > self._drag_threshold or abs(dy) > self._drag_threshold:
            self._did_drag = True
        nx = self._drag_start_origin[0] + dx
        ny = self._drag_start_origin[1] + dy
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        nx = max(0, min(nx, sw - WIN_W))
        ny = max(0, min(ny, sh - WIN_H))
        self.root.geometry(f"+{nx}+{ny}")

    def _on_release(self, event):
        if not self._did_drag and self._on_activate:
            self._on_activate()
        self._drag_start_mouse = None
        self._drag_start_origin = None
        self._did_drag = False

    # -- offset for persistence -------------------------------------------

    def get_offset(self):
        """Return (offset_x, offset_y) relative to default bottom-right."""
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        default_x = sw - WIN_W - 24
        default_y = sh - WIN_H - 48
        cur_x = self.root.winfo_x()
        cur_y = self.root.winfo_y()
        return (cur_x - default_x, cur_y - default_y)
