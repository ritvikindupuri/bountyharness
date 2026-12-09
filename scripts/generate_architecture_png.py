#!/usr/bin/env python3
"""Generate docs/architecture.png — text-sized cards, orthogonal zero-crossing routes."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "architecture.png"
DOCKER_LOGO_PNG = ROOT / "docs/assets/docker-whale.png"
DOCKER_LOGO_SVG = ROOT / "docs/assets/docker-whale.svg"
W, H = 2400, 1500
MARGIN = 52
PAD_X, PAD_Y = 24, 18
ICON_W = 72
TEXT_X_OFF = ICON_W + 18

BG = (248, 250, 253)
DOCKER_BG = (240, 247, 255)
DOCKER_BORDER = (36, 150, 237)
CARD = (255, 255, 255)
CARD_BORDER = (80, 120, 180)
TEXT = (20, 28, 45)
SUB = (90, 100, 115)
FLOW = (28, 110, 92)
FLOW_BLOCK = (200, 55, 55)
AUDIT = (95, 60, 160)
AUDIT_BRIGHT = (130, 85, 200)


def font(sz: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    name = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    p = Path(name)
    return ImageFont.truetype(str(p), sz) if p.exists() else ImageFont.load_default()


def text_w(s: str, fnt) -> float:
    return fnt.getlength(s) if hasattr(fnt, "getlength") else len(s) * 12


def make_box(x: int, y: int, title: str, subtitle: str, width: int) -> dict:
    h = PAD_Y * 2 + 58
    return {"box": (x, y, x + width, y + h), "title": title, "sub": subtitle, "w": width}


def measure_width(title: str, subtitle: str, min_w: int) -> int:
    ft, fs = font(24, True), font(18)
    need = int(max(text_w(title, ft), text_w(subtitle, fs))) + TEXT_X_OFF + PAD_X * 2 + 8
    return max(min_w, need)


# --- icons (same as before, abbreviated) ---


def draw_person(d, r):
    cx = (r[0] + r[2]) // 2
    d.ellipse((cx - 14, r[1] + 10, cx + 14, r[1] + 38), fill=(70, 130, 200))
    d.pieslice((cx - 26, r[1] + 40, cx + 26, r[3] - 8), 180, 0, fill=(70, 130, 200))


def draw_shield(d, r):
    cx = (r[0] + r[2]) // 2
    d.polygon(
        [(cx, r[1] + 8), (r[2] - 8, r[1] + 26), (r[2] - 12, r[3] - 14), (cx, r[3] - 6),
         (r[0] + 12, r[3] - 14), (r[0] + 8, r[1] + 26)],
        fill=(45, 120, 200), outline=(20, 70, 140),
    )
    d.line([(cx - 12, r[1] + 40), (cx + 12, r[1] + 40)], fill=(255, 255, 255), width=3)
    d.line([(cx, r[1] + 34), (cx, r[3] - 24)], fill=(255, 255, 255), width=3)


def draw_robot(d, r, color):
    d.rounded_rectangle((r[0] + 8, r[1] + 22, r[2] - 8, r[3] - 10), radius=8, fill=color)
    d.ellipse((r[0] + 16, r[1] + 32, r[0] + 28, r[1] + 44), fill=(255, 255, 255))
    d.ellipse((r[2] - 28, r[1] + 32, r[2] - 16, r[1] + 44), fill=(255, 255, 255))
    d.rectangle((r[0] + 18, r[1] + 10, r[2] - 18, r[1] + 22), fill=color)


def draw_log(d, r):
    d.rounded_rectangle((r[0] + 10, r[1] + 12, r[2] - 10, r[3] - 12), radius=6, fill=(250, 245, 230), outline=AUDIT, width=2)
    for i, yy in enumerate(range(r[1] + 28, r[3] - 16, 11)):
        d.line([(r[0] + 16, yy), (r[2] - 16 - i * 2, yy)], fill=AUDIT, width=2)


def draw_cloud(d, r):
    d.ellipse((r[0] + 10, r[1] + 28, r[0] + 36, r[1] + 54), fill=(100, 170, 230))
    d.ellipse((r[0] + 28, r[1] + 18, r[0] + 56, r[1] + 48), fill=(100, 170, 230))
    d.ellipse((r[0] + 48, r[1] + 28, r[2] - 10, r[1] + 56), fill=(100, 170, 230))


def draw_target(d, r):
    cx, cy = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
    for rad, col in ((24, (220, 80, 80)), (16, (255, 255, 255)), (9, (220, 80, 80)), (3, (255, 255, 255))):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col)


def draw_platform(d, r):
    d.rounded_rectangle((r[0] + 10, r[1] + 28, r[2] - 10, r[3] - 14), radius=8, fill=(60, 180, 120), outline=(30, 120, 80), width=2)
    d.polygon([(r[0] + 22, r[1] + 16), (r[2] - 22, r[1] + 16), (r[2] - 16, r[1] + 28), (r[0] + 16, r[1] + 28)], fill=(40, 140, 95))


def draw_block(d, r):
    cx, cy = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
    d.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), outline=FLOW_BLOCK, width=4)
    d.line([(r[0] + 16, r[1] + 16), (r[2] - 16, r[3] - 16)], fill=FLOW_BLOCK, width=5)
    d.line([(r[2] - 16, r[1] + 16), (r[0] + 16, r[3] - 16)], fill=FLOW_BLOCK, width=5)


def draw_approval(d, r):
    d.rounded_rectangle((r[0] + 10, r[1] + 20, r[2] - 10, r[3] - 16), radius=10, fill=(255, 236, 200), outline=(200, 140, 40), width=2)
    d.text((r[0] + 86, r[1] + 36), "?", fill=(160, 100, 20), font=font(22, True))


def ensure_docker_logo_png() -> Path:
    if DOCKER_LOGO_PNG.exists():
        return DOCKER_LOGO_PNG
    if DOCKER_LOGO_SVG.exists():
        try:
            import cairosvg

            cairosvg.svg2png(
                url=str(DOCKER_LOGO_SVG),
                write_to=str(DOCKER_LOGO_PNG),
                output_width=128,
                output_height=128,
            )
        except Exception:
            pass
    return DOCKER_LOGO_PNG


def paste_docker_logo(img: Image.Image, x: int, y: int, size: int = 68) -> None:
    path = ensure_docker_logo_png()
    if not path.exists():
        return
    logo = Image.open(path).convert("RGBA")
    logo = logo.resize((size, size), Image.Resampling.LANCZOS)
    img.paste(logo, (x, y), logo)


def draw_card(d, node: dict, icon_fn) -> None:
    box = node["box"]
    d.rounded_rectangle(box, radius=16, fill=CARD, outline=CARD_BORDER, width=2)
    h = box[3] - box[1]
    ir = (box[0] + 12, box[1] + (h - ICON_W) // 2, box[0] + 12 + ICON_W, box[1] + (h + ICON_W) // 2)
    icon_fn(d, ir)
    ft, fs = font(24, True), font(18)
    d.text((box[0] + TEXT_X_OFF, box[1] + PAD_Y), node["title"], fill=TEXT, font=ft)
    d.text((box[0] + TEXT_X_OFF, box[1] + PAD_Y + 30), node["sub"], fill=SUB, font=fs)


def cx(b):
    return (b[0] + b[2]) // 2


def cy(b):
    return (b[1] + b[3]) // 2


def right(b):
    return b[2], cy(b)


def left(b):
    return b[0], cy(b)


def top(b):
    return cx(b), b[1]


def bottom(b):
    return cx(b), b[3]


def poly(d, pts, color, w=4):
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=color, width=w)


def seg_mid(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)


def ortho_pts(points: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Ensure each segment is axis-aligned (insert corners if needed)."""
    out = [points[0]]
    for p in points[1:]:
        prev = out[-1]
        if prev[0] != p[0] and prev[1] != p[1]:
            out.append((p[0], prev[1]))
        out.append(p)
    return out


def arrow_head(d, a, b, color):
    x1, y1 = a
    x2, y2 = b
    if abs(x2 - x1) >= abs(y2 - y1):
        tx = x2 - 14 if x2 > x1 else x2 + 14
        d.polygon([(x2, y2), (tx, y2 - 8), (tx, y2 + 8)], fill=color)
    else:
        ty = y2 - 14 if y2 > y1 else y2 + 14
        d.polygon([(x2, y2), (x2 - 8, ty), (x2 + 8, ty)], fill=color)


def draw_badge(d, pos, num, color=FLOW):
    x, y = pos
    r = 24
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255), outline=color, width=3)
    fnt = font(22, True)
    d.text((x - text_w(num, fnt) / 2, y - 15), num, fill=color, font=fnt)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    title = "BountyHarness — System Architecture"
    ft = font(36, True)
    d.text(((W - text_w(title, ft)) / 2, 32), title, fill=TEXT, font=ft)

    dock_x1, dock_y1, dock_x2, dock_y2 = 270, 130, 1870, 980
    row_top_y, row_mid_y, row_bot_y = 210, 485, 785
    gap = 22

    ext_w = measure_width("Platform", "H1 / Bugcrowd", 260)
    ext_x = W - MARGIN - ext_w

    hunter_w = measure_width("Hunter", "CLI / MCP", 220)
    hunter = make_box(MARGIN, 510, "Hunter", "CLI / MCP", hunter_w)

    approval_w = measure_width("Approval", "Intrusive gate", 250)
    approval = make_box(330, row_top_y, "Approval", "Intrusive gate", approval_w)
    scope_w = measure_width("Scope Guard", "Default-deny", 300)
    scope = make_box(760, row_top_y - 6, "Scope Guard", "Default-deny", scope_w)

    pipeline_x1 = 310
    spine_x = dock_x2 - 130
    n = 5
    slot = (spine_x - pipeline_x1 - gap * (n - 1)) // n
    agent_defs = [
        ("Recon", "Hosts & assets", (90, 150, 210)),
        ("Surface Map", "Endpoints", (100, 160, 120)),
        ("Bug Hunters", "IDOR / XSS…", (130, 110, 190)),
        ("Verifier", "Reproduce", (110, 140, 170)),
        ("Reporter", "Draft report", (90, 130, 150)),
    ]
    agents = []
    ax = pipeline_x1
    for t, s, col in agent_defs:
        w = max(measure_width(t, s, 240), slot)
        node = make_box(ax, row_mid_y, t, s, w)
        agents.append((node, col))
        ax = node["box"][2] + gap

    llm_w = measure_width("LLM API", "BYOK models", 250)
    llm = make_box(330, row_bot_y, "LLM API", "BYOK models", llm_w)
    log_w = measure_width("Action Log", "Append-only", 260)
    log = make_box(dock_x2 - log_w - 40, row_bot_y, "Action Log", "Append-only", log_w)

    hb, ab, sb = hunter["box"], approval["box"], scope["box"]
    exit9_y = sb[1] + max(14, (sb[3] - sb[1]) // 3)
    exit10_y = sb[3] - max(14, (sb[3] - sb[1]) // 3)
    card_h = PAD_Y * 2 + 58
    target = make_box(ext_x, exit9_y - card_h // 2, "In-scope", "Authorized target", ext_w)
    blocked = make_box(ext_x, 490, "Blocked", "Out of scope", ext_w)
    platform = make_box(ext_x, 735, "Platform", "H1 / Bugcrowd", ext_w)
    boxes = [a[0]["box"] for a in agents]
    rb, surb, bugb, vb, repb = boxes
    lb, logb = llm["box"], log["box"]
    tb, bb, pb = target["box"], blocked["box"], platform["box"]

    L_review = 1110
    L_submit = 1295
    L_import_y = sb[1] + 28
    import_x = dock_x1 - 18
    egress_x = ext_x - 56
    agent_bottom = max(b[3] for b in boxes)
    audit_bus_y = agent_bottom + 32
    llm_bus_y = (bugb[3] + lb[1]) // 2
    pipe_y = cy(rb)

    badges: list[tuple[tuple[int, int], str, tuple[int, int, int]]] = []

    def add_route(
        pts,
        num,
        color=FLOW,
        *,
        badge_seg: int = 0,
        bidir: bool = False,
        width: int = 4,
    ) -> list[tuple[int, int]]:
        pts = ortho_pts(pts)
        poly(d, pts, color, width)
        arrow_head(d, pts[-2], pts[-1], color)
        if bidir:
            arrow_head(d, pts[1], pts[0], color)
        seg = max(0, min(badge_seg, len(pts) - 2))
        badges.append((seg_mid(pts[seg], pts[seg + 1]), num, color))
        return pts

    # --- routes under cards ---
    d.rounded_rectangle((dock_x1, dock_y1, dock_x2, dock_y2), radius=22, fill=DOCKER_BG, outline=DOCKER_BORDER, width=4)
    paste_docker_logo(img, dock_x1 + 14, dock_y1 + 44, size=68)

    add_route(
        [right(hb), (import_x, cy(hb)), (import_x, L_import_y), (sb[0], L_import_y)],
        "1",
        badge_seg=1,
    )
    elbow2 = max(hb[2], ab[2]) + 42
    add_route(
        [right(hb), (elbow2, cy(hb)), (elbow2, cy(ab)), left(ab)],
        "2",
        badge_seg=1,
    )
    ch3 = row_mid_y - 62
    add_route(
        [bottom(ab), (cx(ab), ch3), (cx(rb), ch3), (cx(rb), rb[1])],
        "3",
        badge_seg=1,
    )
    add_route([right(rb), left(surb)], "4", badge_seg=0)
    add_route([right(surb), left(bugb)], "5", badge_seg=0)
    add_route([right(bugb), left(vb)], "6", badge_seg=0)
    add_route([right(vb), left(repb)], "11", badge_seg=0)

    # 7 — visible audit bus below pipeline → spine → Action Log
    audit_spine_x = logb[0] - 36
    for b in [rb, surb, bugb, vb, repb]:
        poly(d, [(cx(b), b[3]), (cx(b), audit_bus_y)], AUDIT_BRIGHT, 5)
    poly(d, [(cx(rb), audit_bus_y), (audit_spine_x, audit_bus_y)], AUDIT_BRIGHT, 6)
    poly(d, [(audit_spine_x, audit_bus_y), (audit_spine_x, cy(logb))], AUDIT_BRIGHT, 6)
    add_route(
        [(audit_spine_x, cy(logb)), left(logb)],
        "7",
        color=AUDIT_BRIGHT,
        badge_seg=0,
        width=6,
    )

    shelf8 = agent_bottom + 50
    add_route(
        [top(bugb), (cx(bugb), shelf8), (cx(sb), shelf8), (cx(sb), sb[3])],
        "8",
        badge_seg=1,
    )

    srx = sb[2]
    add_route([(srx, exit9_y), (tb[0], exit9_y)], "9", badge_seg=0)
    drop10_x = bb[0] - 58
    add_route(
        [(srx, exit10_y), (drop10_x, exit10_y), (drop10_x, cy(bb)), (bb[0], cy(bb))],
        "10",
        color=FLOW_BLOCK,
        badge_seg=1,
    )

    add_route(
        [bottom(bugb), (cx(bugb), llm_bus_y), (cx(lb), llm_bus_y), top(lb)],
        "12",
        badge_seg=1,
        bidir=True,
    )

    # 13 — Reporter right edge, down container inner-right rail (clears Action Log)
    inner_right = max(logb[2] + 36, dock_x2 - 46)
    add_route(
        [
            right(repb),
            (inner_right, cy(repb)),
            (inner_right, L_review),
            (cx(hb), L_review),
            bottom(hb),
        ],
        "13",
        badge_seg=1,
    )
    add_route(
        [bottom(hb), (cx(hb), L_submit), (egress_x, L_submit), (egress_x, cy(pb)), left(pb)],
        "14",
        badge_seg=1,
    )

    # --- cards on top of routes ---
    draw_card(d, hunter, draw_person)
    draw_card(d, approval, draw_approval)
    draw_card(d, scope, draw_shield)
    for node, col in agents:
        draw_card(d, node, lambda dr, ir, c=col: draw_robot(dr, ir, c))
    draw_card(d, llm, draw_cloud)
    draw_card(d, log, draw_log)
    draw_card(d, target, draw_target)
    draw_card(d, blocked, draw_block)
    draw_card(d, platform, draw_platform)

    d.text(
        (dock_x1 + 88, dock_y1 + 52),
        "Docker container — BountyHarness runtime",
        fill=DOCKER_BORDER,
        font=font(21, True),
    )

    for pos, num, color in badges:
        draw_badge(d, pos, num, color)

    cap = "Figure 1 — BountyHarness data and control flow"
    fc = font(22)
    d.text(((W - text_w(cap, fc)) / 2, H - 48), cap, fill=SUB, font=fc)

    for nm in (hunter, target, blocked, platform, log, llm):
        assert nm["box"][2] <= W - MARGIN, f"{nm['title']} clips canvas"

    img.save(OUT, format="PNG")
    print(f"Wrote {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()