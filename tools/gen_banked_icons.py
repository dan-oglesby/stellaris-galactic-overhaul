#!/usr/bin/env python3
"""Generate the Banked Credits icon set from vanilla's Trade icons.

THE BUG THIS FIXES (UX-AUDIT.md finding 1)
error.log on every launch: "Did not find an icon for resource: go_banked_credits", plus nine
"Missing modifier icon" lines. For resources the engine reads the FILE
gfx/interface/icons/resources/<key>.dds (and _grey, _large) DIRECTLY - it never consults the
GFX_resource_go_banked_credits sprite the mod defined, which is why pointing that sprite at
trade.dds fixed nothing. Modifier icons are read the same way, from
gfx/interface/icons/modifiers/mod_<...>.dds.

So the fix is twelve files at the paths the engine actually reads: three resource icons and the
nine generic per-resource modifier icons vanilla ships for every resource (cost_add, cost_mult,
logistics_mult, produces_add, produces_mult, produces_mult_negative, upkeep_add, upkeep_mult, and
mod_resource_<key>_mult). That nine matches the audit's count exactly.

WHY A RECOLOUR, AND WHY THIS COLOUR
The audit also noted that even a working reuse of trade.dds would make Banked Credits look
identical to Trade. This derives from Trade's own icons - so the shape and shading stay in
vanilla's exact style - and moves them to a hue no vanilla resource uses. Measured median hues of
the vanilla resource icons: minerals 1, consumer goods 18, energy 43, food 104, unity 176,
trade 194, alloys 205, influence 256. The largest empty arc is between influence and minerals;
its midpoint, ~308 (magenta), is used. Gold was the obvious banking colour and was rejected
because energy credits - the actual currency - already sit at 43.

This is a RECOLOUR, not original art. The glyph is still Trade's. It is distinguishable at a
glance in the topbar, which is what the bug costs today, but drawing a proper Banked Credits glyph
remains the full fix (UX-AUDIT plan item A).

ONLY TRADE'S OWN HUE BAND IS SHIFTED. Modifier icons carry semantic colour - red for negative,
green for positive - and a blanket hue rotation would turn a red "this is bad" marker some other
colour. Pixels outside Trade's band are left exactly as vanilla drew them.

Reads vanilla, writes into this repo's gfx/. Never writes into the game install.

Usage:
    python tools/gen_banked_icons.py            # generate
    python tools/gen_banked_icons.py --check    # report whether the files exist and are current
"""

import argparse
import colorsys
import os
import struct
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is required: pip install Pillow")

GAME = os.environ.get(
    "STELLARIS_GAME", r"C:\Program Files (x86)\Steam\steamapps\common\Stellaris")
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

KEY = "go_banked_credits"
SRC_KEY = "trade"

SRC_HUE = 194.0     # measured median hue of vanilla trade.dds
DST_HUE = 308.0     # midpoint of the influence(256)-minerals(361) gap
BAND = 35.0         # pixels within SRC_HUE +/- BAND are recoloured; everything else untouched
SHIFT = DST_HUE - SRC_HUE

RESOURCE_ICONS = ["", "_grey", "_large"]
MODIFIER_SUFFIXES = [
    "cost_add", "cost_mult", "logistics_mult", "produces_add", "produces_mult",
    "produces_mult_negative", "upkeep_add", "upkeep_mult",
]


def jobs():
    """(source path, destination path) for all twelve icons."""
    res_src = os.path.join(GAME, "gfx", "interface", "icons", "resources")
    res_dst = os.path.join(REPO, "gfx", "interface", "icons", "resources")
    mod_src = os.path.join(GAME, "gfx", "interface", "icons", "modifiers")
    mod_dst = os.path.join(REPO, "gfx", "interface", "icons", "modifiers")
    out = []
    for suf in RESOURCE_ICONS:
        out.append((os.path.join(res_src, SRC_KEY + suf + ".dds"),
                    os.path.join(res_dst, KEY + suf + ".dds")))
    out.append((os.path.join(mod_src, "mod_resource_%s_mult.dds" % SRC_KEY),
                os.path.join(mod_dst, "mod_resource_%s_mult.dds" % KEY)))
    for suf in MODIFIER_SUFFIXES:
        out.append((os.path.join(mod_src, "mod_%s_%s.dds" % (SRC_KEY, suf)),
                    os.path.join(mod_dst, "mod_%s_%s.dds" % (KEY, suf))))
    return out


def hue_distance(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def recolour(im):
    """Shift only Trade-band pixels; preserve alpha, value and every off-band colour."""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    changed = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            hh, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if s < 0.15:
                continue                      # greys and near-greys stay exactly as drawn
            if hue_distance(hh * 360.0, SRC_HUE) > BAND:
                continue                      # semantic red/green markers stay untouched
            nh = ((hh * 360.0 + SHIFT) % 360.0) / 360.0
            nr, ng, nb = colorsys.hsv_to_rgb(nh, s, v)
            px[x, y] = (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)), a)
            changed += 1
    return im, changed


def write_dds(im, path):
    """Uncompressed 32-bit BGRA DDS, matching vanilla's own resource icons (fourcc 0, 32 bpp).

    Written by hand rather than through Pillow's DDS encoder so the format is guaranteed to match
    what vanilla ships, rather than whatever compression an encoder chooses by default.
    """
    im = im.convert("RGBA")
    w, h = im.size
    DDSD_CAPS, DDSD_HEIGHT, DDSD_WIDTH, DDSD_PITCH, DDSD_PIXELFORMAT = 0x1, 0x2, 0x4, 0x8, 0x1000
    DDPF_ALPHAPIXELS, DDPF_RGB = 0x1, 0x40
    DDSCAPS_TEXTURE = 0x1000
    header = struct.pack(
        "<4sIIIIIII44sIIIIIIIIIIIII",
        b"DDS ", 124,
        DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PITCH | DDSD_PIXELFORMAT,
        h, w, w * 4, 0, 0, b"\x00" * 44,
        32, DDPF_RGB | DDPF_ALPHAPIXELS, 0, 32,
        0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000,
        DDSCAPS_TEXTURE, 0, 0, 0, 0,
    )
    raw = im.tobytes("raw", "BGRA")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(header + raw)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)

    missing_src = [s for s, _ in jobs() if not os.path.exists(s)]
    if missing_src:
        print("vanilla source icons not found (has the game updated?):")
        for s in missing_src:
            print("  ", s)
        return 2

    if a.check:
        stale = [d for s, d in jobs()
                 if not os.path.exists(d) or os.path.getmtime(d) < os.path.getmtime(s)]
        if stale:
            print("STALE or missing (%d) - run without --check:" % len(stale))
            for d in stale:
                print("  ", os.path.relpath(d, REPO))
            return 1
        print("OK: all %d Banked Credits icons present and newer than their vanilla sources"
              % len(jobs()))
        return 0

    total = 0
    for src, dst in jobs():
        im, n = recolour(Image.open(src))
        write_dds(im, dst)
        total += n
        print("  %-52s %3d px recoloured  %dx%d" % (os.path.relpath(dst, REPO), n, *im.size))
    print("wrote %d icons; %d pixels moved from hue %d to %d"
          % (len(jobs()), total, SRC_HUE, DST_HUE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
