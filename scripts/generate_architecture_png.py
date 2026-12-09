#!/usr/bin/env python3
"""Generate docs/architecture.png — clean grid layout with labeled arrows."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "architecture.png"
DOCKER_LOGO_PNG = ROOT / "docs/assets/docker-whale.png"

W, H = 2400, 1350
MARGIN = 56

BG = (248, 250, 253)
DOCKER_FILL = (236, 245, 255)
DOCKER_EDGE = (36, 150, 237)
CARD = (255, 255, 255)
CARD_EDGE = (72, 108, 168)
TEXT = (18, 26, 42)
SUB = (88, 98, 112)
FLOW = (24, 118, 92)
BLOCK = (198, 52, 52)
MUTED = (110, 100, 150)
LABEL_SZ = 22
BADGE_R = 22
ICON = 64
TITLE_SZ = 24
SUB_SZ = 18


def font(sz: int, bold: bool = False):
    name = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    p = Path(name)
    return ImageFont.truetype(str(p), sz) if p.exists() else ImageFont.load_default()


def tw(s: str, fnt) -> float:
    return fnt.getlength(s) if hasattr(fnt, "getlength") else len(s) * 10


def paste_docker(img: Image.Image, x: int, y: int, size: int = 64) -> None:
    if not DOCKER_LOGO_PNG.exists():
        return
    logo = Image.open(DOCKER_LOGO_PNG).convert("RGBA")
    logo = logo.resize((size, size), Image.Resampling.LANCZOS)
    img.paste(logo, (x, y), logo)


# --- icons ---


def person(d, box):
    x1, y1, x2, y2 = box
    cx = (x1 + x2) // 2
    d.ellipse((cx - 14, y1 + 14, cx + 14, y1 + 42), fill=(65, 125, 195))
    d.pieslice((cx - 24, y1 + 44, cx + 24, y2 - 10), 180, 0, fill=(65, 125, 195))


def robot(d, box, rgb):
    x1, y1, x2, y2 = box
    d.rounded_rectangle((x1 + 10, y1 + 28, x2 - 10, y2 - 12), radius=8, fill=rgb)
    d.ellipse((x1 + 18, y1 + 38, x1 + 30, y1 + 50), fill=(255, 255, 255))
    d.ellipse((x2 - 30, y1 + 38, x2 - 18, y1 + 50), fill=(255, 255, 255))


def shield_bar(d, box):
    x1, y1, x2, y2 = box
    d.rounded_rectangle(box, radius=14, fill=(220, 235, 252), outline=(40, 110, 190), width=3)
    ix = x1 + 24
    d.polygon(
        [(ix + 20, y1 + 16), (ix + 44, y1 + 30), (ix + 40, y2 - 18), (ix + 20, y2 - 10), (ix, y2 - 18), (ix - 4, y1 + 30)],
        fill=(45, 115, 200),
    )


def log_bar(d, box):
    x1, y1, x2, y2 = box
    d.rounded_rectangle(box, radius=14, fill=(252, 248, 238), outline=MUTED, width=3)
    for i, yy in enumerate(range(y1 + 22, y2 - 14, 12)):
        d.line([(x1 + 80, yy), (x2 - 40 - i * 4, yy)], fill=MUTED, width=2)


def cloud(d, box):
    x1, y1, x2, y2 = box
    mx, my = (x1 + x2) // 2, (y1 + y2) // 2
    d.ellipse((x1 + 6, my - 6, mx + 10, y2 - 8), fill=(95, 165, 225))
    d.ellipse((mx - 14, y1 + 10, mx + 14, my + 4), fill=(95, 165, 225))
    d.ellipse((mx - 6, my - 4, x2 - 8, y2 - 8), fill=(95, 165, 225))


def gate(d, box):
    x1, y1, x2, y2 = box
    d.rounded_rectangle(box, radius=12, fill=(255, 238, 210), outline=(195, 140, 50), width=2)


def target(d, box):
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    for r, c in ((26, (215, 75, 75)), (17, (255, 255, 255)), (10, (215, 75, 75)), (4, (255, 255, 255))):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)


def block(d, box):
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), outline=BLOCK, width=4)
    d.line([(box[0] + 16, box[1] + 16), (box[2] - 16, box[3] - 16)], fill=BLOCK, width=5)
    d.line([(box[2] - 16, box[1] + 16), (box[0] + 16, box[3] - 16)], fill=BLOCK, width=5)


def platform(d, box):
    d.rounded_rectangle((box[0] + 12, box[1] + 30, box[2] - 12, box[3] - 14), radius=8, fill=(55, 175, 115), outline=(30, 115, 75), width=2)


def card(d, box, title, sub, icon_fn):
    d.rounded_rectangle(box, radius=16, fill=CARD, outline=CARD_EDGE, width=2)
    ih = (box[3] - box[1] - ICON) // 2 + box[1]
    icon_fn(d, (box[0] + 14, ih, box[0] + 14 + ICON, ih + ICON))
    tx = box[0] + 14 + ICON + 14
    d.text((tx, box[1] + 16), title, fill=TEXT, font=font(TITLE_SZ, True))
    d.text((tx, box[1] + 46), sub, fill=SUB, font=font(SUB_SZ))


def bar_card(d, box, title, sub, icon_fn):
    d.rounded_rectangle(box, radius=14, fill=CARD, outline=CARD_EDGE, width=2)
    icon_fn(d, box)
    d.text((box[0] + 78, box[1] + (box[3] - box[1]) // 2 - 26), title, fill=TEXT, font=font(TITLE_SZ, True))
    d.text((box[0] + 78, box[1] + (box[3] - box[1]) // 2 + 4), sub, fill=SUB, font=font(SUB_SZ))


def cx(b):
    return (b[0] + b[2]) // 2


def cy(b):
    return (b[1] + b[3]) // 2


def line_poly(d, pts, color, w=5):
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=color, width=w)


def arrow(d, pts, color):
    line_poly(d, pts, color)
    x1, y1 = pts[-2]
    x2, y2 = pts[-1]
    if abs(x2 - x1) >= abs(y2 - y1):
        t = (x2 - 16 if x2 > x1 else x2 + 16, y2)
        d.polygon([(x2, y2), (t[0], y2 - 9), (t[0], y2 + 9)], fill=color)
    else:
        t = (x2, y2 - 16 if y2 > y1 else y2 + 16)
        d.polygon([(x2, y2), (x2 - 9, t[1]), (x2 + 9, t[1])], fill=color)


def arrow_bidir(d, pts, color):
    arrow(d, pts, color)
    arrow(d, [pts[1], pts[0]], color)


def seg_mid(a, b):
    return ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)


def draw_numbered_arrow(
    d,
    pts,
    num: str,
    label: str,
    color=FLOW,
    badge_seg=0,
    bidir=False,
    label_below: bool = False,
):
    pts = list(pts)
    if bidir:
        arrow_bidir(d, pts, color)
    else:
        arrow(d, pts, color)
    i = max(0, min(badge_seg, len(pts) - 2))
    bx, by = seg_mid(pts[i], pts[i + 1])
    r = BADGE_R
    d.ellipse((bx - r, by - r, bx + r, by + r), fill=(255, 255, 255), outline=color, width=3)
    nf = font(22, True)
    d.text((bx - tw(num, nf) / 2, by - 14), num, fill=color, font=nf)
    lf = font(LABEL_SZ)
    dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
    if abs(dx) >= abs(dy):
        lx, ly = bx, (by + 34 if label_below else by - 38)
    else:
        lx, ly = (bx + 44 if not label_below else bx - tw(label, lf) - 12), by - 10
    d.text((lx - tw(label, lf) / 2, ly), label, fill=TEXT, font=lf)


def labeled_connector(d, pts, label, color=MUTED, badge_seg=0, bidir=False):
    if bidir:
        arrow_bidir(d, pts, color)
    else:
        arrow(d, pts, color)
    i = max(0, min(badge_seg, len(pts) - 2))
    mx, my = seg_mid(pts[i], pts[i + 1])
    lf = font(LABEL_SZ)
    d.text((mx - tw(label, lf) / 2, my - 32), label, fill=SUB, font=lf)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    title = "BountyHarness — System Architecture"
    ft = font(34, True)
    d.text(((W - tw(title, ft)) / 2, 28), title, fill=TEXT, font=ft)

    # --- grid ---
    dock = (320, 118, 1760, 900)
    d.rounded_rectangle(dock, radius=22, fill=DOCKER_FILL, outline=DOCKER_EDGE, width=4)
    paste_docker(img, dock[0] + 16, dock[1] + 14, 62)
    d.text((dock[0] + 88, dock[1] + 18), "Docker container — BountyHarness runtime", fill=DOCKER_EDGE, font=font(20, True))

    hunter_w = 248
    hunter = (MARGIN, 470, MARGIN + hunter_w, 598)
    card(d, hunter, "Hunter", "CLI / MCP", person)

    ext_w = 268
    ext_x = W - MARGIN - ext_w
    row_top = 200
    row_mid = 400
    row_scope = 640
    row_log = 750
    inner_l, inner_r = dock[0] + 48, dock[2] - 48

    approval = (inner_l, row_top, inner_l + 320, row_top + 100)
    llm = (inner_r - 320, row_top, inner_r, row_top + 100)
    card(d, approval, "Approval Gate", "Intrusive actions", gate)
    card(d, llm, "LLM", "Optional / BYOK", cloud)

    names = [
        ("Recon", "Hosts & assets", (88, 145, 205)),
        ("Surface Map", "Endpoints", (98, 158, 118)),
        ("Bug Hunters", "Bug classes", (128, 108, 188)),
        ("Verifier", "Reproduce", (108, 138, 168)),
        ("Reporter", "Draft report", (92, 128, 148)),
    ]
    n = len(names)
    gap = 36
    slot = (inner_r - inner_l - gap * (n - 1)) // n
    pipeline = []
    x = inner_l
    for title, sub, col in names:
        box = (x, row_mid, x + slot, row_mid + 118)
        card(d, box, title, sub, lambda dr, b, c=col: robot(dr, b, c))
        pipeline.append(box)
        x += slot + gap

    scope = (inner_l, row_scope, inner_r, row_scope + 88)
    log = (inner_l, row_log, inner_r, row_log + 76)
    bar_card(d, scope, "Scope Guard", "Default-deny — every outbound request", shield_bar)
    bar_card(d, log, "Action Log", "Append-only audit trail", log_bar)

    y9 = scope[1] + 30
    tgt = (ext_x, y9 - 44, ext_x + ext_w, y9 + 44)
    blk = (ext_x, y9 + 72, ext_x + ext_w, y9 + 160)
    y10 = cy(blk)
    plat = (ext_x, dock[3] - 20, ext_x + ext_w, dock[3] + 68)
    card(d, tgt, "In-scope", "Authorized target", target)
    card(d, blk, "Blocked", "Out of scope", block)
    card(d, plat, "Platform", "H1 / Bugcrowd", platform)

    py = cy(pipeline[0])
    rail_draft = 980
    rail_submit = H - 72

    # --- arrows on top ---
    # 1 Program scope
    draw_numbered_arrow(
        d,
        [(hunter[2], py), (pipeline[0][0], py)],
        "1",
        "Program scope",
        badge_seg=0,
        label_below=True,
    )
    for i in range(4):
        draw_numbered_arrow(
            d,
            [(pipeline[i][2], py), (pipeline[i + 1][0], py)],
            str(i + 2),
            ["Live assets", "Endpoints", "Candidate bugs", "Verified bugs"][i],
            badge_seg=0,
            label_below=True,
        )

    edge_x = inner_r - 26
    # 6 Draft report — along container right edge, below Action Log
    draw_numbered_arrow(
        d,
        [
            (pipeline[-1][2], py),
            (edge_x, py),
            (edge_x, rail_draft),
            (cx(hunter), rail_draft),
            (cx(hunter), hunter[3]),
        ],
        "6",
        "Draft report",
        badge_seg=2,
    )

    # 7 Submit — canvas bottom rail
    draw_numbered_arrow(
        d,
        [
            (cx(hunter), hunter[3]),
            (cx(hunter), rail_submit),
            (cx(plat), rail_submit),
            (cx(plat), plat[3]),
        ],
        "7",
        "Submit",
        badge_seg=1,
    )

    # 8 Every request — merge bus to scope bar
    bus_y = row_scope - 42
    merge_x = cx(scope)
    for b in pipeline:
        line_poly(d, [(cx(b), b[3]), (cx(b), bus_y)], FLOW, 4)
    line_poly(d, [(cx(pipeline[0]), bus_y), (cx(pipeline[-1]), bus_y)], FLOW, 5)
    draw_numbered_arrow(d, [(merge_x, bus_y), (merge_x, scope[1])], "8", "Every request", badge_seg=0)

    # 9 Allowed — horizontal at y9 (In-scope center aligned)
    draw_numbered_arrow(d, [(scope[2], y9), (tgt[0], y9)], "9", "Allowed", badge_seg=0)

    # 10 Out of scope — separate horizontal at y10 (red)
    draw_numbered_arrow(d, [(scope[2], y10), (blk[0], y10)], "10", "Out of scope", color=BLOCK, badge_seg=0)

    # 11 Logged — scope to log
    draw_numbered_arrow(
        d,
        [(cx(scope), scope[3]), (cx(log), log[1])],
        "11",
        "Logged",
        color=MUTED,
        badge_seg=0,
    )

    # Unnumbered connectors
    appr_y = cy(approval)
    labeled_connector(
        d,
        [(approval[0], appr_y), (hunter[2], appr_y), (hunter[2], cy(hunter))],
        "Approve risky tests",
        color=(180, 130, 60),
        bidir=True,
        badge_seg=0,
    )
    labeled_connector(
        d,
        [(cx(llm), llm[3]), (cx(llm), py + 52), (cx(pipeline[2]), py + 52), (cx(pipeline[2]), pipeline[2][1])],
        "Optional reasoning",
        color=(90, 140, 200),
        bidir=True,
        badge_seg=2,
    )

    cap = "Figure 1 — BountyHarness data and control flow"
    fc = font(20)
    d.text(((W - tw(cap, fc)) / 2, H - 40), cap, fill=SUB, font=fc)

    img.save(OUT, format="PNG")
    print(f"Wrote {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()