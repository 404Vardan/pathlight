"""Small helpers that lay out a Word file as an IEEE paper. Needs python-docx."""
from pathlib import Path

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as ALIGN
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).parent


def text(paragraph, words, size=None, bold=None):
    """Add words. *Stars* mark italics."""
    for i, part in enumerate(words.split("*")):
        if part:
            r = paragraph.add_run(part)
            r.italic = True if i % 2 else None
            r.bold = bold
            if size:
                r.font.size = Pt(size)
    return paragraph


def style(doc, name, size, before=0, after=0, align=None, bold=False, italic=False, caps=False, indent=0, keep=False):
    s = doc.styles[name]
    s.font.name, s.font.size, s.font.bold, s.font.italic, s.font.small_caps = "Times New Roman", Pt(size), bold, italic, caps
    s.font.color.rgb = RGBColor(0, 0, 0)
    fonts = s.element.get_or_add_rPr().get_or_add_rFonts()
    for kind in list(fonts.attrib):
        if "Theme" in kind:
            del fonts.attrib[kind]
    for kind in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(kind), "Times New Roman")
    f = s.paragraph_format
    f.space_before, f.space_after, f.line_spacing, f.keep_with_next = Pt(before), Pt(after), 1.0, keep
    f.first_line_indent = Inches(indent)
    if align is not None:
        f.alignment = align


def columns(section, number):
    cols = section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(number))
    cols.set(qn("w:space"), "360")


def grid(doc, caption, label, head, body, widths, first_left=True, note=None):
    """A table with rules above, under the head and below, as IEEE papers use."""
    p = doc.add_paragraph(style="Caption")
    text(p, f"TABLE {label}")
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(0)
    p = doc.add_paragraph(style="Caption")
    text(p, caption).runs[0].font.small_caps = True
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(3)
    t = doc.add_table(rows=0, cols=len(head))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for i, line in enumerate([head, *body]):
        cells = t.add_row().cells
        for j, value in enumerate(line):
            cells[j].width = Inches(widths[j])
            p = cells[j].paragraphs[0]
            p.paragraph_format.first_line_indent = 0
            p.paragraph_format.alignment = ALIGN.LEFT if (j == 0 and first_left) or first_left == "all" else ALIGN.CENTER
            p.paragraph_format.keep_with_next = i < len(body) or bool(note)
            text(p, value, 8, bold=True if i == 0 else None)
            edges = {"top": 8 if i == 0 else 0, "bottom": 4 if i == 0 else (8 if i == len(body) else 0)}
            props = cells[j]._tc.get_or_add_tcPr()
            borders = OxmlElement("w:tcBorders")
            for edge, weight in edges.items():
                if weight:
                    e = OxmlElement(f"w:{edge}")
                    for k, v in (("val", "single"), ("sz", str(weight)), ("space", "0"), ("color", "000000")):
                        e.set(qn(f"w:{k}"), v)
                    borders.append(e)
            props.append(borders)
        no_split = OxmlElement("w:cantSplit")
        t.rows[-1]._tr.get_or_add_trPr().append(no_split)
    header = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(header)
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = 0
    p.paragraph_format.space_after = Pt(6)
    if note:
        text(p, note, 8)
    else:
        p.paragraph_format.line_spacing = Pt(4)


def figure(doc, name, width, caption, alt):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent, p.paragraph_format.alignment = 0, ALIGN.CENTER
    p.paragraph_format.keep_with_next, p.paragraph_format.space_before = True, Pt(6)
    p.add_run().add_picture(str(HERE / name), width=Inches(width))
    doc.element.body.xpath(".//wp:docPr")[-1].set("descr", alt)
    p = doc.add_paragraph(style="Caption")
    p.paragraph_format.alignment, p.paragraph_format.keep_with_next = ALIGN.JUSTIFY, False
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(3), Pt(8)
    text(p, caption)
