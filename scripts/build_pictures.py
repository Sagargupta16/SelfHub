#!/usr/bin/env python3
"""Draw the two animated pictures of the README, each as dark, light and phone files.

    python scripts/build_pictures.py

The tools and their number are read from src/index.ts. The commands, the stored text and the
answers are checked against README.md, package.json, scripts/demo.ts and src/, so the script stops
when one of them changes. The terminal lines and the answers are from a real run on 2026-12-31
(Claude Code 2.1.358, an empty MongoDB 8.3 on localhost), shortened. The ids are from that run.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "readme"

THEMES = {
    "dark": {
        "canvas": "#0b1012",
        "paper": "#12191d",
        "edge": "rgba(255,255,255,.13)",
        "bar": "rgba(255,255,255,.15)",
        "text": "#eef2f5",
        "dim": "#9ba8b2",
        "accent": "#60a5fa",
        "tint": "rgba(96,165,250,.14)",
        "done": "#4ade80",
        "bad": "#f87171",
    },
    "light": {
        "canvas": "#f4f6f8",
        "paper": "#ffffff",
        "edge": "rgba(11,16,18,.16)",
        "bar": "rgba(11,16,18,.13)",
        "text": "#10181d",
        "dim": "#56636d",
        "accent": "#2563eb",
        "tint": "rgba(37,99,235,.09)",
        "done": "#15803d",
        "bad": "#b91c1c",
    },
}

SANS = (
    "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
)
MONO = (
    "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
)

Box = tuple[float, float, float, float]


# ------------------------------------------------------------------------ one picture


def num(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def wrap(text: str, width: int) -> list[str]:
    lines = [""]
    for word in text.split(" "):
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def say(x: float, y: float, text: str, kind: str = "", anchor: str = "") -> str:
    """One text. kind: m mono, b bold, d dim, a accent, and the size classes of write()."""
    label = f' class="{kind}"' if kind else ""
    place = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text{label} x="{num(x)}" y="{num(y)}"{place}>{html.escape(text)}</text>'


def pair(
    x: float, y: float, kind: str, first: str, second: str, kinds: tuple[str, str]
) -> str:
    """Two texts in one line, the second right behind the first in every font."""
    return (
        f'<text class="{kind}" x="{num(x)}" y="{num(y)}">'
        f'<tspan class="{kinds[0]}">{html.escape(first)}</tspan>'
        f'<tspan class="{kinds[1]}" dx="7">{html.escape(second)}</tspan></text>'
    )


class Picture:
    """Opens on its finished state, clears it, and builds it again on one clock."""

    def __init__(
        self, ident: str, theme: str, phone: bool, clock: float, clear: float
    ) -> None:
        self.ident = ident
        self.color = THEMES[theme]
        self.phone = phone
        self.file = f"-{theme}{'-phone' if phone else ''}"
        self.width = 340 if phone else 880
        self.clock = clock
        self.clear = clear
        self.parts: list[str] = []

    def add(self, *parts: str) -> None:
        self.parts.extend(parts)

    def track(self, name: str, points: list[tuple], jump: bool = False) -> str:
        """One attribute over the whole loop. It holds a value or eases to the next one."""
        points = [*points, (self.clock, points[-1][1])]
        times = ";".join(num(at / self.clock) for at, _ in points)
        values = ";".join(
            " ".join(map(num, value)) if isinstance(value, tuple) else num(value)
            for _, value in points
        )
        mode = 'calcMode="discrete"'
        if not jump:
            eases = [
                "0 0 1 1" if a[1] == b[1] else ".3 .7 .2 1" for a, b in pairwise(points)
            ]
            mode = f'calcMode="spline" keySplines="{";".join(eases)}"'
        return (
            f'<animate attributeName="{name}" dur="{num(self.clock)}s" '
            f'repeatCount="indefinite" keyTimes="{times}" values="{values}" {mode}/>'
        )

    def enter(
        self, at: float, content: str, back: tuple[float, float] | None = None
    ) -> str:
        """There at rest, gone at the clear, in again at its beat. `back` dims it."""
        points = [
            (0, 1),
            (self.clear, 1),
            (self.clear + 0.3, 0),
            (at, 0),
            (at + 0.3, 1),
        ]
        if back:
            start, end = back
            points += [(start, 1), (start + 0.3, 0.4), (end, 0.4), (end + 0.3, 1)]
        return f'<g opacity="1">{self.track("opacity", points)}{content}</g>'

    def carry(
        self, leave: float, start: Box, place: Box, content: str, late: float = 0
    ) -> str:
        """Like enter, but it travels with the frame from one box to its own place."""
        gone, way = self.clear + 0.3, (start[0] - place[0], start[1] - place[1])
        shown = [
            (0, 1),
            (self.clear, 1),
            (gone, 0),
            (leave + late, 0),
            (leave + 0.3 + late, 1),
        ]
        moves = [(0, (0, 0)), (gone, (0, 0)), (gone + 0.01, way), (leave, way)]
        moves.append((leave + 0.6, (0, 0)))
        slide = self.track("transform", moves).replace(
            "<animate ", '<animateTransform type="translate" ', 1
        )
        return f'<g opacity="1">{self.track("opacity", shown)}{slide}{content}</g>'

    def typed(
        self, name: str, box: Box, beat: Box, count: int, content: str, stays: bool
    ) -> str:
        """Uncovers a line character by character. beat: start, end, gone, back."""
        x, y, width, height = box
        start, end, gone, back = beat
        steps = [
            (start + (end - start) * i / count, width * i / count)
            for i in range(1, count + 1)
        ]
        clip = [(0, width), (back, 0), *steps] if stays else [(0, 0), *steps, (gone, 0)]
        shown = [(0, 1), (gone, 1), (gone + 0.3, 0), (back, 0), (back + 0.02, 1)]
        fade = self.track("opacity", shown) if stays else ""
        ident = f"{self.ident}-{name}"
        return (
            f'<clipPath id="{ident}"><rect x="{num(x)}" y="{num(y)}" '
            f'width="{num(clip[0][1])}" height="{num(height)}">'
            f"{self.track('width', clip, jump=True)}</rect></clipPath>"
            f'<g clip-path="url(#{ident})"><g opacity="1">{fade}{content}</g></g>'
        )

    def frame(self, stops: list[tuple[float, Box]]) -> str:
        """The one blue frame: it fades in at the first stop and moves to the others."""
        rest, gone = stops[-1][1], self.clear + 0.3
        shown = stops[0][0]
        moves = self.track(
            "opacity",
            [(0, 1), (self.clear, 1), (gone, 0), (shown - 0.3, 0), (shown, 1)],
        )
        for i, name in enumerate(("x", "y", "width", "height")):
            points = [(0, rest[i]), (gone, rest[i]), (gone + 0.01, stops[0][1][i])]
            for (_, before), (at, box) in pairwise(stops):
                points += [(at - 0.6, before[i]), (at, box[i])]
            if len({value for _, value in points}) > 1:
                moves += self.track(name, points)
        return self.box(
            rest, 6, "tint", f'{self.color["accent"]}" stroke-width="1.5', moves
        )

    def box(
        self, box: Box, radius: float, fill: str, stroke: str = "", inside: str = ""
    ) -> str:
        x, y, width, height = map(num, box)
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{num(radius)}" fill="{self.color[fill]}" '
            f'stroke="{stroke or self.color["edge"]}"'
            f"{f'>{inside}</rect>' if inside else '/>'}"
        )

    def line(
        self, path: str, color: str = "edge", width: float = 1, fill: str = "none"
    ) -> str:
        return (
            f'<path d="{path}" fill="{self.color.get(fill, fill)}" '
            f'stroke="{self.color[color]}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def check(self, x: float, y: float) -> str:
        return self.line(f"M{num(x)} {num(y)}l3.6 3.8 7-8", "done", 2.2)

    def cross(self, x: float, y: float) -> str:
        return self.line(f"M{num(x + 1)} {num(y - 4)}l8 8m0-8l-8 8", "bad", 2.2)

    def sheet(self, box: Box) -> str:
        """A page with its corner turned down."""
        x, y, width, height = box
        edge = (
            f"M{num(x)} {num(y)}h{num(width - 14)}l14 14v{num(height - 14)}"
            f"h-{num(width)}z"
        )
        fold = f"M{num(x + width - 14)} {num(y)}v14h14"
        return self.line(edge, fill="paper") + self.line(fold)

    def bars(self, x: float, y: float, *widths: float, gap: float = 9) -> str:
        """Lines of text too small to read."""
        return "".join(
            f'<rect x="{num(x)}" y="{num(y + i * gap)}" width="{num(width)}" '
            f'height="3" rx="1.5" fill="{self.color["bar"]}"/>'
            for i, width in enumerate(widths)
        )

    def panel(self, box: Box, head: float, pad: float, title: str, where: str) -> str:
        """A paper card with a title on the left and its place on the right."""
        x, y, width, _ = box
        low = y + head / 2 + 5
        return (
            self.box(box, 10, "paper")
            + self.line(f"M{num(x)} {num(y + head + 0.5)}h{num(width)}")
            + say(x + pad, low, title, "t b")
            + say(x + width - pad, low, where, "s d", "end")
        )

    def write(
        self, name: str, height: float, title: str, about: str, sizes: dict
    ) -> None:
        """sizes: class name to font size in px. about: the whole story in words."""
        width, color, ident = self.width, self.color, self.ident
        size = "".join(f".{key}{{font-size:{value}px}}" for key, value in sizes.items())
        body = "\n".join(self.parts)
        text = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{num(height)}" viewBox="0 0 {width} {num(height)}" role="img" '
            f'aria-labelledby="{ident}-t {ident}-d">\n'
            f'<title id="{ident}-t">{html.escape(title)}</title>\n'
            f'<desc id="{ident}-d">{html.escape(about)}</desc>\n'
            f"<style>text{{font-family:{SANS};fill:{color['text']}}}"
            f".m{{font-family:{MONO}}}.d{{fill:{color['dim']}}}"
            f".a{{fill:{color['accent']}}}.b{{font-weight:600}}{size}</style>\n"
            f"{self.box((0.5, 0.5, width - 1, height - 1), 14, 'canvas')}\n"
            f"{body}\n</svg>\n"
        )
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name}{self.file}.svg"
        path.write_bytes(text.encode("utf-8"))
        print(f"{path.name}: {len(text.encode('utf-8')) / 1024:.1f} KB")


# ---------------------------------------------------------------------------- install


@dataclass
class Install:
    """Left: what is typed, what it prints, what is there now. Right: one ask."""

    lines: list[tuple[str, str]]  # ("run", command), ("ok", output), ("out", output)
    lands: str  # what the list below the output is
    items: list[tuple[str, str]]  # name, a few words
    pick: int  # the item that the ask uses
    request: str
    chip: str  # what happens to the picked item: "skill loaded", "tool called"
    answer: list[tuple[str, str]]  # kind, text. kinds: "", b, d, m, ok, bad, gap
    prompt: str = "$"
    title: str = "Install once"
    where: str = "your terminal"
    then: str = "Then just ask"
    agent: str = "your agent"
    about: str = field(default="", kw_only=True)


def install(data: Install, theme: str, phone: bool, name: str = "install") -> None:
    if phone:
        x, y, width, ax, awidth, pad = 10, 10, 320, 10, 320, 14
        head, mono, small, row, field_h, space, line = 36, 11, 11, 20, 32, 12, 18
        sizes = {"t": 14, "s": 11, "c": 11, "n": 11, "r": 12.5, "k": 11}
    else:
        x, y, width, ax, awidth, pad = 20, 20, 412, 446, 414, 16
        head, mono, small, row, field_h, space, line = 40, 13, 12, 23, 34, 16, 21
        sizes = {"t": 15, "s": 12.5, "c": 13, "n": 12, "r": 13.5, "k": 12.5}
    char = 0.6 * mono
    columns = int((width - 2 * pad - 2 * char) / char)

    # The beats: every line of the terminal, the list, the ask, the answer.
    rows, at = [], 1.4
    for kind, text in data.lines:
        parts = wrap(text, columns)
        if kind == "run":
            took = min(max(len(text) / 48, 0.45), 1.7)
            rows.append((kind, parts, at, at + took))
            at += took + 0.25
        else:
            rows.append((kind, parts, at, at))
            at += 0.25
    listed, picked = at + 0.1, at + 1
    ask = picked + 0.4
    sent = ask + min(max(len(data.request) / 26, 0.8), 1.6) + 0.2
    chosen, answered = sent + 0.9, sent + 1.3
    pic = Picture(name[:2], theme, phone, round(answered + 3.6, 1), 0.9)

    # The terminal.
    ink, low = x + pad, y + head + (24 if phone else 29)
    under, last = [], (0.0, 0.0, 0.0, 0.0)
    for i, (kind, parts, start, end) in enumerate(rows):
        if kind == "run":
            if i:
                low += 6
            under.append(say(ink, low, data.prompt, "m c a"))
            total = sum(map(len, parts))
            for j, part in enumerate(parts):
                took = (end - start) * len(part) / total
                under.append(
                    pic.typed(
                        f"c{i}{j}",
                        (ink + 2 * char - 1, low - mono - 2, len(part) * char + 14, 20),
                        (start, start + took, 0.9, 1.25),
                        len(part),
                        say(ink + 2 * char, low, part, "m c b"),
                        stays=True,
                    )
                )
                start += took
                low += row
        else:
            mark = pic.check(ink, low - 0.34 * mono) if kind == "ok" else ""
            texts = "".join(
                say(ink + 2 * char + 3, low + j * (row - 3), part, "m c d")
                for j, part in enumerate(parts)
            )
            under.append(pic.enter(start, mark + texts))
            last = (
                ink - 6,
                low - mono - 3,
                width - 2 * pad + 12,
                (row - 3) * len(parts) + 5,
            )
            low += (row - 3) * len(parts) + 4
    top = low - 4

    # The answer.
    ay = 0.0 if phone else y
    left, right = ax + pad - 2, ax + awidth - pad + 2
    wide = min(len(data.request) * (6.3 if phone else 6.9) + 28, right - left)
    pitch = 24 if phone else 27
    list_h = 30 + pitch * len(data.items)
    note_h = sum(8 if kind == "gap" else line for kind, _ in data.answer) + 18
    end = top + list_h + 12
    if phone:
        ay = end + 10
    bubble: Box = (right - wide, ay + head + space, wide, field_h)
    chip: Box = (left, bubble[1] + field_h + space, 0, field_h - 5)
    note_y = chip[1] + chip[3] + space
    done = note_y + note_h + space + field_h + 12
    if not phone:
        end = done = max(end, done)
    field_y = done - 12 - field_h
    note_h = field_y - space - note_y
    list_h = end - 12 - top
    pitch = min((list_h - 34) / len(data.items), pitch + 8)

    pic.add(
        pic.panel((x, y, width, end - y), head, pad, data.title, data.where),
        pic.panel((ax, ay, awidth, done - ay), head, pad, data.then, data.agent),
    )
    shelf: Box = (ink - 6, top, width - 2 * pad + 12, list_h)
    names = max(len(item) for item, _ in data.items) * 0.6 * small + 14
    spots = [
        (ink - 1, top + 27 + pitch * i, width - 2 * pad + 2, pitch - 2)
        for i in range(len(data.items))
    ]
    chip_w = (len(data.items[data.pick][0]) * 0.6 + len(data.chip) * 0.52) * small + 48
    chip = (*chip[:2], min(chip_w, right - left), chip[3])
    stops = [(rows[-1][3] + 0.3, last), (picked, spots[data.pick]), (chosen, chip)]
    cards = pic.box(shelf, 8, "canvas") + say(ink + 6, top + 18, data.lands, "s d")
    words = "".join(
        say(ink + 8, spot[1] + pitch / 2 + 3, item, "m n b")
        + say(ink + 8 + names, spot[1] + pitch / 2 + 3, text, "s d")
        for spot, (item, text) in zip(spots, data.items)
    )
    pic.add(pic.enter(listed, cards), pic.frame(stops), *under)
    pic.add(pic.enter(listed, words))

    base = field_y + field_h / 2 + 4.6
    hint = [(0, 1), (ask - 0.02, 1), (ask, 0), (sent, 0), (sent + 0.3, 1)]
    icon_x, icon_y = chip[0] + 11, chip[1] + chip[3] / 2
    icon = f"M{num(icon_x)} {num(icon_y - 6.5)}h6l4 4v9h-10zm6 0v4h4"
    pic.add(
        pic.box((left, field_y, right - left, field_h), field_h / 2, "canvas"),
        f'<g opacity="1">{pic.track("opacity", hint)}'
        f"{say(left + 16, base, 'Ask for anything', 'r d')}</g>",
        pic.typed(
            "ask",
            (left + 12, field_y + 2, right - left - 24, field_h - 4),
            (ask, sent - 0.2, sent, 0),
            len(data.request),
            say(left + 16, base, data.request, "r"),
            stays=False,
        ),
        pic.enter(
            sent,
            pic.box(bubble, 12, "canvas")
            + say(
                bubble[0] + bubble[2] / 2,
                bubble[1] + field_h / 2 + 4.6,
                data.request,
                "r",
                "middle",
            ),
        ),
        pic.carry(
            chosen - 0.6,
            (ink + 8, spots[data.pick][1] + pitch / 2 + 3, 0, 0),
            (icon_x + 18, icon_y + 4.4, 0, 0),
            pic.line(icon, "accent", 1.3)
            + pair(
                icon_x + 18,
                icon_y + 4.4,
                "k",
                data.items[data.pick][0],
                data.chip,
                ("m b", "d"),
            ),
        ),
    )
    reply, low = pic.box((left, note_y, right - left, note_h), 8, "canvas"), note_y + 24
    for kind, text in data.answer:
        if kind == "gap":
            low += 8
            continue
        mark = {"ok": pic.check, "bad": pic.cross}.get(kind)
        if mark:
            reply += mark(left + 13, low - 4)
        look = {"b": "k b", "d": "k d", "m": "m n"}.get(kind, "k")
        reply += say(left + (31 if mark else 13), low, text, look)
        low += line
    pic.add(pic.enter(answered, reply))
    pic.write(
        name, done + (10 if phone else 20), f"{data.title}, then ask", data.about, sizes
    )


def draw(*pictures) -> None:
    """Every picture as dark, light, dark for phones and light for phones."""
    for theme in THEMES:
        for phone in (False, True):
            for picture in pictures:
                picture(theme, phone)


# ------------------------------------------------------------------------ this repo


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def quoted(path: str, *words: str) -> None:
    """The pictures say what this file says, or the script stops."""
    text = read(path)
    for word in words:
        assert word in text, f"{path} no longer says: {word}"


TOOLS = re.findall(r'^    name: "(\w+)",$', read("src/index.ts"), re.MULTILINE)
FIRST = "I prefer dark mode"
FACT = "I use pnpm for every JavaScript project, never npm or yarn"
OTHER = "API responses use camelCase keys and ISO 8601 dates"
STORED = "Memory stored successfully"

INSTALL = Install(
    lines=[
        ("run", "git clone https://github.com/Sagargupta16/SelfHub"),
        ("run", "cd SelfHub"),
        ("run", "pnpm install"),
        ("out", ". prepare$ pnpm run build"),
        (
            "run",
            "claude mcp add selfhub --scope user --env MONGODB_URI=mongodb://localhost/selfhub"
            + ' --\u00a0node "$PWD/build/index.js"',
        ),
        ("run", "claude mcp list"),
        ("ok", "Connected"),
    ],
    lands=f"{len(TOOLS)} new tools, among them",
    items=[
        ("store_memory", "keeps a fact"),
        ("search_memories", "finds it by its words"),
        ("activate_context", "loads the facts of a project"),
    ],
    pick=0,
    title="Install once",
    then="Then tell it something",
    agent="Claude Code",
    request="Remember that I prefer dark mode",
    chip="called",
    answer=[
        ("d", "SelfHub gets"),
        ("m", f'"content": "{FIRST}"'),
        ("m", '"category": "personal"'),
        ("gap", ""),
        ("d", "and answers"),
        ("ok", STORED),
        ("m", '"id": "mem_3e20a01b"'),
        ("m", '"type": "long-term"'),
        ("gap", ""),
        ("d", "Every client on this MongoDB can find it now."),
    ],
    about="In a terminal, SelfHub is cloned, pnpm install also builds it, and claude mcp add gives it "
    f"to Claude Code in all projects. claude mcp list says Connected: {len(TOOLS)} new tools. Then "
    "someone says: remember that I prefer dark mode. Claude Code calls store_memory, and SelfHub "
    "answers: memory stored successfully, with the id mem_3e20a01b.",
)

quoted(
    "README.md",
    *(text.replace("\u00a0", " ") for kind, text in INSTALL.lines if kind == "run"),
)
quoted("README.md", *(f"`{tool}`" for tool in TOOLS))
quoted("package.json", '"prepare": "pnpm run build"', '"name": "selfhub-mcp-server"')
quoted(
    "src/index.ts", f'message: "{STORED}"', "relevance: r.relevance", "score: r.score"
)
quoted("src/services/memory.service.ts", 'importance >= 4 ? "high"')
quoted("src/db/connection.ts", "process.exit(0)")
quoted("scripts/demo.ts", FACT, OTHER, 'query: "pnpm"', "importance: 5")
assert {name for name, _ in INSTALL.items} <= set(TOOLS)


def how_it_works(theme: str, phone: bool) -> None:
    """One client stores a fact and closes. Another one, with its own server, finds it."""
    pic = Picture("how", theme, phone, clock=12.6, clear=0.9)
    fact, other = f'"{FACT}"', f'"{OTHER}"'
    if phone:
        wide, head, row, foot, space = 316, 34, 17, 28, 7
        sizes = {"t": 14, "s": 11, "n": 11, "k": 11.5}
        fact, other = wrap(fact, 38), wrap(other, 38)
        stored = ['"id": "mem_91430bf6"']
        search = [""]
        found = ['"relevance": "high", "score": 0.56']
    else:
        wide, head, row, foot, space = 250, 38, 20, 36, 10
        sizes = {"t": 14.5, "s": 12, "n": 12, "k": 12.5}
        fact, other = wrap(fact, 30), wrap(other, 30)
        stored = [STORED, '"id": "mem_91430bf6"']
        search = ["search_memories", '"query": "pnpm"']
        found = ['"relevance": "high"', '"score": 0.56', '"total": 1']
    store = [
        "store_memory",
        '"content":',
        *fact,
        '"category": "personal"',
        '"importance": 5',
    ]
    kept = ["mem_91430bf6", *fact, "personal, importance 5"]
    older = ["mem_61148052", *other, "projects, importance 3"]
    answer = ['"content":', *fact, *found]

    def tall(lines: list[str]) -> float:
        return row * len(lines) + (12 if phone else 14)

    # Three cards with two boxes each: beside each other, or one below the other on a phone.
    cards = [
        ("Claude Desktop", "MCP client", "stores a fact", store, stored),
        ("MongoDB", "database selfhub", "keeps it", kept, older),
        ("Claude Code", "MCP client", "finds it", search, answer),
    ]
    x, y, boxes, feet = (12.0 if phone else 24.0), (12.0 if phone else 58.0), [], []
    steps = ("One client stores a fact", "MongoDB keeps it", "Another client finds it")
    for i, (name, kind, does, upper, lower) in enumerate(cards):
        one = (x + 8, y + head + space, wide - 16, tall(upper))
        two = (x + 8, one[1] + one[3] + space, wide - 16, tall(lower))
        low = two[1] + two[3] + space
        if phone:
            pic.add(
                pic.panel(
                    (x, y, wide, low + foot - y), head, 14, f"{i + 1}  {name}", does
                )
            )
        else:
            pic.add(pair(x + 2, 38, "t b", str(i + 1), steps[i], ("d", "")))
            pic.add(pic.panel((x, y, wide, low + foot - y), head, 14, name, kind))
        pic.add(pic.line(f"M{num(x)} {num(low)}h{wide}"))
        pic.add(pic.box(one, 7, "canvas"), pic.box(two, 7, "canvas"))
        boxes += [one, two]
        feet.append((x + 16, low + foot / 2 + 4))
        if phone:
            y = low + foot + 22
            if i < 2:
                pic.add(pic.line(f"M170 {num(y - 18)}v13m-4-4l4 4 4-4", "dim", 1.4))
        else:
            x += wide + 41
    call, said, mine, theirs, ask, reply = boxes
    if not phone:
        level = mine[1] + mine[3] / 2
        asks = ask[1] + ask[3] / 2
        pic.add(
            pic.line(f"M282 {num(level)}h25m-5-5l5 5-5 5", "dim", 1.4),
            pic.line(f"M598 {num(asks)}h-25m5-5l-5 5 5 5", "dim", 1.4),
            pic.line(f"M573 {num(reply[1] + 40)}h25m-5-5l5 5-5 5", "dim", 1.4),
        )
    pic.add(
        pic.frame(
            [
                (1.9, call),
                (3.5, mine),
                (4.4, said),
                (6.2, ask),
                (7.3, mine),
                (8.7, reply),
            ]
        )
    )

    # The first line of a box stands this far below its top.
    base = (6 if phone else 7) + 0.72 * row

    def text(
        box: Box, lines: list[str], looks: dict[int, str], shift: float = 0
    ) -> str:
        low = box[1] + base
        return "".join(
            say(box[0] + 9 + shift, low + j * row, line, looks.get(j, "m n"))
            for j, line in enumerate(lines)
        )

    tool, quiet, last = "m n b a", "m n d", len(kept) - 1
    pic.add(pic.enter(1.6, text(call, store, {0: tool, 1: quiet})))
    look = {0: "m n b", last: "s d"}
    pic.add(
        pic.carry(2.9, (call[0], call[1] + row, 0, 0), mine, text(mine, kept, look))
    )
    mark = pic.check(said[0] + 10, said[1] + base - 4)
    looks = {0: "m n"} if phone else {0: "k"}
    pic.add(pic.enter(4.1, mark + text(said, stored[:1], looks, 19)))
    if not phone:
        pic.add(pic.enter(4.1, text((said[0], said[1] + row, 0, 0), stored[1:], {})))

    # The older memory is there all the time. It steps back while the search runs.
    dim = pic.track("opacity", [(0, 1), (7, 1), (7.3, 0.4), (8.7, 0.4), (9, 1)])
    rest = text(theirs, older, {0: "m n b", len(older) - 1: "s d"})
    pic.add(f'<g opacity="1">{dim}{rest}</g>')

    if phone:
        spot = (ask[0] + 9, ask[1] + base)
        query = pair(*spot, "m n", "search_memories", '"query": "pnpm"', ("b a", ""))
    else:
        query = text(ask, search, {0: tool})
    pic.add(pic.enter(5.9, query))
    before = fact[0].partition("pnpm")[0]
    low = mine[1] + base + row
    hit = (
        f'<text class="m n" x="{num(mine[0] + 9)}" y="{num(low)}">'
        f'<tspan fill="none">{html.escape(before)}</tspan>'
        f'<tspan class="a b" text-decoration="underline">pnpm</tspan></text>'
    )
    pic.add(pic.enter(7.2, hit))
    pic.add(pic.carry(8.1, mine, reply, text(reply, answer, {0: quiet})))

    def state(foot: tuple[float, float], opened: bool, words: str) -> str:
        """The words, and a green dot in the ring while the server runs."""
        cx, cy = foot
        dot = (
            f'<circle cx="{num(cx)}" cy="{num(cy - 4)}" r="2.4" fill="{pic.color["done"]}"/>'
            if opened
            else ""
        )
        return dot + say(cx + 12, cy, words, "s d")

    def swap(
        foot: tuple[float, float], at: float, old: str, new: str, opens: bool
    ) -> None:
        """At rest the new state. After the clear the old one, until its beat."""
        pic.add(
            f'<circle cx="{num(foot[0])}" cy="{num(foot[1] - 4)}" r="4.6" fill="none" '
            f'stroke="{pic.color["dim"]}" stroke-width="1.3"/>'
        )
        first = [(0, 0), (0.9, 0), (1.2, 1), (at, 1), (at + 0.2, 0)]
        fade = pic.track("opacity", first)
        pic.add(f'<g opacity="0">{fade}{state(foot, not opens, old)}</g>')
        pic.add(pic.enter(at + 0.15, state(foot, opens, new)))

    running = "open, with its own server"
    swap(feet[0], 5, running, "closed, its server has stopped", False)
    swap(feet[2], 5.6, "not open yet", running, True)
    pic.add(say(feet[1][0] - 2, feet[1][1], "stays when every client is closed", "s d"))
    pic.write(
        "how-it-works",
        y - 22 + 12 if phone else reply[1] + reply[3] + space + foot + 24,
        "One client stores a fact, another one finds it",
        f"Claude Desktop calls store_memory with the content {FACT}. SelfHub answers: "
        "memory stored successfully, with the id mem_91430bf6, and MongoDB keeps it. Claude Desktop "
        "closes and its server stops. Later Claude Code, with its own server, calls "
        "search_memories with the query pnpm and gets the same text back, relevance high, score 0.56.",
        sizes,
    )


def install_once(theme: str, phone: bool) -> None:
    install(INSTALL, theme, phone)


draw(install_once, how_it_works)
