"""Finish the routed token dispenser PCB and write the files for the PCB supplier:

    "C:/Program Files/KiCad/10.0/bin/python.exe" kicad/finish_pcb.py

1. GND pour on both copper layers. Nothing under or below the C3 antenna (rule area), so Wi-Fi stays strong.
2. Silkscreen: text at least 0.8 mm (supplier minimum), labels kept inside the board.
3. DRC with schematic parity -> TokenDispenser/drc.rpt.
4. fab/gerber (F.Cu, B.Cu, masks, silkscreens, outline, one drill file) -> fab/JNX-TD-C3-01_gerber.zip,
   fab/preview_top.png / preview_bottom.png.
"""
import re
import subprocess
import zipfile
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
OUT = HERE / "TokenDispenser"
PCB = OUT / "TokenDispenser.kicad_pcb"
CLI = r"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
NAME = "JNX-TD-C3-01_rev1"
ORIGIN = (50.0, 50.0)            # same as make_pcb.py
ANTENNA_FREE = (0.0, 16.5, 19.0, 27.5)   # x0, y0, x1, y1 board mm: C3 antenna end and the space below it


def mm(v): return pcbnew.FromMM(v)
def at(x, y): return pcbnew.VECTOR2I(mm(x + ORIGIN[0]), mm(y + ORIGIN[1]))


def run(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"kicad-cli {' '.join(args[:3])} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def rect(o, x0, y0, x1, y1):
    o.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        p = at(x, y)
        o.Append(p.x, p.y)


def pour(board):
    for z in list(board.Zones()):
        board.Delete(z)
    gnd = board.GetNetsByName()["GND"].GetNetCode()
    keep = pcbnew.ZONE(board)                       # antenna: no copper pour on either layer
    keep.SetIsRuleArea(True)
    keep.SetDoNotAllowZoneFills(True)
    keep.SetDoNotAllowTracks(False)
    keep.SetDoNotAllowVias(False)
    keep.SetDoNotAllowPads(False)
    keep.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    keep.SetLayerSet(ls)
    rect(keep.Outline(), *ANTENNA_FREE)
    board.Add(keep)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNetCode(gnd)
        z.SetLocalClearance(mm(0.5))
        z.SetMinThickness(mm(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.5))
        z.SetThermalReliefSpokeWidth(mm(0.6))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        rect(z.Outline(), 0, 0, 70, 35)
        board.Add(z)
    for fp in board.GetFootprints():                 # module and plug GND pins: solid to the pour (no starved spokes)
        if fp.GetReference() in ("U1", "U2", "J1"):
            for pad in fp.Pads():
                if pad.GetNetname() == "GND":
                    pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


NAME_POS = {"PANEL": (9.0, 24.2), "PRINTER": (25.5, 24.4), "12V IN / PRN PWR": (38.75, 24.35)}


def silk(board):
    for fp in board.GetFootprints():                 # the names above say what each plug is
        if fp.GetReference() in ("J1", "J3", "J4"):
            fp.Reference().SetVisible(False)
        if fp.GetReference() == "U1":                # inside its outline: J5 sits right under it
            fp.Reference().SetPosition(at(37.0, 14.0))
    for d in list(board.GetDrawings()):
        if d.GetClass() != "PCB_TEXT":
            continue
        if d.GetText() in ("USB", "ANTENNA: keep clear"):   # the C3 footprint prints USB and ANT itself
            board.Delete(d)
            continue
        if pcbnew.ToMM(d.GetTextHeight()) < 0.8:
            d.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
            d.SetTextThickness(mm(0.13))
        if d.GetText() in NAME_POS:                  # connector names above the pin labels, not under the body
            d.SetPosition(at(*NAME_POS[d.GetText()]))
        elif abs(d.GetTextAngleDegrees() - 90) < 1 and pcbnew.ToMM(d.GetPosition().y) - ORIGIN[1] > 27.2:
            p = d.GetPosition()                      # pin labels: clear of the connector outline
            d.SetPosition(pcbnew.VECTOR2I(p.x, p.y - mm(1.0)))


def drop_stubs(board):
    """Short track ends the router left touching nothing (DRC track_dangling)."""
    def joined(p, me):
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if pad.HitTest(p) and pad.IsOnLayer(me.GetLayer()):
                    return True
        for o in board.GetTracks():
            if o is me or o.GetNetCode() != me.GetNetCode():
                continue
            if o.GetClass() == "PCB_VIA" and o.HitTest(p):
                return True
            if o.GetClass() == "PCB_TRACK" and o.GetLayer() == me.GetLayer() and                     (o.GetStart() == p or o.GetEnd() == p or o.HitTest(p, 0)):
                return True
        return False
    gone = 0
    seen = set()                                     # the router sometimes leaves a stub drawn there and back
    for tr in [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]:
        s, e = (tr.GetStart().x, tr.GetStart().y), (tr.GetEnd().x, tr.GetEnd().y)
        key = (tr.GetLayer(), tr.GetNetCode(), min(s, e), max(s, e))
        if key in seen:
            board.Delete(tr)
            gone += 1
        seen.add(key)
    for tr in [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]:
        if pcbnew.ToMM(tr.GetLength()) < 3 and not (joined(tr.GetStart(), tr) and joined(tr.GetEnd(), tr)):
            board.Delete(tr)
            gone += 1
    return gone


def main():
    board = pcbnew.LoadBoard(str(PCB))
    print(f"dangling track stubs removed: {drop_stubs(board)}")
    silk(board)
    pour(board)
    board.Save(str(PCB))
    print("GND pour on both layers (antenna area left free), silkscreen text >= 0.8 mm")

    rpt = OUT / "drc.rpt"
    run("pcb", "drc", "--schematic-parity", "-o", str(rpt), str(PCB))
    r = rpt.read_text(encoding="utf-8", errors="replace")
    print("\n".join(l for l in r.splitlines() if l.startswith("** Found")))
    kinds = {}
    for k in re.findall(r"^\[(\w+)\]", r, re.M):
        kinds[k] = kinds.get(k, 0) + 1
    print("DRC items:", kinds or "none")

    fab = OUT / "fab"
    ger = fab / "gerber"
    ger.mkdir(parents=True, exist_ok=True)
    for f in ger.iterdir():
        f.unlink()
    run("pcb", "export", "gerbers", "-o", str(ger) + "/", "--layers",
        "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts", "--subtract-soldermask", "--no-netlist",
        "--use-drill-file-origin", str(PCB))
    run("pcb", "export", "drill", "-o", str(ger) + "/", "--format", "excellon", "--excellon-units", "mm",
        "--generate-map", "--map-format", "pdf", str(PCB))
    zpath = fab / f"{NAME}_gerber.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ger.iterdir()):
            if f.suffix.lower() != ".pdf":
                z.write(f, f.name)
    print(f"{zpath.name}: {', '.join(zipfile.ZipFile(zpath).namelist())}")
    for side in ("top", "bottom"):
        run("pcb", "render", "--side", side, "--width", "1400", "--height", "800", "--quality", "basic",
            "-o", str(fab / f"preview_{side}.png"), str(PCB))
    run("pcb", "export", "pdf", "-o", str(fab / "copper_check.pdf"), "--layers", "F.Cu,B.Cu,Edge.Cuts,F.Silkscreen",
        "--mode-single", str(PCB))
    print("previews written")


if __name__ == "__main__":
    main()
