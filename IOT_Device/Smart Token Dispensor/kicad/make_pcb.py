"""Place the token dispenser parts on a 70 x 35 mm PCB (run with KiCad's own Python):

    "C:/Program Files/KiCad/10.0/bin/python.exe" kicad/make_pcb.py

Reads the nets from TokenDispenser/TokenDispenser.net (kicad-cli sch export netlist), places every part,
draws the outline and writes TokenDispenser/TokenDispenser.kicad_pcb + .dsn (for the Freerouting autorouter,
route_pcb.py). The board stands on its long edge behind the printer (owner 2026-12-08: slot 70 x 35 mm,
22 mm deep for the parts): top edge = USB of the C3 (flashing), connectors on the bottom edge.
Small parts are SMD on the bottom side (hand-solder pads). Board coords: x 0..70 left to right, y 0..35 down.
"""
import os
import re
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
OUT = HERE / "TokenDispenser"
STD = Path(r"C:/Program Files/KiCad/10.0/share/kicad/footprints")
OWN = HERE / "Jenix_TokenDispenser.pretty"
W, H = 70.0, 35.0
ORIGIN = (50.0, 50.0)           # keep the board on the KiCad sheet

XH = STD / "Connector_JST.pretty"
# ref: (library dir, footprint, x mm, y mm, rotation deg, bottom side?)  - footprint origin lands at (x, y)
PLACE = {
    # C3 turned 90 deg: USB at the top edge, antenna end pointing down into the empty corner (no copper there)
    "U2": (OWN, "ESP32-C3_SuperMini", 2.5, 21.5, 90, False),     # x 2.5: the longer pads stay 1.2 mm off the edge
    # Mini560 turned 180 deg: OUT (5 V) on the left next to the C3 5V pin, IN on the right next to C1
    "U1": (OWN, "Mini560_Buck_Module", 51.5, 18.0, 180, False),   # 1.5 mm right: routing channel next to the C3
    "C1": (STD / "Capacitor_THT.pretty", "CP_Radial_D10.0mm_P5.00mm", 59.5, 7.5, 0, False),
    "BZ1": (STD / "Buzzer_Beeper.pretty", "Buzzer_12x9.5RM7.6", 58.2, 20.5, 0, False),
    "C3": (STD / "Capacitor_THT.pretty", "CP_Radial_D6.3mm_P2.50mm", 49.0, 27.0, 0, False),
    # connectors on the bottom edge
    "J4": (XH, "JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical", 2.8, 31.0, 0, False),
    "J3": (XH, "JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical", 22.5, 31.5, 0, False),
    "J1": (XH, "JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", 35.0, 31.0, 0, False),
    # expansion header (HC-12 / LoRa on a short cable): free strip under the Mini560, next to C3 IO0 / IO1
    "J5": (STD / "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical", 23.5, 22.4, 90, False),
    # SMD, bottom side
    "R1": (STD / "Resistor_SMD.pretty", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", 8.5, 7.0, 0, True),
    "R2": (STD / "Resistor_SMD.pretty", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", 8.5, 10.5, 0, True),
    "R3": (STD / "Resistor_SMD.pretty", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", 8.5, 14.0, 0, True),
    "F1": (STD / "Fuse.pretty", "Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder", 31.0, 12.0, 90, True),
    "D1": (STD / "Diode_SMD.pretty", "D_SMA_Handsoldering", 38.5, 12.0, 90, True),
    "D2": (STD / "Diode_SMD.pretty", "D_SMA_Handsoldering", 45.0, 12.0, 90, True),
    "C2": (STD / "Capacitor_SMD.pretty", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder", 55.0, 13.5, 90, True),
    "Q1": (STD / "Package_TO_SOT_SMD.pretty", "SOT-23_Handsoldering", 61.5, 27.0, 0, True),
    "R4": (STD / "Resistor_SMD.pretty", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", 56.0, 26.8, 0, True),
    "R5": (STD / "Resistor_SMD.pretty", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", 66.5, 27.0, 90, True),
}
for ref, (x, y, rot) in __import__("json").loads(os.environ.get("PLACE_JSON", "{}")).items():   # experiments
    lib, name, _, _, _, flip = PLACE[ref]
    PLACE[ref] = (lib, name, x, y, rot, flip)

POWER_NETS = {"+12V", "+5V", "GND", "/VIN_RAW", "/VIN_F", "/BZ_NEG"}


def mm(v): return pcbnew.FromMM(v)
def at(x, y): return pcbnew.VECTOR2I(mm(x + ORIGIN[0]), mm(y + ORIGIN[1]))


def netlist():
    t = (OUT / f"{OUT.name}.net").read_text(encoding="utf-8")
    pin_net = {}
    for blk in re.split(r"\(net\s*\(code", t[t.find("(nets"):])[1:]:
        name = re.search(r'\(name "([^"]+)"\)', blk).group(1)
        for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
            pin_net[(ref, pin)] = name
    values = dict(re.findall(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)', t))
    return pin_net, values


def text(board, s, x, y, size=1.0, layer=pcbnew.F_SilkS, angle=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetPosition(at(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(0.12, size * 0.15)))
    t.SetTextAngleDegrees(angle)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def main():
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = mm(0.4)
    ds.m_MinClearance = mm(0.4)
    ns = ds.m_NetSettings
    nc = ns.GetDefaultNetclass()
    nc.SetTrackWidth(mm(0.6))
    nc.SetClearance(mm(0.4))          # PCB supplier minimum gap (same as the P10 box)
    nc.SetViaDiameter(mm(1.2))
    nc.SetViaDrill(mm(0.6))
    pwr = pcbnew.NETCLASS("Power")
    pwr.SetTrackWidth(mm(1.0))           # printer 2 A peaks on 5 V, ~1 A on 12 V (short runs)
    pwr.SetClearance(mm(0.4))
    pwr.SetViaDiameter(mm(1.4))
    pwr.SetViaDrill(mm(0.7))
    ns.SetNetclass("Power", pwr)

    pin_net, values = netlist()
    nets = {}
    for name in sorted(set(pin_net.values())):
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    for name in POWER_NETS:
        ns.SetNetclassPatternAssignment(name, "Power")

    for ref, (lib, name, x, y, rot, bottom) in PLACE.items():
        fp = pcbnew.FootprintLoad(str(lib), name)
        if fp is None:
            raise SystemExit(f"footprint not found: {lib}/{name}")
        fp.SetReference(ref)
        fp.SetValue(values.get(ref, ""))
        fp.SetFPID(pcbnew.LIB_ID("Jenix_TokenDispenser" if Path(lib) == OWN else Path(lib).stem, name))
        fp.SetPosition(at(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        if bottom:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        for pad in fp.Pads():
            net = pin_net.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(nets[net])

    # outline, 1 mm corner radius look: plain rectangle (the slot is 70 x 35 exactly - keep 0.3 mm play)
    for (ax, ay), (bx, by) in [((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))]:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        s.SetStart(at(ax, ay))
        s.SetEnd(at(bx, by))
        board.Add(s)

    # connector pin names
    for ref, names, pitch in [("J4", ["5V", "3V3", "GND", "IO2", "IO3", "IO4"], 2.5),
                              ("J3", ["DTR", "TX", "RX", "GND"], 2.0),
                              ("J1", ["12V", "GND", "5V", "GND"], 2.5)]:
        _, _, x, y, _, _ = PLACE[ref]
        for i, n in enumerate(names):
            text(board, n, x + i * pitch, y - 3.6 if ref != "J3" else y - 3.0, 0.7, angle=90)
    text(board, "PANEL", PLACE["J4"][2] + 6.25, 34.3, 0.8)
    text(board, "PRINTER", PLACE["J3"][2] + 3.0, 34.3, 0.8)
    text(board, "12V IN / PRN PWR", PLACE["J1"][2] + 3.75, 34.3, 0.8)
    text(board, "USB", 10.0, 1.2, 0.8)
    for i, n in enumerate(["5V", "3V3", "GND", "TX", "RX", "SET"]):     # J5 pin names on the back (no room on top)
        text(board, n, 23.5 + i * 2.54, 25.0, 0.8, pcbnew.B_SilkS)
    text(board, "J5 EXPANSION (HC-12 / LoRa)", 29.85, 27.0, 0.8, pcbnew.B_SilkS)
    text(board, "Jenix Token Dispenser JNX-TD-C3-01", 35.0, 1.0, 0.8, pcbnew.B_SilkS)
    text(board, "ANTENNA: keep clear", 9.0, 24.5, 0.7)

    OUT.mkdir(exist_ok=True)
    pcb = OUT / f"{OUT.name}.kicad_pcb"
    # DRC reads the net classes from the project file: write the same ones there
    import json
    pro = OUT / f"{OUT.name}.kicad_pro"
    pj = json.loads(pro.read_text(encoding="utf-8"))
    ns_j = pj.setdefault("net_settings", {})
    classes = [c for c in ns_j.get("classes", []) if c.get("name") not in ("Default", "Power")]
    base = {"clearance": 0.4, "via_diameter": 1.2, "via_drill": 0.6, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
    classes.append(dict(base, name="Default", priority=2147483647, track_width=0.6))
    classes.append(dict(base, name="Power", priority=0, track_width=1.0, via_diameter=1.4, via_drill=0.7))
    ns_j["classes"] = classes
    ns_j["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in sorted(POWER_NETS)]
    pj.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {}).update(
        {"min_clearance": 0.4, "min_track_width": 0.4})
    pro.write_text(json.dumps(pj, indent=2) + "\n", encoding="utf-8")
    board.Save(str(pcb))
    ok = pcbnew.ExportSpecctraDSN(board, str(pcb.with_suffix(".dsn")))
    print(f"wrote {pcb.name}, {len(board.GetFootprints())} parts, {len(nets)} nets, DSN {'ok' if ok else 'FAILED'}")


if __name__ == "__main__":
    main()
