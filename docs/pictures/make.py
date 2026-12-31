"""Draw the moving pictures in the README. Needs: pip install fonttools brotli

The numbers in results.svg are read from results/, never typed here. Every picture is drawn in its
finished state first, so it still makes sense for people who switched animation off.
"""
import base64
import io
import json
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
INK, SOFT, SKY, PALE, WHITE = "#13233a", "#4b5e77", "#a9cff2", "#eaf2f9", "#fff"
READ, CHANGE, TAKE = "#ffd02e", "#ff8a24", "#ee3560"


def font(name, file, letters):
    """Only the letters we use, packed into the picture: GitHub blocks outside fonts."""
    face = TTFont(ROOT / "site/vendor" / file)
    small = subset.Subsetter()
    small.populate(text=letters)
    small.subset(face)
    face.flavor = "woff2"
    out = io.BytesIO()
    face.save(out)
    data = base64.b64encode(out.getvalue()).decode()
    return f'@font-face{{font-family:"{name}";src:url(data:font/woff2;base64,{data});font-weight:100 800}}'


def save(name, w, h, back, title, body, css):
    letters = "".join(sorted(set(body)))
    fonts = font("D", "funnel-display.woff2", letters) + font("M", "jetbrains-mono.woff2", letters)
    (HERE / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">'
        f"<title>{title}</title><style>{fonts}"
        "text{font-family:D,system-ui,sans-serif;font-weight:600}.m{font-family:M,monospace;font-weight:500}"
        f"{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
        f'<rect width="{w}" height="{h}" rx="20" fill="{back}"/>{body}</svg>\n', encoding="utf-8", newline="\n")


def text(x, y, words, size=28, fill=INK, cls="", anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" class="{cls}" text-anchor="{anchor}">{words}</text>'


def person(fill=INK):
    """Stands on y=0, centred on x=0."""
    return f'<circle cy="-66" r="13" fill="{fill}"/><path d="M-17 0v-30a17 17 0 0 1 34 0V0z" fill="{fill}"/>'


def frames(name, prop, *steps):
    return f"@keyframes {name}{{" + "".join(f"{at}{{{prop}:{value}}}" for at, value in steps) + "}"


# --- 1. one walk to an open file, one to a locked file ---

def door(x, y, leaf):
    return (f'<g transform="translate({x} {y})"><path d="M-40 0v-122h80V0z" fill="{INK}"/>'
            f'<path d="M-32 0v-114h64V0z" fill="{READ}"/>'
            f'<g transform="translate(-32 0)"><g class="{leaf}"><path d="M0 0v-114h64V0z" fill="{WHITE}"/>'
            f'<circle cx="54" cy="-54" r="4.5" fill="{INK}"/></g></g></g>')


def paper(x, y, cls=""):
    return (f'<g transform="translate({x} {y})"><g class="{cls}"><path d="M-33 0v-92h44l22 22V0z" fill="{WHITE}"/>'
            f'<path d="M11-92v22h22z" fill="{INK}"/>'
            f'<path d="M-19-52h38M-19-36h38M-19-20h24" stroke="{INK}" stroke-width="5"/></g></g>')


def walk():
    body = text(40, 70, "Linux checks every folder on the way", 44)
    lanes = (
        (300, "one", (("home", "755", "d1"), ("asha", "700", "shut")), "plan.txt 644",
         "The file is open to all. A closed folder hides it."),
        (590, "two", (("srv", "755", "d3"), ("team", "777", "d4")), "keys.txt 600",
         "The file is locked. In this folder, anyone can delete it."))
    for y, lane, doors, name, says in lanes:
        body += f'<path d="M40 {y}H920" stroke="{INK}" stroke-width="4"/>'
        for x, (folder, bits, leaf) in zip((290, 540), doors):
            body += door(x, y, leaf) + text(x, y + 38, f"{folder} {bits}", 26, cls="m", anchor="middle")
        body += paper(800, y, "gone" if lane == "two" else "") + text(800, y + 38, name, 26, cls="m", anchor="middle")
        body += f'<g transform="translate(90 {y})"><g class="{lane}">{person()}</g></g>'
        body += text(40, y - 150, says, 30, cls=lane + "s")
    css = (".one,.two,.d1,.d3,.d4,.gone,.ones,.twos,.shut path{animation:one 13s ease-in-out infinite}"
           ".d1,.d3,.d4{transform:scaleX(.16)}.one{transform:translateX(370px)}.two{transform:translateX(630px)}"
           f".shut path{{fill:{TAKE}}}.gone{{transform:rotate(14deg) translateY(-8px);opacity:.28}}")
    css += "".join(f".{n}{{animation-name:{n}}}" for n in ("two", "d1", "d3", "d4", "gone", "ones", "twos"))
    css += ".shut path{animation-name:shut}"
    css += frames("one", "transform", ("0%,4%", "translateX(0)"), ("13%,16%", "translateX(125px)"),
                  ("27%", "translateX(370px)"), ("29%", "translateX(356px)"), ("31%,97%", "translateX(370px)"), ("100%", "translateX(0)"))
    css += frames("two", "transform", ("0%,42%", "translateX(0)"), ("50%,53%", "translateX(125px)"),
                  ("60%,63%", "translateX(375px)"), ("72%,97%", "translateX(630px)"), ("100%", "translateX(0)"))
    for name, start in (("d1", 11), ("d3", 49), ("d4", 59)):
        css += frames(name, "transform", (f"0%,{start}%", "scaleX(1)"), (f"{start + 4}%,97%", "scaleX(.16)"), ("100%", "scaleX(1)"))
    css += frames("shut", "fill", ("0%,27%", WHITE), ("30%,97%", TAKE), ("100%", WHITE))
    css += frames("gone", "transform", ("0%,73%", "none;opacity:1"), ("78%,97%", "rotate(14deg) translateY(-8px);opacity:.28"), ("100%", "none;opacity:1"))
    css += frames("ones", "opacity", ("0%,30%", 0), ("34%,97%", 1), ("100%", 0))
    css += frames("twos", "opacity", ("0%,75%", 0), ("79%,97%", 1), ("100%", 0))
    save("walk.svg", 960, 660, SKY, "Two walks along a path. An open file is hidden by a closed folder. "
         "A locked file can still be deleted, because its folder is open to everyone.", body, css)


# --- 2. how one account becomes another ---

def chain():
    y = 270
    line = f"M90 {y - 40}H870"
    body = text(40, 70, "One open file can lead to root", 44, WHITE)
    body += f'<path d="{line}" stroke="{SOFT}" stroke-width="5"/>'
    body += f'<path class="trail" d="{line}" pathLength="100" stroke-dasharray="100 100" stroke="{TAKE}" stroke-width="8"/>'
    for x, name, cls, at, anchor in ((102, "a stranger", "", 40, "start"), (480, "asha", "p2", 480, "middle"), (858, "root", "p3", 858, "middle")):
        body += (f'<circle cx="{x}" cy="{y - 40}" r="62" fill="{INK}"/><circle class="{cls}" cx="{x}" cy="{y - 40}" r="56" fill="{TAKE}"/>'
                 f'<g transform="translate({x} {y})">{person(WHITE)}</g>' + text(at, y + 68, name, 30, WHITE, anchor=anchor))
    for x, does, name in ((291, "replaces", ".bashrc"), (669, "changes", "backup")):
        body += f'<g transform="translate({x} {y + 6})">{paper(0, 0)}</g>'
        body += text(x, y - 104, does, 30, WHITE, anchor="middle") + text(x, y + 68, name, 28, WHITE, "m", "middle")
    css = (".trail,.p2,.p3{animation:trail 9s linear infinite}.p2{animation-name:p2}.p3{animation-name:p3}")
    css += frames("trail", "stroke-dashoffset", ("0%,6%", 100), ("16%,24%", 75), ("34%,42%", 50), ("52%,60%", 25), ("70%,97%", 0), ("100%", 100))
    css += frames("p2", "fill", ("0%,31%", SOFT), ("34%,97%", TAKE), ("100%", SOFT))
    css += frames("p3", "fill", ("0%,67%", SOFT), ("70%,97%", TAKE), ("100%", SOFT))
    save("chain.svg", 960, 380, INK, "A stranger replaces asha's .bashrc and becomes asha, "
         "then changes a backup job and becomes root.", body, css)


# --- 3. what happens to one file ---

def steps():
    y, stops = 190, (("Scan", "names", "and modes"), ("Walk", "the whole", "path"), ("Judge", "by eight", "rules"),
                     ("Explain", "the reason", "and a fix"), ("Show", "terminal,", "page or app"))
    body = text(40, 70, "What happens to every file", 44)
    body += f'<path d="M40 {y}H920" stroke="{INK}" stroke-width="4"/>'
    css = ".sheet,.stop{animation:sheet 11s ease-in-out infinite}.sheet{transform:translateX(736px)}"
    moves = []
    for i, (name, *more) in enumerate(stops):
        x, at = 40 + 184 * i, 3 + 18 * i
        body += f'<path class="stop s{i}" d="M{x} {y}h150" stroke="{TAKE}" stroke-width="12"/>'
        body += text(x, y + 52, name, 36) + "".join(text(x, y + 88 + 32 * n, line, 27) for n, line in enumerate(more))
        moves.append((f"{at}%,{at + 11}%" if i < 4 else f"{at}%,97%", f"translateX({184 * i}px)"))
        css += f".s{i}{{animation-name:s{i}}}" + frames(f"s{i}", "opacity", (f"0%,{max(at - 2, 1)}%", 0), (f"{at + 1}%,97%", 1), ("100%", 0))
    css += frames("sheet", "transform", ("0%", "translateX(0)"), *moves, ("100%", "translateX(0)"))
    body += f'<g class="sheet"><g transform="translate(115 {y - 8}) scale(.8)">{paper(0, 0)}</g></g>'
    save("steps.svg", 960, 340, READ, "Pathlight scans names and modes, walks the whole path, judges by eight rules, "
         "explains the reason and a fix, and shows it in the terminal, a page or the app.", body, css)


# --- 4. the results ---

def results():
    a1 = json.loads((ROOT / "results/a1/summary.json").read_text())["totals"]["permguard"]
    cells = [cell for who in a1.values() for cell in who.values()]
    asked, right = sum(c["checked"] for c in cells), sum(c["correct"] for c in cells)
    assert asked == right == 450_000, "the picture says that every answer matched"
    a2 = json.loads((ROOT / "results/a2/summary.json").read_text())["methods"]
    assert set(a2) == {"pathlight", "find"}
    body = text(40, 70, f"{asked:,} answers, all the same as Linux", 44)
    for col in range(50):
        dots = "".join(f"M{48 + col * 17.63:.1f} {112 + row * 17.6:.1f}h.01" for row in range(9))
        body += (f'<path class="on" style="animation-delay:{col * .05:.2f}s" d="{dots}" stroke="{INK}" '
                 'stroke-width="11" stroke-linecap="round"/>')
    body += text(40, 302, "Each dot is 1,000 answers", 26, SOFT)
    y, hollow = 372, f'fill="none" stroke="{INK}" stroke-width="2"'
    for who, name in (("pathlight", "Pathlight"), ("find", "find commands")):
        found, wrong, planted = a2[who]["found"], len(a2[who]["false_alarms"]), a2[who]["mistakes"]
        body += text(40, y, f"{name}: {found} of {planted} mistakes found, {wrong} false alarms", 30)
        for i in range(planted + wrong):
            false = i >= planted
            look = f'fill="{TAKE}"' if false else f'fill="{INK}"' if i < found else hollow
            body += (f'<rect class="on" style="animation-delay:{2.6 + i * .03:.2f}s" x="{41 + i * 16 + 8 * false}" '
                     f'y="{y + 18}" width="11" height="38" rx="2" {look}/>')
        y += 112
    for x, words, look in ((40, "found", f'fill="{INK}"'), (170, "missed", hollow), (315, "false alarm", f'fill="{TAKE}"')):
        body += f'<rect x="{x + 1}" y="565" width="14" height="24" rx="2" {look}/>' + text(x + 26, 587, words, 26, SOFT)
    css = ".on{animation:on 14s infinite both}" + frames("on", "opacity", ("0%", .1), ("3%,94%", 1), ("100%", .1))
    p, f = a2["pathlight"], a2["find"]
    save("results.svg", 960, 620, PALE, f"All {asked:,} answers matched the Linux kernel. Of {p['mistakes']} planted mistakes, Pathlight found "
         f"{p['found']} with {len(p['false_alarms'])} false alarms, and find commands found {f['found']} with {len(f['false_alarms'])}.", body, css)


if __name__ == "__main__":
    walk()
    chain()
    steps()
    results()
