#!/usr/bin/env python3
"""
Nanolink enclosure generator (FreeCAD).

Creates a two-part 3D-printable enclosure for the Nanolink PCB:
  - Enclosure_Base: open-top box with four standoffs + locating pins that fit
    the PCB mounting holes, connector notches and snap-fit pockets.
  - Enclosure_Lid: snap-fit lid with a J1 pin slot and four pressing bosses
    aligned with the PCB holes to clamp the board onto the base standoffs.

The coordinate system matches Mechanical/Nanolink.FCStd:
  PCB outline: X 4..44 mm, Y 4..24 mm, board bottom at Z = 0.

Run headless:
  freecadcmd Mechanical/Nanolink_Enclosure.py

Or open this file in FreeCAD's Python console:
  exec(open('Mechanical/Nanolink_Enclosure.py').read())
"""

import os

import FreeCAD as App
import Part
from FreeCAD import Vector

# ---------------------------------------------------------------------------
# PCB reference (from nanolink.kicad_pcb and Mechanical/Nanolink.FCStd)
# ---------------------------------------------------------------------------
CX, CY = 24.0, 14.0          # PCB centre in the assembly document
PCB_W, PCB_D, PCB_T = 40.0, 20.0, 1.66
PCB_Z0 = 0.0                 # PCB bottom
PCB_R = 1.5                  # PCB corner radius
PCB_HOLE_D = 2.1             # mounting hole diameter
PCB_TOP_Z = PCB_Z0 + PCB_T

# Mounting holes H1..H4, relative to PCB centre in KiCad coordinates (Y down).
HOLES_KICAD_REL = [
    (-17.9, -7.9),  # H1
    (-17.9,  7.9),  # H2
    ( 17.9,  7.8),  # H3
    ( 17.9, -7.9),  # H4
]
HOLES = [(CX + dx, CY - dy) for dx, dy in HOLES_KICAD_REL]

# Connector openings (from the 3D models in Mechanical/Nanolink.FCStd)
# J2 USB-C: body Y 9.53..18.47, Z 0.75..4.91.
# The mating cable overmold is ~12.5 mm wide and ~6.7 mm tall when the plug is
# fully seated, so the wall notch must clear it laterally and at the bottom.
USB_W = 13.0
USB_Z0 = PCB_Z0 - 0.7
# J3 1x04 horizontal header: body Y 8.92..19.08, Z -1.40..4.14
J3_W = 10.4
J3_Z0 = PCB_Z0 + 0.5

# J1 vertical 1x03 header (pins at X = 30.46 / 33.00 / 35.54, Y = 6.90).
# Header plastic ends at Z ~= 4.91; pins reach Z ~= 10.14.
J1_CX, J1_CY = 33.0, 6.9
PIN_SLOT_W = 7.6             # X span of lid opening around the 3 pins
PIN_SLOT_D = 2.6             # Y span of lid opening
PIN_SLOT_R = 0.9             # rounded slot corners

# ---------------------------------------------------------------------------
# Enclosure parameters
# ---------------------------------------------------------------------------
CLEAR = 0.5                  # PCB-to-wall clearance
WALL = 2.0                   # side wall thickness
FLOOR = 2.0                  # bottom thickness
STANDOFF_H = 2.5             # floor top -> PCB bottom
STANDOFF_D = 4.0             # standoff outer diameter
PIN_D = 1.8                  # locating pin into PCB hole (hole is 2.1 mm)
PIN_TOP_Z = 1.2              # pin stops inside PCB thickness (top is 1.66 mm)
CAVITY_H = 9.0               # floor top -> top of base (clears USB/J3)
BASE_H = FLOOR + CAVITY_H

LID_T = 2.0                  # lid plate thickness
LID_LIP_H = 1.0              # lip depth inside the base (clears USB top)
LID_CLEAR = 0.2              # lip-to-wall clearance
LID_LIP_WALL = 1.5           # lip wall thickness
PRESS_D = 3.2                # lid pressing boss diameter over each hole
PRESS_Z0 = PCB_TOP_Z         # boss face touches PCB top

# Flush snap-fit clips embedded in the front/back side walls.
SNAP_X = (12.0, 36.0)        # clip centre positions along X
SNAP_W = 7.0                 # arm width
SNAP_ARM_T = 0.8             # cantilever arm thickness (Y)
SNAP_CHANNEL_DEPTH = 0.85    # recessed channel depth in base wall
SNAP_INSERT = 0.30           # hook engagement beyond channel back
SNAP_GROOVE_DEPTH = 0.35     # wall pocket depth (0.05 clearance behind hook)
SNAP_GROOVE_EXTRA_W = 0.4    # total X clearance of pocket vs. hook
SNAP_ARM_Z0 = 0.70           # bottom of cantilever arm
SNAP_HOOK_Z0 = 0.70          # hook lower edge at arm
SNAP_HOOK_Z1 = 1.70          # hook top face (catches pocket ceiling)
SNAP_TIP_Z0 = 1.35           # start of lead-in chamfer at hook tip
SNAP_GROOVE_Z0 = 0.60        # wall pocket bottom
SNAP_GROOVE_Z1 = 1.75        # wall pocket ceiling (0.05 above hook)
SNAP_CHANNEL_Z0 = 0.50       # channel bottom (arm ends 0.2 above it)
SNAP_ARM_TOP_OVERLAP = 0.2   # arm extension into lid plate for a solid fuse

OUTER_R = 4.0
INNER_R = 2.0

INNER_W = PCB_W + 2 * CLEAR
INNER_D = PCB_D + 2 * CLEAR
OUTER_W = INNER_W + 2 * WALL
OUTER_D = INNER_D + 2 * WALL

Z_BASE_BOT = PCB_Z0 - STANDOFF_H - FLOOR
Z_FLOOR_TOP = PCB_Z0 - STANDOFF_H
Z_BASE_TOP = Z_BASE_BOT + BASE_H
Z_LID_TOP = Z_BASE_TOP + LID_T

if "__file__" in globals():
    OUT_DIR = os.path.dirname(os.path.abspath(__file__))
else:
    # FreeCADCmd -c / GUI console execution does not define __file__.
    candidate = os.path.join(os.getcwd(), "Mechanical")
    OUT_DIR = candidate if os.path.isdir(candidate) else os.getcwd()
DOC_PATH = os.path.join(OUT_DIR, "Nanolink_Enclosure.FCStd")
STEP_PATH = os.path.join(OUT_DIR, "Nanolink_Enclosure.step")
BASE_STEP = os.path.join(OUT_DIR, "Enclosure_Base.step")
LID_STEP = os.path.join(OUT_DIR, "Enclosure_Lid.step")
BASE_STL = os.path.join(OUT_DIR, "Enclosure_Base.stl")
LID_STL = os.path.join(OUT_DIR, "Enclosure_Lid.stl")


def rounded_box(dx, dy, dz, radius, cx, cy, z0):
    """Box with rounded vertical edges."""
    b = Part.makeBox(dx, dy, dz, Vector(cx - dx / 2, cy - dy / 2, z0))
    edges = [
        e for e in b.Edges
        if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-6
        and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-6
    ]
    return b.makeFillet(radius, edges)


def box(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box from two corners."""
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def prism_along_x(x0, x1, yz_points):
    """Extrude a closed polygon given as (Y, Z) points along the X axis."""
    pts = [Vector(x0, y, z) for y, z in yz_points]
    wire = Part.makePolygon(pts + [pts[0]])
    return Part.Face(wire).extrude(Vector(x1 - x0, 0, 0))


def build_pcb():
    pcb = rounded_box(PCB_W, PCB_D, PCB_T, PCB_R, CX, CY, PCB_Z0)
    for hx, hy in HOLES:
        hole = Part.makeCylinder(
            PCB_HOLE_D / 2, PCB_T + 2.0,
            Vector(hx, hy, PCB_Z0 - 1.0), Vector(0, 0, 1),
        )
        pcb = pcb.cut(hole)
    return pcb


def build_base():
    outer = rounded_box(OUTER_W, OUTER_D, BASE_H, OUTER_R, CX, CY, Z_BASE_BOT)
    inner = rounded_box(INNER_W, INNER_D, CAVITY_H, INNER_R, CX, CY, Z_FLOOR_TOP)
    base = outer.cut(inner)

    x_out_min = CX - OUTER_W / 2
    x_in_min = CX - INNER_W / 2
    x_in_max = CX + INNER_W / 2
    x_out_max = CX + OUTER_W / 2

    # USB-C (J2) and J3 notches, open at the top so the PCB can be lowered in.
    usb_notch = box(
        x_out_min - 1.0, x_in_min,
        CY - USB_W / 2, CY + USB_W / 2,
        USB_Z0, Z_BASE_TOP + 1.0,
    )
    j3_notch = box(
        x_in_max, x_out_max + 1.0,
        CY - J3_W / 2, CY + J3_W / 2,
        J3_Z0, Z_BASE_TOP + 1.0,
    )
    base = base.cut(usb_notch).cut(j3_notch)

    # Recessed channels and snap pockets in the front/back outer walls.
    # The lid clip arms sit flush in these channels when the box is closed.
    front_y = CY - OUTER_D / 2
    back_y = CY + OUTER_D / 2
    groove_w = SNAP_W + SNAP_GROOVE_EXTRA_W
    for xc in SNAP_X:
        x0, x1 = xc - groove_w / 2, xc + groove_w / 2
        front_channel = box(
            x0, x1, front_y - 1.0, front_y + SNAP_CHANNEL_DEPTH,
            SNAP_CHANNEL_Z0, Z_BASE_TOP + 1.0,
        )
        back_channel = box(
            x0, x1, back_y - SNAP_CHANNEL_DEPTH, back_y + 1.0,
            SNAP_CHANNEL_Z0, Z_BASE_TOP + 1.0,
        )
        front_pocket = box(
            x0, x1, front_y + SNAP_CHANNEL_DEPTH,
            front_y + SNAP_CHANNEL_DEPTH + SNAP_GROOVE_DEPTH,
            SNAP_GROOVE_Z0, SNAP_GROOVE_Z1,
        )
        back_pocket = box(
            x0, x1, back_y - SNAP_CHANNEL_DEPTH - SNAP_GROOVE_DEPTH,
            back_y - SNAP_CHANNEL_DEPTH,
            SNAP_GROOVE_Z0, SNAP_GROOVE_Z1,
        )
        base = base.cut(front_channel).cut(back_channel)
        base = base.cut(front_pocket).cut(back_pocket)

    # Standoffs support the PCB bottom; pins enter the four PCB holes.
    for hx, hy in HOLES:
        standoff = Part.makeCylinder(
            STANDOFF_D / 2, STANDOFF_H + 0.5,
            Vector(hx, hy, Z_FLOOR_TOP - 0.5), Vector(0, 0, 1),
        )
        pin = Part.makeCylinder(
            PIN_D / 2, PIN_TOP_Z - (Z_FLOOR_TOP - 0.5),
            Vector(hx, hy, Z_FLOOR_TOP - 0.5), Vector(0, 0, 1),
        )
        base = base.fuse(standoff).fuse(pin)

    return base


def build_snap_clip(xc):
    """Front-side clip, flush in the base wall channel; mirror for the back."""
    x0, x1 = xc - SNAP_W / 2, xc + SNAP_W / 2
    wall_y = CY - OUTER_D / 2
    arm_y_outer = wall_y
    arm_y_inner = wall_y + SNAP_ARM_T
    tip_y = wall_y + SNAP_CHANNEL_DEPTH + SNAP_INSERT

    arm = box(
        x0, x1, arm_y_outer, arm_y_inner,
        SNAP_ARM_Z0, Z_BASE_TOP + SNAP_ARM_TOP_OVERLAP,
    )
    hook_pts = [
        (arm_y_inner, SNAP_HOOK_Z0),
        (arm_y_inner, SNAP_HOOK_Z1),
        (tip_y, SNAP_HOOK_Z1),
        (tip_y, SNAP_TIP_Z0),
    ]
    hook = prism_along_x(x0, x1, hook_pts)
    return arm.fuse(hook)


def build_lid():
    plate = rounded_box(OUTER_W, OUTER_D, LID_T, OUTER_R, CX, CY, Z_BASE_TOP)

    # Through-slot over J1 so the vertical pins stay accessible from outside.
    pin_slot = rounded_box(
        PIN_SLOT_W, PIN_SLOT_D, LID_T + 2.0, PIN_SLOT_R,
        J1_CX, J1_CY, Z_BASE_TOP - 1.0,
    )
    plate = plate.cut(pin_slot)

    lip_w = INNER_W - 2 * LID_CLEAR
    lip_d = INNER_D - 2 * LID_CLEAR
    lip_r = INNER_R - LID_CLEAR
    lip_inner_w = lip_w - 2 * LID_LIP_WALL
    lip_inner_d = lip_d - 2 * LID_LIP_WALL
    lip_inner_r = lip_r - LID_LIP_WALL

    lip_outer = rounded_box(
        lip_w, lip_d, LID_LIP_H, lip_r,
        CX, CY, Z_BASE_TOP - LID_LIP_H,
    )
    lip_inner = rounded_box(
        lip_inner_w, lip_inner_d, LID_LIP_H, lip_inner_r,
        CX, CY, Z_BASE_TOP - LID_LIP_H,
    )
    lid = plate.fuse(lip_outer.cut(lip_inner))

    # Pressing bosses aligned with the four holes push the PCB down.
    boss_h = Z_BASE_TOP + LID_T / 2 - PRESS_Z0
    for hx, hy in HOLES:
        boss = Part.makeCylinder(
            PRESS_D / 2, boss_h,
            Vector(hx, hy, PRESS_Z0), Vector(0, 0, 1),
        )
        lid = lid.fuse(boss)

    # Snap clips on front and back walls.
    for xc in SNAP_X:
        clip = build_snap_clip(xc)
        back_clip = clip.mirror(Vector(0, CY, 0), Vector(0, 1, 0))
        lid = lid.fuse(clip).fuse(back_clip)

    return lid


def set_view_transparency(obj, transparency):
    """Set FreeCAD view transparency when running with a GUI; no-op headless."""
    try:
        vo = obj.ViewObject
        if vo is not None:
            vo.Transparency = transparency
    except Exception:
        pass


def _find_imported_assembly(doc):
    """True when the document already contains the imported board/cable."""
    for obj in doc.Objects:
        if obj.Name == "nanolink_1" or obj.Label == "1225154":
            return True
    return False


def _ensure_feature(doc, name, label):
    obj = doc.getObject(name)
    if obj is None:
        obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    return obj


def main():
    # If the document already contains the imported board/cable, update the
    # enclosure solids in place so the imports are preserved. Otherwise create
    # the standalone enclosure document with the synthetic PCB reference.
    existing = None
    if os.path.exists(DOC_PATH):
        existing = App.openDocument(DOC_PATH)

    if existing is not None and _find_imported_assembly(existing):
        doc = existing
        base = build_base()
        lid = build_lid()

        base_obj = _ensure_feature(doc, "Enclosure_Base", "Enclosure base")
        lid_obj = _ensure_feature(doc, "Enclosure_Lid", "Enclosure lid")
        base_obj.Shape = base
        lid_obj.Shape = lid

        # The imported assembly replaces the synthetic reference board.
        pcb_obj = doc.getObject("PCB_reference")
        if pcb_obj is not None:
            doc.removeObject(pcb_obj.Name)

        set_view_transparency(base_obj, 80)
        set_view_transparency(lid_obj, 80)
        doc.recompute()
        doc.save()
    else:
        if existing is not None:
            App.closeDocument(existing.Name)
        doc = App.newDocument("Nanolink_Enclosure")

        pcb = build_pcb()
        base = build_base()
        lid = build_lid()

        pcb_obj = doc.addObject("Part::Feature", "PCB_reference")
        pcb_obj.Shape = pcb
        pcb_obj.Label = "PCB reference (40 x 20 mm, 4 mounting holes)"

        base_obj = doc.addObject("Part::Feature", "Enclosure_Base")
        base_obj.Shape = base
        base_obj.Label = "Enclosure base"

        lid_obj = doc.addObject("Part::Feature", "Enclosure_Lid")
        lid_obj.Shape = lid
        lid_obj.Label = "Enclosure lid"

        # Transparent enclosure shell; keep the PCB reference opaque.
        set_view_transparency(pcb_obj, 0)
        set_view_transparency(base_obj, 80)
        set_view_transparency(lid_obj, 80)

        doc.recompute()
        if os.path.exists(DOC_PATH):
            os.remove(DOC_PATH)
        doc.saveAs(DOC_PATH)

    Part.export([base_obj, lid_obj], STEP_PATH)
    Part.export([base_obj], BASE_STEP)
    Part.export([lid_obj], LID_STEP)
    base.exportStl(BASE_STL)
    lid.exportStl(LID_STL)

    total_h = Z_LID_TOP - Z_BASE_BOT
    print("Enclosure written to:", DOC_PATH)
    print("Base: %.2f x %.2f x %.2f mm (PCB support Z = %.2f)" % (
        OUTER_W, OUTER_D, BASE_H, PCB_Z0))
    print("Lid:  %.2f x %.2f x %.2f mm (plate %.2f + lip %.2f)" % (
        OUTER_W, OUTER_D, LID_T + LID_LIP_H, LID_T, LID_LIP_H))
    print("Assembled height: %.2f mm (lid top Z = %.2f, pin slot %.2f x %.2f)" % (
        total_h, Z_LID_TOP, PIN_SLOT_W, PIN_SLOT_D))
    print("PCB retention: 4 locating pins %.1f mm + pressers %.1f mm at holes" % (
        PIN_D, PRESS_D))
    print("Snap-fit clips: 4 flush side clips, hook engagement %.2f mm" % SNAP_INSERT)
    print("STEP:", STEP_PATH)
    print("STL :", BASE_STL, LID_STL)


# FreeCADCmd executes scripts as a module (__name__ != "__main__"), so run
# unconditionally. This also works from the FreeCAD Python console.
main()
