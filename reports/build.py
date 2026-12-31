"""Build the paper as Word files. Every measured number is read from results/.

    python reports/build.py          needs python-docx, matplotlib and Pillow

reports/team.json holds names and roll numbers and is not in git. Two files are made:
Pathlight_Submission.docx with the team table, and Pathlight_Paper.docx without it.
"""
import json
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt

import figures
from paper import ABSTRACT, KEYWORDS, REFERENCES, SECTIONS
from word import ALIGN, HERE, columns, figure, grid, style, text

TITLE = "Linux File Permission Auditor: Path-Aware Checking Validated Against the Kernel"
PROJECT = HERE.parent
a1, a2, a3, a4, a5 = (figures.load(name) for name in ("a1", "a2", "a3", "a4", "a5"))
broken = json.loads((PROJECT / "results/a1/broken.json").read_text())
places = a3["places"]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def n(x):
    return f"{x:,}"


def facts():
    """The numbers in the text. Each `assert` guards a sentence that says all, none or only."""
    ours, mode = a1["totals"]["permguard"], a1["totals"]["mode_only"]
    cells = [c for person in ours.values() for c in person.values()]
    assert all(c["false_alarms"] == c["missed"] == 0 for c in cells)
    assert all(c["missed"] == 0 for person in mode.values() for c in person.values())
    assert all(sum(v[k] for v in rule.values() for k in v) == 0 for name, rule in broken.items() if name == "nothing broken")
    wrong = {name: sum(sum(v.values()) for v in rule.values()) for name, rule in broken.items() if name != "nothing broken"}
    assert all(wrong.values()) and min(wrong, key=wrong.get) == "sticky folder owner"
    s, sm = ours["stranger"], mode["stranger"]
    p, f = a2["methods"]["pathlight"], a2["methods"]["find"]
    assert p["missed"] == ["app/credentials.json", "app/passwords.txt", "app/wp-config.php", "exports/2026/january.csv",
                           "team/contracts.txt", "team/payroll.csv"]
    assert p["false_alarms"] == ["talks/lecture.key", "talks/public-cert.pem", "talks/recipes.bak"]
    assert not p["not_on_the_sheet"] and not f["not_on_the_sheet"] and a2["nothing_changed_by_the_scan"]
    assert set(p["missed"]) <= set(f["missed"])
    replaced = "file others can replace"
    gain = p["by_kind"][replaced]["flagged"] - f["by_kind"][replaced]["flagged"]
    assert gain == p["found"] - f["found"]
    assert p["by_kind"]["shielded by a private folder"]["flagged"] == 0 and p["by_kind"]["shielded by a private folder"]["planted"] == 10
    home, opened, etc, usr = places["home"], places["home, if it were open"], places["/etc"], places["/usr"]
    assert home["access"]["read"] == home["access"]["change"] == home["access"]["delete"] == 0 and home["alerts"] == 0
    assert not etc["changed_by_the_scan"] and not usr["changed_by_the_scan"]
    assert etc["by_rule"] == {"R5": 1} and usr["by_rule"] == {"R4": 1, "R5": 5}
    assert usr["find"]["pathlight_says_fine"] == 19 == usr["find"]["by_command"]["SUID or SGID file"] - 1
    assert opened["by_rule"]["R3"] + opened["by_rule"]["R2"] > opened["alerts"] / 2
    for round_ in (a5["fix"], a5["keep sharing"]):
        assert round_["gone"] == round_["alerts_before"] and not (round_["still_there"] or round_["new"] or round_["owner_lost"])
        assert round_["alerts_before"] == a5["fix"]["alerts_before"]
    assert {r["run"]["python"] for r in (a1, a2, a3, a4, a5)} == {"3.14.4"}
    assert len({r["run"]["kernel"] for r in (a1, a2, a3, a4, a5)}) == 1
    big, mid, small = (a4["sizes"][k] for k in ("100000", "10000", "1000"))
    lines = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in (PROJECT / "pathlight").glob("*.py"))
    tests = sum(len(re.findall(r"^    def test_", path.read_text(encoding="utf-8"), re.M)) for path in (PROJECT / "tests").glob("*.py"))
    return {
        "a1_files": n(a1["files"]), "a1_answers": n(sum(c["checked"] for c in cells)),
        "mode_false": f"{sm['read']['false_alarms'] / sm['read']['said_yes']:.0%}",
        "s_mode": n(sm["read"]["said_yes"]), "s_read": n(s["read"]["kernel_yes"]), "s_delete": n(s["delete"]["kernel_yes"]),
        "b_few": n(wrong["sticky folder owner"]),
        "p_found": p["found"], "p_false": len(p["false_alarms"]), "f_found": f["found"], "f_false": len(f["false_alarms"]),
        "gain": {6: "six"}[gain],
        "home_files": n(home["stats"]["files"]), "home_find": n(home["find"]["alerts"]), "home_alerts": {0: "none"}[home["alerts"]],
        "home_low": n(home["low"]), "home_r3": n(home["low_hides"]["R3"]),
        "open_alerts": n(opened["alerts"]), "open_r3": n(opened["by_rule"]["R3"]), "open_r2": n(opened["by_rule"]["R2"]),
        "usr_find": usr["find"]["alerts"], "usr_known": usr["find"]["pathlight_says_fine"], "sys_alerts": {7: "seven"}[etc["alerts"] + usr["alerts"]],
        "t_big": f"{big['median_of_rest']:.1f}", "t_mid": f"{mid['median_of_rest']:.1f}", "t_small": f"{small['median_of_rest']:.1f}",
        "tf_big": f"{big['find_median']:.1f}", "mem_big": f"{big['memory_mb']:.0f}",
        "a5_gone": a5["fix"]["gone"], "a5_commands": a5["fix"]["commands"], "a5_paths": a5["fix"]["owner_paths"],
        "kernel": a1["run"]["kernel"].split("-")[0], "python": a1["run"]["python"], "lines": n(round(lines, -2)), "tests": tests}


def broken_table(doc, label):
    names = {"path": "Closed folders", "first class": "Only the first class counts", "sticky": "Sticky bit",
             "group before owner": "Owner before group", "sticky folder owner": "Folder owner and sticky bit"}
    rows = [[words, *(n(sum(v[k] for v in broken[key].values())) for k in ("false_alarms", "missed"))] for key, words in names.items()]
    grid(doc, "Wrong Answers When One Rule Is Switched Off (A1)", label, ["Rule switched off", "False yes", "False no"],
         [["None", "0", "0"], *rows], [1.75, .8, .8], note="Of {a1_answers} answers in each row.".format(**facts()))


def planted_table(doc, label):
    p, f = (a2["methods"][m]["by_kind"] for m in ("pathlight", "find"))
    names = {"public by design": "Public by design", "harmless name that looks private": "Harmless, private-looking name"}
    def rows(bad):
        return [[names.get(k, k[0].upper() + k[1:]), str(v["planted"]), str(v["flagged"]), str(f[k]["flagged"])]
                for k, v in p.items() if v["mistake"] is bad]
    totals = {bad: [str(sum(int(r[i]) for r in rows(bad))) for i in (1, 2, 3)] for bad in (True, False)}
    grid(doc, "Alerts on Planted Mistakes and Look-Alikes (A2)", label, ["Kind", "Planted", "Pathlight", "find"],
         [*rows(True), ["*All mistakes (more is better)*", *totals[True]], *rows(False),
          ["*All look-alikes (fewer is better)*", *totals[False]]], [1.75, .55, .65, .45])


def real_table(doc, label):
    body = []
    for name, words in (("/etc", "/etc"), ("/usr", "/usr"), ("home", "Home"), ("home, if it were open", "Home, if open")):
        p = places[name]
        body.append([words, n(p["stats"]["files"]), n(p["find"]["alerts"]) if "find" in p else "same", n(p["alerts"]), n(p["low"])])
    grid(doc, "Alerts for a Stranger on a Real Computer (A3)", label,
         ["Folder", "Files", "find", "Pathlight", "Low (R8)"], body, [.95, .65, .5, .65, .65],
         note="An alert is a file or folder reported at medium level or above. “If open” judges the home folder as if its mode were 755.")


TABLES = {"broken": broken_table, "planted": planted_table, "real": real_table}


def number_references():
    """Give each source a number in the order in which the text first uses it."""
    order = []
    for _, words in SECTIONS:
        for key in re.findall(r"\[@(\w+)\]", words if isinstance(words, str) else ""):
            if key not in order:
                order.append(key)
    assert set(order) == set(REFERENCES), set(order) ^ set(REFERENCES)
    return order


def label_run(doc, label, words):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = 0
    r = p.add_run(label)
    r.bold = r.italic = True
    r.font.size = Pt(9)
    text(p, words, 9, True)
    return p


def item(doc, mark, words, indent=.2):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Inches(indent), Inches(-indent)
    p.paragraph_format.tab_stops.add_tab_stop(Inches(indent))
    p.paragraph_format.space_after = Pt(2)
    text(p, f"{mark}\t{words}")
    return p


def build(path, team, submission):
    f, order = facts(), number_references()
    doc = Document()
    center = ALIGN.CENTER
    style(doc, "Normal", 10, align=ALIGN.JUSTIFY, indent=.17)
    style(doc, "Title", 22, after=8, align=center)
    border = doc.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if border is not None:
        doc.styles["Title"].element.pPr.remove(border)
    style(doc, "Heading 1", 10, 9, 4, center, caps=True, keep=True)
    style(doc, "Heading 2", 10, 6, 3, ALIGN.LEFT, italic=True, keep=True)
    style(doc, "Caption", 8, align=center, keep=True)
    doc.styles["Normal"].paragraph_format.widow_control = True
    names = [name for name, _ in team["members"]]
    info = doc.core_properties
    info.title, info.author, info.keywords, info.comments = TITLE, ", ".join(names), KEYWORDS, ""
    info.last_modified_by = "Vardan Desai"
    first = doc.sections[0]
    first.page_width, first.page_height = Emu(7560310), Emu(10692130)   # A4
    first.top_margin, first.bottom_margin, first.left_margin, first.right_margin = Inches(.75), Inches(1), Inches(.625), Inches(.625)

    doc.add_paragraph(TITLE, style="Title")
    for words, size, after in ((", ".join(names), 11, 0), ("*Woxsen University, Hyderabad, India*", None, 4 if submission else 12)):
        p = doc.add_paragraph()
        p.paragraph_format.alignment, p.paragraph_format.first_line_indent, p.paragraph_format.space_after = center, 0, Pt(after)
        text(p, words, size)
    if submission:
        grid(doc, f"{team['team']}, Operating Systems PBL 12: Linux File Permission Auditor", "I", ["Name", "Roll number", "Email"],
             [[name, roll, ""] for name, roll in team["members"]], [2.2, 1.5, 2.6], "all")
    columns(first, 1)
    columns(doc.add_section(WD_SECTION.CONTINUOUS), 2)
    label_run(doc, "Abstract—", ABSTRACT.format(**f)).paragraph_format.space_after = Pt(4)
    label_run(doc, "Index Terms—", KEYWORDS + ".")

    kinds = [kind for kind, _ in SECTIONS if kind in (*TABLES, "rules")]
    f.update({f"T_{kind}": ROMAN[i + submission] for i, kind in enumerate(kinds)})

    def fill(words):
        return re.sub(r"\[@(\w+)\]", lambda m: f"[{order.index(m[1]) + 1}]", words.format(**f))

    section = letter = 0
    for kind, words in SECTIONS:
        if kind == "#":
            section, letter = section + 1, 0
            doc.add_paragraph(f"{ROMAN[section - 1]}. {words}", style="Heading 1")
        elif kind == "##":
            letter += 1
            doc.add_paragraph(f"{'ABCDEF'[letter - 1]}. {words}", style="Heading 2")
        elif kind == "p":
            text(doc.add_paragraph(), fill(words))
        elif kind in ("list", "steps"):
            for i, line in enumerate(words, 1):
                item(doc, "•" if kind == "list" else f"{i})", fill(line))
        elif kind == "rules":
            grid(doc, "The Eight Rules", f["T_rules"], ["Rule", "Finds", "Level"],
                 [[a, b, c.replace("*", "†")] for a, b, c in words], [.4, 2.4, .6], "all",
                 note="† Critical if strangers can also change the program: for R1 a script, a program or a file in a PATH folder.")
        elif kind in TABLES:
            TABLES[kind](doc, f[f"T_{kind}"])
        elif kind == "figure":
            name, width, caption, alt = words
            if width > 4:
                columns(doc.add_section(WD_SECTION.CONTINUOUS), 1)
            figure(doc, name, width, caption, alt)
            if width > 4:
                columns(doc.add_section(WD_SECTION.CONTINUOUS), 2)
    doc.add_paragraph("References", style="Heading 1")
    for i, key in enumerate(order, 1):
        p = item(doc, f"[{i}]", "", .25)
        p.runs[0].font.size = Pt(8)
        p.paragraph_format.space_after, p.paragraph_format.alignment = Pt(1), ALIGN.LEFT
        text(p, REFERENCES[key], 8)
    columns(doc.add_section(WD_SECTION.CONTINUOUS), 2)   # makes Word level the last two columns
    doc.save(path)


if __name__ == "__main__":
    figures.draw_all()
    team = json.loads((HERE / "team.json").read_text())
    build(HERE / "Pathlight_Submission.docx", team, True)
    build(HERE / "Pathlight_Paper.docx", team, False)
    print(json.dumps(facts(), indent=1))
