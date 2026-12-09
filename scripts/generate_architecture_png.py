#!/usr/bin/env python3
"""Render docs/architecture.png with Graphviz (dot).

Layout is rankdir=LR, splines=ortho. Node art is drawn to PNG and embedded
in HTML-like labels. Rank separation is intentionally large: orthogonal
edge labels sit toward the head of each edge, and a short gap lets them
cover the next box.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "architecture.png"
ICON_DIR = ROOT / "docs" / "assets" / "icons"
WHALE_SRC = ROOT / "docs" / "assets" / "docker-whale.png"
WHALE_ICON = ICON_DIR / "docker-whale.png"

DPI = 96
RANKSEP = 6.4
NODESEP = 1.55
LABEL_PT = 18
TITLE_PT = 20
SUB_PT = 14

FLOW = "#18765c"
BLOCK = "#c62828"
TEXT = "#12202a"
MUTED = "#5c6570"
AMBER = "#b4823c"
AMBER_TEXT = "#6a4a14"
BLUE = "#3d7ab5"
BLUE_TEXT = "#24527a"
LOG_EDGE = "#5c6b7a"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    )
    fallback = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    chosen = path if Path(path).exists() else fallback
    return ImageFont.truetype(chosen, size)


def _icon(draw_fn) -> Image.Image:
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(img))
    return img


def icon_person(d: ImageDraw.ImageDraw) -> None:
    d.ellipse((44, 16, 84, 56), fill=(65, 125, 195, 255))
    d.pieslice((28, 58, 100, 130), 200, 340, fill=(65, 125, 195, 255))


def icon_robot(color: tuple[int, int, int]):
    def draw(d: ImageDraw.ImageDraw) -> None:
        d.line((64, 14, 64, 28), fill=color + (255,), width=6)
        d.ellipse((56, 6, 72, 22), fill=color + (255,))
        d.rounded_rectangle((28, 30, 100, 104), radius=16, fill=color + (255,))
        d.ellipse((42, 50, 58, 66), fill=(255, 255, 255, 255))
        d.ellipse((70, 50, 86, 66), fill=(255, 255, 255, 255))
        d.rounded_rectangle((46, 78, 82, 88), radius=4, fill=(255, 255, 255, 230))

    return draw


def icon_shield(d: ImageDraw.ImageDraw) -> None:
    d.polygon(
        [(64, 12), (108, 32), (100, 78), (64, 116), (28, 78), (20, 32)],
        fill=(45, 115, 200, 255),
    )
    d.polygon(
        [(64, 28), (90, 40), (84, 72), (64, 96), (44, 72), (38, 40)],
        fill=(255, 255, 255, 230),
    )


def icon_log(d: ImageDraw.ImageDraw) -> None:
    d.rounded_rectangle((30, 16, 98, 112), radius=10, fill=(252, 246, 230, 255), outline=(176, 154, 112, 255), width=4)
    for y in (40, 56, 72, 88):
        d.line((44, y, 84, y), fill=(176, 154, 112, 255), width=4)


def icon_cloud(d: ImageDraw.ImageDraw) -> None:
    c = (95, 165, 225, 255)
    d.ellipse((22, 58, 70, 104), fill=c)
    d.ellipse((46, 28, 96, 82), fill=c)
    d.ellipse((70, 54, 114, 102), fill=c)


def icon_gate(d: ImageDraw.ImageDraw) -> None:
    d.rounded_rectangle((30, 18, 98, 110), radius=12, fill=(255, 236, 204, 255), outline=(198, 140, 48, 255), width=5)
    d.polygon([(48, 62), (60, 76), (84, 46), (90, 52), (60, 88), (42, 68)], fill=(198, 140, 48, 255))


def icon_target(d: ImageDraw.ImageDraw) -> None:
    cx, cy = 64, 64
    for r, col in (
        (48, (215, 75, 75, 255)),
        (32, (255, 255, 255, 255)),
        (18, (215, 75, 75, 255)),
        (7, (255, 255, 255, 255)),
    ):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)


def icon_blocked(d: ImageDraw.ImageDraw) -> None:
    d.ellipse((18, 18, 110, 110), outline=(198, 52, 52, 255), width=10)
    d.line((36, 36, 92, 92), fill=(198, 52, 52, 255), width=10)
    d.line((92, 36, 36, 92), fill=(198, 52, 52, 255), width=10)


def icon_platform(d: ImageDraw.ImageDraw) -> None:
    d.rounded_rectangle((22, 40, 106, 92), radius=18, fill=(46, 168, 112, 255))
    d.ellipse((48, 52, 80, 80), fill=(255, 255, 255, 230))


def prepare_whale() -> None:
    whale = Image.open(WHALE_SRC).convert("RGBA")
    px = whale.load()
    width, height = whale.size
    for y in range(height):
        for x in range(width):
            r, g, b, a = px[x, y]
            if r > 245 and g > 245 and b > 245:
                px[x, y] = (r, g, b, 0)
    whale.thumbnail((128, 128), Image.Resampling.LANCZOS)
    whale.save(WHALE_ICON)


def write_icons() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "person.png": icon_person,
        "recon.png": icon_robot((88, 145, 205)),
        "surface.png": icon_robot((90, 158, 118)),
        "hunters.png": icon_robot((138, 108, 184)),
        "verifier.png": icon_robot((80, 148, 158)),
        "reporter.png": icon_robot((90, 128, 150)),
        "shield.png": icon_shield,
        "log.png": icon_log,
        "cloud.png": icon_cloud,
        "gate.png": icon_gate,
        "target.png": icon_target,
        "blocked.png": icon_blocked,
        "platform.png": icon_platform,
    }
    for name, fn in specs.items():
        _icon(fn).save(ICON_DIR / name)
    prepare_whale()


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def node_label(
    icon: str,
    title: str,
    subtitle: str,
    border: str = "#486ca8",
    fill: str = "white",
    extra_pt: float = 0,
) -> str:
    src = (ICON_DIR / icon).as_posix()
    # HTML WIDTH is in points. Extra space makes Scope Guard wider than the
    # Action Log under it, so the "Out of scope" label can sit to the right
    # of the log instead of on top of it.
    extra = f'<TD WIDTH="{extra_pt}"></TD>' if extra_pt else ""
    return f"""<
<TABLE BORDER="2" CELLBORDER="0" CELLSPACING="0" CELLPADDING="7" STYLE="ROUNDED" BGCOLOR="{fill}" COLOR="{border}">
  <TR>
    <TD FIXEDSIZE="TRUE" WIDTH="52" HEIGHT="52"><IMG SRC="{src}"/></TD>
    <TD ALIGN="LEFT" BALIGN="LEFT">
      <FONT FACE="Liberation Sans" POINT-SIZE="{TITLE_PT}" COLOR="{TEXT}"><B>{esc(title)}</B></FONT>
      <BR ALIGN="LEFT"/>
      <FONT FACE="Liberation Sans" POINT-SIZE="{SUB_PT}" COLOR="{MUTED}">{esc(subtitle)}</FONT>
    </TD>
    {extra}
  </TR>
</TABLE>>"""


def edge_label(text: str, color: str = TEXT) -> str:
    return (
        f'<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="2" CELLSPACING="0" BGCOLOR="#f8fafd">'
        f'<TR><TD><FONT FACE="Liberation Sans" POINT-SIZE="{LABEL_PT}" COLOR="{color}">{esc(text)}</FONT></TD></TR>'
        f"</TABLE>>"
    )


def cluster_label() -> str:
    src = WHALE_ICON.as_posix()
    return f"""<
<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="4" CELLPADDING="0">
  <TR>
    <TD FIXEDSIZE="TRUE" WIDTH="34" HEIGHT="28"><IMG SRC="{src}"/></TD>
    <TD><FONT FACE="Liberation Sans" POINT-SIZE="16" COLOR="#1d6fbf"><B>Docker container — BountyHarness runtime</B></FONT></TD>
  </TR>
</TABLE>>"""


def build_dot() -> str:
    nodes = {
        "hunter": node_label("person.png", "Hunter", "CLI / MCP"),
        "approval": node_label("gate.png", "Approval Gate", "Intrusive actions", "#c48c30", "#fff8ee"),
        "llm": node_label("cloud.png", "LLM", "Optional / BYOK", "#5a8cc8", "#f3f8fd"),
        "recon": node_label("recon.png", "Recon", "Hosts & assets"),
        "surface": node_label("surface.png", "Surface Map", "Endpoints"),
        "hunters": node_label("hunters.png", "Bug Hunters", "Bug classes"),
        "verifier": node_label("verifier.png", "Verifier", "Reproduce"),
        "reporter": node_label("reporter.png", "Reporter", "Draft report"),
        "scope": node_label("shield.png", "Scope Guard", "Default-deny", "#2d7ec8", "#eef5fc", extra_pt=170),
        "log": node_label("log.png", "Action Log", "Append-only", "#b09a70", "#fbf7ef"),
        "inscope": node_label("target.png", "In-scope", "Authorized target", "#c45a5a"),
        "blocked": node_label("blocked.png", "Blocked", "Out of scope", "#c62828", "#fff5f5"),
        "platform": node_label("platform.png", "Platform", "H1 / Bugcrowd", "#2e9a68"),
    }
    grouped = {"hunter", "recon", "surface", "hunters", "verifier", "reporter", "scope", "inscope"}
    decls = "\n".join(
        f"  {name} [label={label}{'' if name not in grouped else ' group=main'}]"
        for name, label in nodes.items()
    )
    return f"""digraph BountyHarness {{
  graph [
    rankdir=LR
    splines=ortho
    ranksep={RANKSEP}
    nodesep={NODESEP}
    newrank=true
    esep=36
    pad="1.15,1.35"
    bgcolor="#f8fafd"
    fontname="Liberation Sans"
    label="BountyHarness — System Architecture"
    labelloc=t
    fontsize=32
    forcelabels=true
    outputorder=edgesfirst
  ]
  node [shape=none margin=0 fontname="Liberation Sans"]
  edge [fontname="Liberation Sans" fontsize={LABEL_PT} color="{FLOW}" penwidth=2.0 arrowsize=0.85]

{decls}

  hunter -> recon [xlabel={edge_label("1 · Program scope")} weight=12]
  recon -> surface [xlabel={edge_label("2 · Live assets")} weight=12]
  surface -> hunters [xlabel={edge_label("3 · Endpoints")} weight=12]
  hunters -> verifier [xlabel={edge_label("4 · Candidate bugs")} weight=12]
  verifier -> reporter [xlabel={edge_label("5 · Verified bugs")} weight=12]
  reporter -> scope [xlabel={edge_label("8 · Every request")} weight=12]
  scope -> inscope [xlabel={edge_label("9 · Allowed")} weight=8]
  scope:e -> blocked:w [xlabel={edge_label("10 · Out of scope", BLOCK)} color="{BLOCK}" fontcolor="{BLOCK}"]

  {{ rank=same; approval; recon }}
  {{ rank=same; llm; hunters }}
  {{ rank=same; scope; log }}
  {{ rank=same; inscope; blocked; platform }}
  inscope -> blocked -> platform [style=invis constraint=false weight=30]

  scope:s -> log:n [constraint=false xlabel={edge_label("11 · Logged")} color="{LOG_EDGE}"]
  llm:s -> hunters:n [dir=both style=dashed constraint=false color="{BLUE}" fontcolor="{BLUE_TEXT}" xlabel={edge_label("Optional reasoning", BLUE_TEXT)}]
  hunter:s -> platform:w [constraint=false xlabel={edge_label("7 · Submit")}]

  // Corner above the pipeline: Approval Gate <-> Hunter, clear of "Program scope".
  bend [shape=point width=0.05 height=0.05 label="" style=invis]
  {{ rank=same; bend; hunter }}
  bend -> hunter [style=invis constraint=true minlen=0 weight=40]
  approval:w -> bend:e [dir=back style=dashed constraint=false color="{AMBER}" fontcolor="{AMBER_TEXT}" xlabel={edge_label("Approve risky tests", AMBER_TEXT)}]
  bend:s -> hunter:n [dir=forward style=dashed constraint=false color="{AMBER}"]

  // Rail under the pipeline, above the submit line: Reporter -> Hunter.
  draft_l [shape=point width=0.05 height=0.05 label="" style=invis group=under]
  draft_r [shape=point width=0.05 height=0.05 label="" style=invis group=under]
  log [group=under]
  {{ rank=same; draft_l; hunter }}
  {{ rank=same; draft_r; reporter }}
  hunter -> draft_l [style=invis constraint=true minlen=0 weight=40]
  reporter -> draft_r [style=invis constraint=true minlen=0 weight=40]
  reporter:n -> draft_r:s [arrowhead=none constraint=false color="{FLOW}" penwidth=2]
  draft_r:w -> draft_l:e [constraint=false color="{FLOW}" penwidth=2 xlabel={edge_label("6 · Draft report")}]
  draft_l:n -> hunter:s [constraint=false color="{FLOW}" penwidth=2]

  subgraph cluster_runtime {{
    label={cluster_label()}
    labelloc=t
    labeljust=l
    style="rounded,filled"
    fillcolor="#ecf5ff"
    color="#2496ed"
    penwidth=2.4
    margin=40
    approval; llm; recon; surface; hunters; verifier; reporter; draft_r; scope; log;
  }}
}}
"""


def render(dot: str, png: Path) -> dict:
    if shutil.which("dot") is None:
        sys.exit("graphviz is required (apt install graphviz / brew install graphviz)")
    json_proc = subprocess.run(
        ["dot", "-Tjson"],
        input=dot,
        text=True,
        capture_output=True,
    )
    if json_proc.returncode != 0:
        sys.exit(json_proc.stderr)
    png_proc = subprocess.run(
        ["dot", f"-Gdpi={DPI}", "-Tpng", "-o", str(png)],
        input=dot,
        text=True,
        capture_output=True,
    )
    if png_proc.returncode != 0:
        sys.exit(png_proc.stderr)
    if png_proc.stderr.strip():
        print(png_proc.stderr.strip())
    return json.loads(json_proc.stdout)


def _boxes(graph: dict) -> dict[str, tuple[float, float, float, float]]:
    boxes = {}
    for obj in graph.get("objects", []):
        if not obj.get("pos") or not obj.get("width"):
            continue
        x, y = (float(v) for v in obj["pos"].split(","))
        w, h = float(obj["width"]) * 72, float(obj["height"]) * 72
        boxes[obj["name"]] = (x - w / 2, x + w / 2, y - h / 2, y + h / 2)
    return boxes


def _labels(graph: dict) -> list[tuple[str, tuple[float, float, float, float]]]:
    found = []
    for edge in graph.get("edges", []):
        for op in edge.get("_ldraw_", []):
            if op.get("op") == "T" and op.get("text"):
                cx, cy = op["pt"]
                half = op["width"] / 2
                # Liberation Sans 18pt is about 18pt tall; keep a little padding.
                found.append((op["text"], (cx - half, cx + half, cy - 12, cy + 12)))
    return found


def _segments(edge: dict) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    segs = []
    for op in edge.get("_draw_", []):
        if op.get("op") != "b":
            continue
        seq: list[tuple[float, float]] = []
        for pt in op["points"]:
            p = (pt[0], pt[1])
            if not seq or abs(p[0] - seq[-1][0]) > 0.4 or abs(p[1] - seq[-1][1]) > 0.4:
                seq.append(p)
        segs.extend(zip(seq, seq[1:]))
    return segs


def _inside(px: float, py: float, box: tuple[float, float, float, float], shrink: float = 6) -> bool:
    x0, x1, y0, y1 = box
    return x0 + shrink < px < x1 - shrink and y0 + shrink < py < y1 - shrink


def audit(graph: dict) -> list[str]:
    problems: list[str] = []
    boxes = _boxes(graph)
    labels = _labels(graph)
    bb = [float(v) for v in graph["bb"].split(",")]

    for text, (x0, x1, y0, y1) in labels:
        hits = [
            name
            for name, box in boxes.items()
            if x0 < box[1] - 3 and x1 > box[0] + 3 and y0 < box[3] - 3 and y1 > box[2] + 3
        ]
        if hits:
            problems.append(f"label {text!r} overlaps {hits}")
        # Graphviz pad sits outside this bounding box, so a label that merely
        # touches the box is still inside the rendered image.
        if x0 < -2 or y0 < -2 or x1 > bb[2] + 2 or y1 > bb[3] + 2:
            problems.append(f"label {text!r} is clipped by the canvas")

    for i, (text_a, a) in enumerate(labels):
        for text_b, b in labels[i + 1 :]:
            if a[0] < b[1] - 2 and a[1] > b[0] + 2 and a[2] < b[3] - 2 and a[3] > b[2] + 2:
                problems.append(f"labels overlap: {text_a!r} and {text_b!r}")

    # Spline endpoints run to the node center and are clipped when painted.
    # Only flag a hit when the sample is outside the edge's own endpoints.
    for edge in graph.get("edges", []):
        text = next((op["text"] for op in edge.get("_ldraw_", []) if op.get("op") == "T"), "")
        if not text:
            continue
        own = set()
        # tail/head names are not always on the edge object; use geometry instead
        for (ax, ay), (bx, by) in _segments(edge):
            for step in range(1, 30):
                t = step / 30
                px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                for name, box in boxes.items():
                    if _inside(px, py, box, shrink=10):
                        own.add(name)
        # A straight edge between two boxes crosses only those two interiors
        # before clipping. More than two means it cuts through a third node.
        if len(own) > 2:
            problems.append(f"edge {text!r} passes through {sorted(own)}")
    return problems


def add_caption(png: Path) -> None:
    img = Image.open(png).convert("RGBA")
    caption = "Figure 1 — BountyHarness data and control flow"
    face = font(28)
    pad_x, pad_y = 36, 28
    # Extra side margin so boxes that sit on the Graphviz crop still have air.
    side = 28
    width = img.width + side * 2
    footer = 64
    canvas = Image.new("RGBA", (width, img.height + footer), (248, 250, 253, 255))
    canvas.paste(img, (side, 0), img)
    draw = ImageDraw.Draw(canvas)
    tw = draw.textlength(caption, font=face)
    draw.text(((width - tw) / 2, img.height + pad_y - 8), caption, fill=(70, 80, 94), font=face)
    canvas.convert("RGB").save(png, format="PNG")


def main() -> None:
    write_icons()
    dot = build_dot()
    graph = render(dot, OUT)
    problems = audit(graph)
    if problems:
        print("Layout audit failed:")
        for item in problems:
            print(" -", item)
        sys.exit(1)
    add_caption(OUT)
    with Image.open(OUT) as img:
        print(f"Wrote {OUT} ({img.width}x{img.height})")
        if img.width < 2400:
            sys.exit(f"diagram is only {img.width}px wide; expected at least 2400")


if __name__ == "__main__":
    main()
