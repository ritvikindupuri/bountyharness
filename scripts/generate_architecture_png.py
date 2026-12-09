#!/usr/bin/env python3
"""Generate docs/architecture.png for README (icon-based flow, numbered arrows)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "architecture.png"
W, H = 1400, 820
BG = (252, 252, 254)
BOX = (235, 240, 250)
ACCENT = (45, 95, 200)
TEXT = (25, 30, 40)
ARROW = (200, 60, 60)


def font(sz: int):
    for name in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        p = Path(name)
        if p.exists():
            return ImageFont.truetype(str(p), sz)
    return ImageFont.load_default()


def rounded_rect(d: ImageDraw.ImageDraw, xy, r=16, fill=BOX, outline=ACCENT, w=2):
    d.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=w)


def draw_arrow(d: ImageDraw.ImageDraw, a, b, num: str):
    d.line([a, b], fill=ARROW, width=3)
    ax, ay = a
    bx, by = b
    d.polygon(
        [(bx, by), (bx - 10, by - 6), (bx - 10, by + 6)],
        fill=ARROW,
    )
    mx, my = (ax + bx) // 2, (ay + by) // 2
    d.ellipse((mx - 14, my - 14, mx + 14, my + 14), fill=(255, 255, 255), outline=ARROW, width=2)
    d.text((mx - 6, my - 10), num, fill=ARROW, font=font(16))


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = font(28)
    f_label = font(18)
    f_small = font(15)

    d.text((W // 2 - 200, 24), "BountyHarness — System Architecture", fill=TEXT, font=f_title)

    nodes = {
        "hunter": (80, 120, 280, 220, "Hunter", "CLI / MCP Client"),
        "scope": (360, 120, 600, 240, "Scope Guard", "Default-deny enforcement"),
        "log": (660, 120, 900, 220, "Action Log", "Append-only audit trail"),
        "llm": (960, 120, 1180, 220, "LLM Provider", "OpenAI / Anthropic / Ollama"),
        "recon": (120, 340, 320, 440, "Recon", "Hosts & assets"),
        "surface": (380, 340, 600, 440, "Surface Map", "Endpoints & tags"),
        "hunters": (660, 340, 900, 440, "Bug Hunters", "IDOR SSRF XSS ..."),
        "verify": (960, 340, 1180, 440, "Verifier", "Reproduce findings"),
        "report": (520, 540, 760, 640, "Reporter", "Platform-ready draft"),
        "docker": (180, 600, 380, 700, "Docker Runtime", "Local / container"),
        "target": (980, 540, 1180, 640, "In-scope Target", "Authorized assets only"),
    }

    for key in nodes:
        x1, y1, x2, y2, title, sub = nodes[key]
        rounded_rect(d, (x1, y1, x2, y2))
        d.text((x1 + 16, y1 + 20), title, fill=TEXT, font=f_label)
        d.text((x1 + 16, y1 + 52), sub, fill=(80, 80, 90), font=f_small)

    # Numbered flows
    draw_arrow(d, (280, 170), (360, 170), "1")
    draw_arrow(d, (600, 180), (660, 170), "2")
    draw_arrow(d, (480, 240), (220, 340), "3")
    draw_arrow(d, (320, 440), (380, 390), "4")
    draw_arrow(d, (600, 390), (660, 390), "5")
    draw_arrow(d, (900, 390), (960, 390), "6")
    draw_arrow(d, (1070, 440), (640, 540), "7")
    draw_arrow(d, (760, 590), (980, 590), "8")
    draw_arrow(d, (1180, 590), (600, 240), "9")
    draw_arrow(d, (280, 650), (480, 200), "10")
    draw_arrow(d, (1070, 220), (1070, 340), "11")

    d.text(
        (W // 2 - 120, H - 36),
        "Figure 1 — BountyHarness data and control flow",
        fill=(60, 60, 70),
        font=f_small,
    )

    img.save(OUT, format="PNG")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()