#!/usr/bin/env python3
"""Generate docs/architecture.png — lane layout, icons, orthogonal numbered flows."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "architecture.png"
W, H = 2400, 1500
BG = (248, 250, 253)
DOCKER_BG = (240, 247, 255)
DOCKER_BORDER = (36, 150, 237)
CARD = (255, 255, 255)
CARD_BORDER = (80, 120, 180)
TEXT = (20, 28, 45)
SUB = (90, 100, 115)
FLOW = (28, 110, 92)
FLOW_BLOCK = (200, 55, 55)
AUDIT = (120, 90, 170)


def font(sz: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    name = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    p = Path(name)
    if p.exists():
        return ImageFont.truetype(str(p), sz)
    return ImageFont.load_default()


def card(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], title: str, sub: str) -> None:
    d.rounded_rectangle(box, radius=18, fill=CARD, outline=CARD_BORDER, width=2)
    d.text((box[0] + 96, box[1] + 22), title, fill=TEXT, font=font(26, True))
    d.text((box[0] + 96, box[1] + 56), sub, fill=SUB, font=font(19))


def icon_area(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    return (box[0] + 12, box[1] + 14, box[0] + 84, box[1] + 86)


def draw_person(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    cx = (r[0] + r[2]) // 2
    d.ellipse((cx - 12, r[1] + 8, cx + 12, r[1] + 32), fill=(70, 130, 200))
    d.pieslice((cx - 22, r[1] + 34, cx + 22, r[1] + 82), 180, 0, fill=(70, 130, 200))


def draw_shield(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    cx = (r[0] + r[2]) // 2
    d.polygon(
        [
            (cx, r[1] + 6),
            (r[2] - 6, r[1] + 22),
            (r[2] - 10, r[3] - 12),
            (cx, r[3] - 4),
            (r[0] + 10, r[3] - 12),
            (r[0] + 6, r[1] + 22),
        ],
        fill=(45, 120, 200),
        outline=(20, 70, 140),
    )
    d.line([(cx - 10, r[1] + 36), (cx + 10, r[1] + 36)], fill=(255, 255, 255), width=3)
    d.line([(cx, r[1] + 30), (cx, r[3] - 22)], fill=(255, 255, 255), width=3)


def draw_robot(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int], accent: tuple[int, int, int]) -> None:
    d.rounded_rectangle((r[0] + 10, r[1] + 18, r[2] - 10, r[3] - 8), radius=8, fill=accent)
    d.ellipse((r[0] + 18, r[1] + 28, r[0] + 28, r[1] + 38), fill=(255, 255, 255))
    d.ellipse((r[2] - 28, r[1] + 28, r[2] - 18, r[1] + 38), fill=(255, 255, 255))
    d.rectangle((r[0] + 22, r[1] + 8, r[2] - 22, r[1] + 18), fill=accent)


def draw_log(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    d.rounded_rectangle((r[0] + 12, r[1] + 8, r[2] - 8, r[3] - 6), radius=6, fill=(250, 245, 230), outline=AUDIT, width=2)
    for i, yy in enumerate(range(r[1] + 22, r[3] - 12, 10)):
        d.line([(r[0] + 18, yy), (r[2] - 14 - i * 3, yy)], fill=AUDIT, width=2)


def draw_cloud(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    d.ellipse((r[0] + 8, r[1] + 22, r[0] + 32, r[1] + 46), fill=(100, 170, 230))
    d.ellipse((r[0] + 22, r[1] + 14, r[0] + 48, r[1] + 40), fill=(100, 170, 230))
    d.ellipse((r[0] + 36, r[1] + 22, r[2] - 8, r[1] + 48), fill=(100, 170, 230))


def draw_target(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    cx, cy = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
    for rad, col in ((26, (220, 80, 80)), (18, (255, 255, 255)), (10, (220, 80, 80)), (4, (255, 255, 255))):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col)


def draw_platform(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    d.rounded_rectangle((r[0] + 8, r[1] + 20, r[2] - 8, r[3] - 10), radius=8, fill=(60, 180, 120), outline=(30, 120, 80), width=2)
    d.polygon([(r[0] + 20, r[1] + 12), (r[2] - 20, r[1] + 12), (r[2] - 14, r[1] + 22), (r[0] + 14, r[1] + 22)], fill=(40, 140, 95))


def draw_block(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    cx, cy = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
    d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), outline=FLOW_BLOCK, width=4)
    d.line([(r[0] + 14, r[1] + 14), (r[2] - 14, r[3] - 14)], fill=FLOW_BLOCK, width=6)
    d.line([(r[2] - 14, r[1] + 14), (r[0] + 14, r[3] - 14)], fill=FLOW_BLOCK, width=6)


def draw_approval(d: ImageDraw.ImageDraw, r: tuple[int, int, int, int]) -> None:
    d.rounded_rectangle((r[0] + 10, r[1] + 14, r[2] - 10, r[3] - 12), radius=10, fill=(255, 236, 200), outline=(200, 140, 40), width=2)
    d.text((r[0] + 24, r[1] + 36), "Allow?", fill=(160, 100, 20), font=font(18, True))


def draw_docker_logo(d: ImageDraw.ImageDraw, x: int, y: int) -> None:
    blue = (36, 150, 237)
    d.ellipse((x, y + 18, x + 70, y + 48), fill=blue)
    d.polygon([(x + 62, y + 30), (x + 92, y + 24), (x + 92, y + 40), (x + 62, y + 38)], fill=blue)
    for i, bx in enumerate(range(x + 8, x + 52, 12)):
        d.rectangle((bx, y + 8 + (i % 2) * 4, bx + 8, y + 18 + (i % 2) * 4), fill=blue)


def mid(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)


def edge_right(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return (box[2], (box[1] + box[3]) // 2)


def edge_left(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return (box[0], (box[1] + box[3]) // 2)


def edge_top(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return ((box[0] + box[2]) // 2, box[1])


def edge_bottom(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return ((box[0] + box[2]) // 2, box[3])


def ortho_arrow(
    d: ImageDraw.ImageDraw,
    points: list[tuple[int, int]],
    num: str,
    *,
    color: tuple[int, int, int] = FLOW,
    bidirectional: bool = False,
    badge_at: tuple[int, int] | None = None,
) -> None:
    for i in range(len(points) - 1):
        d.line([points[i], points[i + 1]], fill=color, width=4)
    x1, y1 = points[-2]
    x2, y2 = points[-1]
    if abs(x2 - x1) >= abs(y2 - y1):
        tip = (x2 - 12 if x2 > x1 else x2 + 12, y2)
        d.polygon([(x2, y2), (tip[0], y2 - 7), (tip[0], y2 + 7)], fill=color)
        if bidirectional:
            tip2 = (x1 + 12 if x2 > x1 else x1 - 12, y1)
            d.polygon([(x1, y1), (tip2[0], y1 - 7), (tip2[0], y1 + 7)], fill=color)
    else:
        tip = (x2, y2 - 12 if y2 > y1 else y2 + 12)
        d.polygon([(x2, y2), (x2 - 7, tip[1]), (x2 + 7, tip[1])], fill=color)
        if bidirectional:
            tip2 = (x1, y1 + 12 if y2 > y1 else y1 - 12)
            d.polygon([(x1, y1), (x1 - 7, tip2[1]), (x1 + 7, tip2[1])], fill=color)

    bx, by = badge_at if badge_at else points[len(points) // 2]
    badge_r = 22
    d.ellipse((bx - badge_r, by - badge_r, bx + badge_r, by + badge_r), fill=(255, 255, 255), outline=color, width=3)
    fnt = font(22, True)
    tw = fnt.getlength(num) if hasattr(fnt, "getlength") else 12
    d.text((bx - tw / 2, by - 14), num, fill=color, font=fnt)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    title = "BountyHarness — System Architecture"
    fnt_t = font(36, True)
    tw = fnt_t.getlength(title) if hasattr(fnt_t, "getlength") else 400
    d.text(((W - tw) / 2, 36), title, fill=TEXT, font=fnt_t)

    dock = (260, 130, 2050, 1220)
    d.rounded_rectangle(dock, radius=24, fill=DOCKER_BG, outline=DOCKER_BORDER, width=4)
    draw_docker_logo(d, 280, 145)
    d.text((360, 148), "Docker container — BountyHarness runtime", fill=DOCKER_BORDER, font=font(22, True))

    hunter = (40, 560, 230, 700)
    approval = (280, 560, 470, 700)
    scope = (900, 200, 1180, 360)
    recon = (400, 820, 600, 960)
    surface = (640, 820, 840, 960)
    hunters = (880, 820, 1120, 960)
    verifier = (1160, 820, 1360, 960)
    reporter = (1400, 820, 1620, 960)
    llm = (900, 1040, 1100, 1180)
    log = (1780, 200, 1990, 1120)
    target = (2140, 460, 2340, 600)
    blocked = (2140, 680, 2340, 800)
    platform = (2140, 980, 2340, 1120)

    for box, t, s, fn in (
        (hunter, "Hunter", "CLI / MCP", draw_person),
        (approval, "Approval", "Intrusive gate", draw_approval),
        (scope, "Scope Guard", "Default-deny", draw_shield),
        (recon, "Recon", "Hosts & assets", lambda dr, ia: draw_robot(dr, ia, (90, 150, 210))),
        (surface, "Surface Map", "Endpoints", lambda dr, ia: draw_robot(dr, ia, (100, 160, 120))),
        (hunters, "Bug Hunters", "IDOR / XSS…", lambda dr, ia: draw_robot(dr, ia, (130, 110, 190))),
        (verifier, "Verifier", "Reproduce", lambda dr, ia: draw_robot(dr, ia, (110, 140, 170))),
        (reporter, "Reporter", "Draft report", lambda dr, ia: draw_robot(dr, ia, (90, 130, 150))),
        (llm, "LLM API", "BYOK models", draw_cloud),
        (log, "Action Log", "Append-only", draw_log),
        (target, "In-scope", "Authorized target", draw_target),
        (blocked, "Blocked", "Out of scope", draw_block),
        (platform, "Platform", "H1 / Bugcrowd", draw_platform),
    ):
        card(d, box, t, s)
        fn(d, icon_area(box))

    bus_x = 1700
    lane_y = (recon[1] + recon[3]) // 2
    scope_lane_y = 230

    # 1 — scope import (left channel, above pipeline)
    p1 = [edge_right(hunter), (320, hunter[1] + 70), (320, scope_lane_y), edge_left(scope)]
    ortho_arrow(d, p1, "1", badge_at=(600, scope_lane_y))

    # 2 — approval gate
    ortho_arrow(d, [edge_right(hunter), edge_left(approval)], "2", badge_at=(255, 630))

    # 3 — start pipeline (dedicated channel x=540, avoids 1–2)
    ortho_arrow(
        d,
        [
            edge_bottom(approval),
            (540, approval[3]),
            (540, 790),
            (recon[0], 790),
            edge_left(recon),
        ],
        "3",
        badge_at=(540, 740),
    )

    # 4–6 pipeline
    ortho_arrow(d, [edge_right(recon), edge_left(surface)], "4", badge_at=(620, lane_y))
    ortho_arrow(d, [edge_right(surface), edge_left(hunters)], "5", badge_at=(860, lane_y))
    ortho_arrow(d, [edge_right(hunters), edge_left(verifier)], "6", badge_at=(1140, lane_y))

    # 11 verifier -> reporter
    ortho_arrow(d, [edge_right(verifier), edge_left(reporter)], "11", badge_at=(1380, lane_y))

    # 7 — audit bus (rail below scope, taps from components)
    audit_y = 400
    d.line([(scope[0], audit_y), (bus_x, audit_y)], fill=AUDIT, width=3)
    for box in (scope, recon, surface, hunters, verifier, reporter):
        cx = (box[0] + box[2]) // 2
        start = (cx, box[3]) if box == scope else (cx, box[1])
        if box == scope:
            start = (cx, box[3])
        else:
            start = (cx, box[1])
        d.line([start, (cx, audit_y)], fill=AUDIT, width=2)
    ortho_arrow(d, [(bus_x, audit_y), (log[0], audit_y)], "7", color=AUDIT, badge_at=(1740, audit_y))

    # 8 — hunters -> scope guard (south then into shield base)
    ortho_arrow(
        d,
        [edge_bottom(hunters), (1040, 1010), (1040, scope[3])],
        "8",
        badge_at=(1040, 940),
    )

    # 9 — allowed egress (top rail)
    ortho_arrow(
        d,
        [edge_right(scope), (2060, scope_lane_y), (2060, (target[1] + target[3]) // 2), edge_left(target)],
        "9",
        badge_at=(1900, scope_lane_y),
    )

    # 10 — blocked (bottom perimeter rail, clears pipeline)
    block_y = 1160
    ortho_arrow(
        d,
        [edge_bottom(scope), ((scope[0] + scope[2]) // 2, block_y), edge_left(blocked)],
        "10",
        color=FLOW_BLOCK,
        badge_at=(1650, block_y),
    )

    # 12 — hunters <-> LLM
    ortho_arrow(d, [edge_bottom(hunters), edge_top(llm)], "12", bidirectional=True, badge_at=(1000, 1010))

    # 13 — reporter -> hunter review (bottom channel y=1320)
    review_y = 1320
    ortho_arrow(
        d,
        [edge_bottom(reporter), (reporter[2], review_y), (hunter[0] + 100, review_y), edge_bottom(hunter)],
        "13",
        badge_at=(900, review_y),
    )

    # 14 — hunter -> platform submit
    ortho_arrow(
        d,
        [(hunter[2], hunter[3]), (hunter[2], 1050), edge_left(platform)],
        "14",
        badge_at=(1200, 1050),
    )

    cap = "Figure 1 — BountyHarness data and control flow"
    fnt_c = font(22)
    cw = fnt_c.getlength(cap) if hasattr(fnt_c, "getlength") else 300
    d.text(((W - cw) / 2, H - 52), cap, fill=SUB, font=fnt_c)

    img.save(OUT, format="PNG")
    print(f"Wrote {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()