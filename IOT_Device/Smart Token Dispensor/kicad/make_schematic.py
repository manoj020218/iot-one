"""Generate the KiCad schematic of the Jenix Smart Token Dispenser board (JNX-TD-C3-01).

    python kicad/make_schematic.py      -> kicad/TokenDispenser/TokenDispenser.kicad_sch (+ project, lib tables)

Same circuit as the zero-PCB prototype (image/), made small to fit behind the printer in the cabinet:
  12 V in -> PTC -> SS34 (reverse polarity) -> TVS + 1000uF + 100nF -> Mini560 buck (fixed 5 V)
  5 V -> CSN-A1X printer (power XH 3 pin) and the ESP32-C3 SuperMini 5V pin
  C3 IO6 (UART1 TX) -> 1k -> printer RXD;  printer TXD (5 V TTL) -> 10k/20k divider -> C3 IO7 (UART1 RX)
  C3 IO2 / IO3 / IO4 -> front panel header (button, status light ...), with 5V, 3V3 and GND
Pins follow firmware/src/version.h. Edit this script, not the .kicad_sch it writes.
"""
import json
import re
import uuid
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "TokenDispenser"
PROJECT = OUT.name
STOCK = Path(r"C:/Program Files/KiCad/10.0/share/kicad/symbols")
ROOT_UUID = "3d6f2a91-5c4e-4b8a-9f10-7e2c1a4b5d60"
LIBNAME = "Jenix_TokenDispenser"
FP = LIBNAME + ":"
G = 2.54

# Mini560 (Pro) 5 V buck module, 30 x 18 mm (seller drawing, image/min560 dimention.jpeg): a pin pair at
# each corner, pairs 2.54 mm apart, 8.92 mm gap between the + pair and the - pair, left/right pins 26 mm apart.
# Left side = IN (+ top, - bottom), right side = OUT. CHECK the IN / OUT print on your module before ordering.
MINI_DX = 26.0
# Both modules can sit on header pins OR be soldered flat by their castellated edge pads (owner 2026-12-08):
# each pad keeps its hole and is an oval EDGE_EXT mm longer at both ends, so it reaches past the castellated
# edge: room for the iron. Centred, no drill offset: the autorouter could not route offset pads.
EDGE_EXT = 0.45
MINI_Y = {"+": (0.0, 2.54), "-": (2.54 + 8.92, 2.54 + 8.92 + 2.54)}


def uid(): return str(uuid.uuid4())
def f(v): return f"{v:.4f}".rstrip("0").rstrip(".")


def block(text, name):
    i = text.find(f'(symbol "{name}"')
    d = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            d += 1
        elif text[j] == ")":
            d -= 1
            if d == 0:
                return text[i:j + 1]
    raise KeyError(name)


def pins_of(blk):
    out = {}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S):
        x, y, a, name, num = m.groups()
        out[num] = (name, float(x), float(y), int(a))
    return out


# ---------------- own library: C3 SuperMini (from the P10 project) + Mini560 buck ----------------
P10_LIB = HERE.parents[3].parent / "Ch32 RF PCB" / "P10 Driver" / "kicad" / "Jenix_Modules.kicad_sym"
c3 = block(P10_LIB.read_text(encoding="utf-8"), "ESP32-C3_SuperMini") if P10_LIB.exists() else None
if c3 is None:                       # library already written once: take the symbol from it
    c3 = block((HERE / f"{LIBNAME}.kicad_sym").read_text(encoding="utf-8"), "ESP32-C3_SuperMini")
for old, new in [("IO1 DE", "IO1"), ("IO3 RST", "IO3"), ("IO4 LED", "IO4"), ("IO5 BCLK", "IO5"),
                 ("IO6 LRC", "IO6 TX1"), ("IO7 DIN", "IO7 RX1")]:          # P10 box names -> plain names here
    c3 = c3.replace(f'(name "{old}"', f'(name "{new}"')


def pin(kind, x, y, a, name, num):
    e = "(effects (font (size 1.27 1.27)))"
    return f'(pin {kind} line (at {x} {y} {a}) (length 2.54) (name "{name}" {e}) (number "{num}" {e}))'


bk = ('(symbol "Mini560_Buck" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
      '  (property "Reference" "U" (at 0 7.62 0) (effects (font (size 1.27 1.27))))\n'
      '  (property "Value" "Mini560_Buck" (at 0 -7.62 0) (effects (font (size 1.27 1.27))))\n'
      f'  (property "Footprint" "{FP}Mini560_Buck_Module" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
      '  (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
      '  (property "Description" "Mini560 step-down module, fixed 5 V out (feedback resistor code 85B)" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
      '  (symbol "Mini560_Buck_0_1" (rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background))))\n'
      '  (symbol "Mini560_Buck_1_1"\n    '
      + "\n    ".join([pin("power_in", -10.16, 2.54, 0, "IN+", "1"), pin("power_in", -10.16, -2.54, 0, "IN-", "2"),
                     pin("power_out", 10.16, 2.54, 180, "OUT+", "3"), pin("power_in", 10.16, -2.54, 180, "OUT-", "4")])
      + "\n  )\n)")
(HERE / f"{LIBNAME}.kicad_sym").write_text(
    '(kicad_symbol_lib (version 20231120) (generator "jenix_token_dispenser")\n  ' + c3 + "\n  " + bk + "\n)\n",
    encoding="utf-8")

# Mini560 footprint, top view, origin = top-left pin. Two pads per terminal (same pad number = same net):
# 1 IN+ / 2 IN- on the left, 3 OUT+ / 4 OUT- on the right.
names = {"1": "IN+", "2": "IN-", "3": "OUT+", "4": "OUT-"}
fp = ['(footprint "Mini560_Buck_Module" (version 20240108) (generator "jenix_token_dispenser")',
      '  (layer "F.Cu")',
      '  (descr "Mini560 5 V buck module 30 x 18 mm, 2 pins per terminal 2.54 mm, IN left, OUT right")',
      '  (tags "buck dc-dc module mini560")']
for num, x, sign in [("1", 0, "+"), ("2", 0, "-"), ("3", MINI_DX, "+"), ("4", MINI_DX, "-")]:
    for k, y in enumerate(MINI_Y[sign]):
        shape = "rect" if num == "1" and k == 0 else "oval"
        fp.append(f'  (pad "{num}" thru_hole {shape} (at {f(x)} {f(y)}) (size {f(1.7 + 2 * EDGE_EXT)} 1.7) '
                  f'(drill 1) (layers "*.Cu" "*.Mask"))')
    yc = sum(MINI_Y[sign]) / 2
    fp.append(f'  (fp_text user "{names[num]}" (at {f(x + (3.2 if x == 0 else -3.4))} {f(yc)}) (layer "F.SilkS")\n'
              '    (effects (font (size 0.8 0.8) (thickness 0.12))))')
x0, y0, x1, y1 = -2.0, -2.0, 28.0, 16.0          # 30 x 18 mm board
fp += [f'  (fp_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))',
       f'  (fp_rect (start {f(x0 - 0.3)} {f(y0 - 0.3)}) (end {f(x1 + 0.3)} {f(y1 + 0.3)}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
       f'  (fp_text user "MINI560 5V" (at 13 7) (layer "F.SilkS")\n    (effects (font (size 1 1) (thickness 0.15))))',
       f'  (fp_text reference "REF**" (at 13 {f(y0 - 1.3)}) (layer "F.SilkS")\n    (effects (font (size 1 1) (thickness 0.15))))',
       f'  (fp_text value "Mini560" (at 13 {f(y1 + 1.3)}) (layer "F.Fab")\n    (effects (font (size 1 1) (thickness 0.15))))',
       ')']
(HERE / f"{LIBNAME}.pretty" / "Mini560_Buck_Module.kicad_mod").write_text("\n".join(fp) + "\n", encoding="utf-8")
old_fp = HERE / f"{LIBNAME}.pretty" / "CA1235_Buck_Module.kicad_mod"
if old_fp.exists():
    old_fp.unlink()

P10_FP = P10_LIB.parent / "Jenix_Modules.pretty" / "ESP32-C3_SuperMini.kicad_mod"
c3fp = (P10_FP if P10_FP.exists() else HERE / f"{LIBNAME}.pretty" / "ESP32-C3_SuperMini.kicad_mod").read_text(encoding="utf-8")


def c3pad(m):
    num, shape, x, y = m.group(1), m.group(2), float(m.group(3)), float(m.group(4))
    shape = "rect" if shape == "rect" else "oval"
    return (f'(pad "{num}" thru_hole {shape} (at {f(x)} {f(y)}) (size 1.7 {f(1.7 + 2 * EDGE_EXT)}) '
            f'(drill 1)')


if True:                      # always rebuilt from the P10 original (1.7 x 1.7 pads)
    c3fp = re.sub(r'\(pad "(\d+)" thru_hole (rect|circle) \(at ([-\d.]+) ([-\d.]+)\) \(size 1\.7 1\.7\) \(drill 1\)', c3pad, c3fp)
    c3fp = c3fp.replace("Antenna at the LEFT end", "Pads: header pin or flat (castellated) solder. Antenna at the LEFT end")
(HERE / f"{LIBNAME}.pretty" / "ESP32-C3_SuperMini.kicad_mod").write_text(c3fp, encoding="utf-8")

LIBS = {f"{LIBNAME}:ESP32-C3_SuperMini": c3, f"{LIBNAME}:Mini560_Buck": bk}
for lib, n in [("Device", "R"), ("Device", "C"), ("Device", "C_Polarized"), ("Device", "Polyfuse"),
               ("Device", "D_Schottky"), ("Device", "D_TVS"), ("Device", "Buzzer"), ("Transistor_BJT", "Q_NPN_BEC"),
               ("Connector_Generic", "Conn_01x02"), ("Connector_Generic", "Conn_01x03"),
               ("Connector_Generic", "Conn_01x04"), ("Connector_Generic", "Conn_01x06"),
               ("power", "+12V"), ("power", "+5V"), ("power", "+3V3"), ("power", "GND"), ("power", "PWR_FLAG")]:
    LIBS[f"{lib}:{n}"] = block((STOCK / f"{lib}.kicad_sym").read_text(encoding="utf-8"), n)
PINS = {k: pins_of(v) for k, v in LIBS.items()}

items = []
pwr_count = [0]


def place(lib_id, ref, value, x, y, footprint="", fields_dy=None, fx=0.0, rot=0):
    """Place a symbol at (x, y) (y down), rotated rot degrees counter-clockwise (90: a 2-pin part lies
    horizontal, pin 1 left). fields_dy = (ref dy, value dy); fx shifts both fields sideways."""
    pins = PINS[lib_id]
    ys = [p[2] for p in pins.values()] or [0]
    top, bot = y - max(ys) - 3.81, y - min(ys) + 3.81
    if rot in (90, 270):
        top, bot = y - 3.81, y + 3.81
    if fields_dy:
        top, bot = y + fields_dy[0], y + fields_dy[1]
    hide_ref = ref.startswith("#")
    fa = rot if rot in (90, 270) else 0        # field angle: keeps the text upright
    s = (f'  (symbol (lib_id "{lib_id}") (at {f(x)} {f(y)} {rot}) (unit 1)\n'
         f'    (exclude_from_sim no) (in_bom {"no" if hide_ref else "yes"}) (on_board {"no" if hide_ref else "yes"}) (dnp no)\n'
         f'    (uuid "{uid()}")\n'
         f'    (property "Reference" "{ref}" (at {f(x + fx)} {f(top)} {fa}) (effects (font (size 1.27 1.27)){" hide" if hide_ref else ""}))\n'
         f'    (property "Value" "{value}" (at {f(x + fx)} {f(bot)} {fa}) (effects (font (size 1.27 1.27))))\n'
         f'    (property "Footprint" "{footprint}" (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) hide))\n'
         f'    (property "Datasheet" "" (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) hide))\n')
    for num in pins:
        s += f'    (pin "{num}" (uuid "{uid()}"))\n'
    s += f'    (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n  )\n'
    items.append(s)
    out = {}
    for num, (name, px, py, a) in pins.items():
        for _ in range(rot // 90):    # each 90 deg counter-clockwise (symbol y up): (px, py) -> (-py, px)
            px, py, a = -py, px, (a + 90) % 360
        out[num] = (x + px, y - py, a)
    return out


def wire(x1, y1, x2, y2):
    items.append(f'  (wire (pts (xy {f(x1)} {f(y1)}) (xy {f(x2)} {f(y2)})) (stroke (width 0) (type default)) (uuid "{uid()}"))\n')


def stub_end(pt, length=5.08):
    x, y, a = pt
    dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]
    ex, ey = x + dx * length, y + dy * length
    wire(x, y, ex, ey)
    return ex, ey, (dx, dy)


def label(pt, net):
    ex, ey, (dx, dy) = stub_end(pt)
    angle = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(dx, dy)]
    just = "right" if angle in (180, 270) else "left"
    items.append(f'  (label "{net}" (at {f(ex)} {f(ey)} {angle}) (fields_autoplaced yes)\n'
                 f'    (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{uid()}"))\n')


POWER = {"GND": "power:GND", "+5V": "power:+5V", "+12V": "power:+12V", "+3V3": "power:+3V3"}


def power(pt, net):
    """Power symbol on a short stub. On a sideways pin the symbol turns to point along the stub, so the
    symbols of neighbouring connector pins do not overlap."""
    ex, ey, (dx, dy) = stub_end(pt, 2.54)
    pwr_count[0] += 1
    gnd = net == "GND"
    ref = f"#PWR0{pwr_count[0]:02d}"
    if dx == 0:
        place(POWER[net], ref, net, ex, ey, fields_dy=(5.08, 6.35) if gnd else (-3.81, -3.81))
        return
    rot = {(-1, False): 90, (1, False): 270, (-1, True): 270, (1, True): 90}[(dx, gnd)]
    tx = ex + dx * (4.5 if gnd else 4.0) + (dx * len(net) * 0.6 if not gnd else dx * 2.2)
    s = place(POWER[net], ref, net, ex, ey, fields_dy=(0, 0), rot=rot)
    items[-1] = items[-1].replace(f'(property "Value" "{net}" (at {f(ex)} {f(ey)} {rot})',
                                  f'(property "Value" "{net}" (at {f(tx)} {f(ey)} {rot})')
    return s


def flag(pt):
    pwr_count[0] += 1
    place("power:PWR_FLAG", f"#FLG0{pwr_count[0]:02d}", "PWR_FLAG", pt[0], pt[1], fields_dy=(-5.08, -3.81))


def nc(pt):
    items.append(f'  (no_connect (at {f(pt[0])} {f(pt[1])}) (uuid "{uid()}"))\n')


def text(s, x, y, size=1.27):
    s = s.replace('"', "'")
    items.append(f'  (text "{s}" (exclude_from_sim no) (at {f(x)} {f(y)} 0)\n'
                 f'    (effects (font (size {f(size)} {f(size)})) (justify left bottom)) (uuid "{uid()}"))\n')


def connect(pins, mapping):
    for num, pt in pins.items():
        net = mapping.get(num)
        if net is None:
            nc(pt)
        elif net in POWER:
            power(pt, net)
        else:
            label(pt, net)


# 35 x 70 mm board, mounted on its edge: small parts are SMD on the BOTTOM side, large hand-solder pads (owner 2026-12-08)
R_FP = "Resistor_SMD:R_1206_3216Metric_Pad1.30x1.75mm_HandSolder"
C_SMD = "Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
D_FP = "Diode_SMD:D_SMA_Handsoldering"
XH = "Connector_JST:JST_XH_B{n}B-XH-A_1x0{n}_P2.50mm_Vertical"

# ---------------- 12 V input and protection ----------------
text("12 V INPUT + PROTECTION", 10 * G, 14 * G, 1.8)
j1 = place("Connector_Generic:Conn_01x04", "J1", "POWER", 12 * G, 22 * G, XH.format(n=4))
connect(j1, {"1": "VIN_RAW", "2": "GND", "3": "+5V", "4": "GND"})     # 3/4: printer power cable
f1 = place("Device:Polyfuse", "F1", "PTC 1812 1.5A", 26 * G, 20 * G, "Fuse:Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder", rot=90)
label(f1["1"], "VIN_RAW")
label(f1["2"], "VIN_F")
d1 = place("Device:D_Schottky", "D1", "SS34", 40 * G, 20 * G, D_FP, rot=180)   # A left, K right
label(d1["2"], "VIN_F")
power(d1["1"], "+12V")
d2 = place("Device:D_TVS", "D2", "SMAJ15A", 50 * G, 22 * G, D_FP, fx=3.81, rot=90)
power(d2["2"], "+12V")
power(d2["1"], "GND")
c1 = place("Device:C_Polarized", "C1", "1000uF 25V", 55 * G, 22 * G, "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm", fx=3.81)
power(c1["1"], "+12V")
power(c1["2"], "GND")
c2 = place("Device:C", "C2", "100nF", 60 * G, 22 * G, C_SMD, fx=3.81)
power(c2["1"], "+12V")
power(c2["2"], "GND")
text("J1 pin 1 -> F1 PTC (short circuit) -> D1 SS34 (reverse polarity) -> +12V; D2 TVS SMAJ15A (spikes), C1 1000uF + C2 100nF", 10 * G, 30 * G)

# ---------------- 12 V -> 5 V buck ----------------
text("5 V SUPPLY (printer + C3)", 10 * G, 38 * G, 1.8)
u1 = place(f"{LIBNAME}:Mini560_Buck", "U1", "Mini560 5V", 30 * G, 46 * G, FP + "Mini560_Buck_Module")
connect(u1, {"1": "+12V", "2": "GND", "3": "+5V", "4": "GND"})
c3c = place("Device:C_Polarized", "C3", "470uF 10V", 46 * G, 46 * G, "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", fx=3.81)
power(c3c["1"], "+5V")
power(c3c["2"], "GND")
text("U1 Mini560 (fixed 5 V, 30 x 18 mm, IN left / OUT right). 5 V feeds the printer (2 A peaks) and the C3 5V pin.", 10 * G, 51 * G)
text("C3 470uF 10V (6.3 mm) at J1: rides through the print head pulses. J1 3/4 = printer power (5 V, GND).", 10 * G, 53 * G)

# ---------------- ESP32-C3 SuperMini ----------------
text("ESP32-C3 SUPERMINI", 82 * G, 14 * G, 1.8)
u2 = place(f"{LIBNAME}:ESP32-C3_SuperMini", "U2", "ESP32-C3 SuperMini", 92 * G, 28 * G, FP + "ESP32-C3_SuperMini")
connect(u2, {"16": "+5V", "14": "+3V3", "15": "GND",
             "11": "IO2", "12": "IO3", "13": "IO4", "8": "IO5",
             "9": "EXP_TX", "10": "EXP_RX", "3": "EXP_SET",
             "7": "PRN_TX_C3", "6": "PRN_RX_C3"})
text("Firmware (version.h): IO6 = UART1 TX, IO7 = UART1 RX 9600,", 76 * G, 40 * G)
text("IO4 button, IO3 status light. IO2 = boot strap pin:", 76 * G, 42 * G)
text("nothing may pull it LOW at power-on.", 76 * G, 44 * G)
text("Antenna end of the C3: no copper or metal near it.", 76 * G, 46 * G)

# ---------------- printer ----------------
text("CSN-A1X PRINTER", 60 * G, 50 * G, 1.8)
r1 = place("Device:R", "R1", "1k", 68 * G, 55 * G, R_FP, rot=90)
label(r1["1"], "PRN_TX_C3")
label(r1["2"], "PRN_RXD")
r2 = place("Device:R", "R2", "10k", 68 * G, 61 * G, R_FP, rot=90)
label(r2["1"], "PRN_TXD")
label(r2["2"], "PRN_RX_C3")
r3 = place("Device:R", "R3", "20k", 82 * G, 60 * G, R_FP, fx=2.54)
label(r3["1"], "PRN_RX_C3")
power(r3["2"], "GND")
j3 = place("Connector_Generic:Conn_01x04", "J3", "PRINTER TTL", 104 * G, 55 * G,
           "Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical")
connect(j3, {"2": "PRN_TXD", "3": "PRN_RXD", "4": "GND"})          # 1 DTR not used
text("J3 = printer TTL PH 2.0 mm 4 pin: 1 DTR (not used) 2 TXD 3 RXD 4 GND", 8 * G, 76 * G)
text("J1 = power XH 2.5 mm 4 pin: 1 12V in, 2 GND, 3 5V to printer VH, 4 GND to printer", 8 * G, 78 * G)
text("R1 1k: C3 IO6 -> printer RXD.  R2 10k / R3 20k: printer TXD 5 V -> 3.3 V into C3 IO7", 8 * G, 80 * G)

# ---------------- front panel header ----------------
text("FRONT PANEL (button, light)", 10 * G, 58 * G, 1.8)
j4 = place("Connector_Generic:Conn_01x06", "J4", "PANEL", 16 * G, 64 * G, XH.format(n=6))
connect(j4, {"1": "+5V", "2": "+3V3", "3": "GND", "4": "IO2", "5": "IO3", "6": "IO4"})
text("J4: 1 5V, 2 3V3, 3 GND, 4 IO2, 5 IO3 (status light), 6 IO4 (button / TTP223 touch, active LOW)", 8 * G, 72 * G)
text("Touch sensor TTP223: power it from 3V3 (its output swings to its own supply).", 8 * G, 74 * G)

# ---------------- expansion header: HC-12 433 MHz / LoRa UART module (owner 2026-12-08) ----------------
text("EXPANSION (HC-12 / LoRa)", 56 * G, 32 * G, 1.8)
j5 = place("Connector_Generic:Conn_01x06", "J5", "EXPANSION", 68 * G, 39 * G,
           "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical")
connect(j5, {"1": "+5V", "2": "+3V3", "3": "GND", "4": "EXP_TX", "5": "EXP_RX", "6": "EXP_SET"})
text("J5: 1 5V, 2 3V3, 3 GND, 4 TX (C3 IO0 -> module RXD), 5 RX (C3 IO1 <- module TXD), 6 SET (IO10)", 44 * G, 46 * G)
text("Backup radio if Wi-Fi / ESP-NOW fails. UART0 in firmware (USB is native). HC-12: power from 3V3 (pin 2).", 44 * G, 48 * G)

# ---------------- active buzzer on IO5 ----------------
text("ACTIVE BUZZER (IO5 HIGH = beep)", 30 * G, 58 * G, 1.8)
r4 = place("Device:R", "R4", "1k", 34 * G, 64 * G, R_FP, rot=90)
label(r4["1"], "IO5")
jx = r4["2"][0] + 2 * G                     # base node: R4, R5 and Q1 base
wire(r4["2"][0], r4["2"][1], jx, 64 * G)
q1 = place("Transistor_BJT:Q_NPN_BEC", "Q1", "S8050 (J3Y)", jx + 2 * G + 5.08, 64 * G, "Package_TO_SOT_SMD:SOT-23_Handsoldering", fx=6.35)   # SOT-23: 1 B 2 E 3 C
wire(jx, 64 * G, q1["1"][0], q1["1"][1])
items.append(f'  (junction (at {f(jx)} {f(64 * G)}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))\n')
r5 = place("Device:R", "R5", "10k", jx, 64 * G + 3.81, R_FP, fx=3.3, fields_dy=(1.27, 3.81))
power(r5["2"], "GND")
power(q1["2"], "GND")
label(q1["3"], "BZ_NEG")
bz = place("Device:Buzzer", "BZ1", "Active buzzer 5V", q1["3"][0] + 6 * G, 60 * G, "Buzzer_Beeper:Buzzer_12x9.5RM7.6", fx=5.08)
power(bz["1"], "+5V")
label(bz["2"], "BZ_NEG")
text("R5 10k keeps the buzzer silent while the C3 boots (IO5 floats).", 30 * G, 70 * G)

# ---------------- power flags ----------------
pf = {}
for net, x in [("+12V", 67 * G), ("+3V3", 72 * G), ("GND", 77 * G)]:
    pwr_count[0] += 1
    place("power:PWR_FLAG", f"#FLG0{pwr_count[0]:02d}", "PWR_FLAG", x, 22 * G, fields_dy=(-5.08, -3.81))
    end = (x, 22 * G, 90 if net == "GND" else 270)
    power(end, net)

# ---------------- write ----------------
lib_symbols = ""
for name, blk in LIBS.items():
    short = name.split(":", 1)[1]
    lib_symbols += "    " + blk.replace(f'(symbol "{short}"', f'(symbol "{name}"', 1) + "\n"

sch = (f'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")\n'
       f'  (uuid "{ROOT_UUID}")\n  (paper "A4")\n'
       f'  (title_block (title "Jenix Smart Token Dispenser (JNX-TD-C3-01)") (date "{date.today()}") (rev "1")\n'
       f'    (company "Jenix") (comment 1 "ESP32-C3 SuperMini + CSN-A1X printer, 12 V in, Mini560 buck to 5 V")\n'
       f'    (comment 2 "Generated by kicad/make_schematic.py - edit the script, not this file"))\n'
       f'  (lib_symbols\n{lib_symbols}  )\n' + "".join(items) +
       '  (sheet_instances (path "/" (page "1")))\n)\n')

OUT.mkdir(exist_ok=True)
(OUT / f"{PROJECT}.kicad_sch").write_text(sch, encoding="utf-8")
pro = OUT / f"{PROJECT}.kicad_pro"
pj = json.loads(pro.read_text(encoding="utf-8")) if pro.exists() else {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1}}
classes = pj.setdefault("net_settings", {}).setdefault("classes", [])
default = next((c for c in classes if c.get("name") == "Default"), None)
if default is None:
    default = {"name": "Default", "priority": 2147483647}
    classes.append(default)
default.update({"clearance": 0.4, "track_width": 0.8, "via_diameter": 1.2, "via_drill": 0.6})   # same supplier rules as the P10 box
pj.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {}).update(
    {"min_clearance": 0.4, "min_track_width": 0.5})
pro.write_text(json.dumps(pj, indent=2) + "\n", encoding="utf-8")
(OUT / "sym-lib-table").write_text(f'(sym_lib_table\n  (version 7)\n  (lib (name "{LIBNAME}")(type "KiCad")(uri "${{KIPRJMOD}}/../{LIBNAME}.kicad_sym")(options "")(descr "Token dispenser modules"))\n)\n', encoding="utf-8")
(OUT / "fp-lib-table").write_text(f'(fp_lib_table\n  (version 7)\n  (lib (name "{LIBNAME}")(type "KiCad")(uri "${{KIPRJMOD}}/../{LIBNAME}.pretty")(options "")(descr "Token dispenser modules"))\n)\n', encoding="utf-8")
print(f"wrote {OUT / (PROJECT + '.kicad_sch')}")
