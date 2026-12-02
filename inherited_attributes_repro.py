#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproduce: /Rotate, /CropBox and /Resources set on a /Pages node, against the same value set on the page.

Writes small PDFs into a temporary folder (standard library only), then parses each with docling-parse
(DoclingPdfParser and PdfEditor) and reads pypdfium2's view of it. Every inherited file has a twin that
sets the same value on the page dictionary; the twin is what the inherited file should read like.

Columns:
  pdfium        rotation and displayed size from pypdfium2
  size          docling-parse page size: inherited / on the page
  worst pt      largest difference of any word-cell corner between the inherited file and its twin
  words         docling-parse word cells: inherited / on the page
  editor image  PdfEditor.render_page(scale=1) size: inherited / on the page

usage: pip install docling-parse pypdfium2; python inherited_attributes_repro.py
"""

import tempfile
from importlib.metadata import version
from pathlib import Path

import pypdfium2 as pdfium
from docling_parse.pdf_editor import PdfEditor
from docling_parse.pdf_parser import DoclingPdfParser

CONTENT = (
    b"BT /F1 12 Tf 120 660 Td (ALPHA) Tj ET\n"
    b"BT /F1 12 Tf 280 450 Td (MIDDLE) Tj ET\n"
    b"BT /F1 12 Tf 420 170 Td (OMEGA) Tj ET\n"
)
MEDIA = "/MediaBox [0 0 612 792]"
CROP = "/CropBox [100 150 512 692]"


def write(path, page="", parent="", grandparent=None, pages=1, resources="page"):
    """`pages` pages under /Pages (parent); with `grandparent`, a root /Pages above it.
    `resources` names the level that carries the page's /Resources."""
    res = "/Resources << /Font << /F1 3 0 R >> >>"
    levels = {"page": page, "parent": parent, "grandparent": grandparent or ""}
    levels[resources] += " " + res
    root, holder = 2, (5 if grandparent is not None else 2)
    first = 6
    kids = " ".join(f"{first + i} 0 R" for i in range(pages))
    objs = {
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        3: "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        4: b"<< /Length %d >>\nstream\n" % len(CONTENT) + CONTENT + b"\nendstream",
    }
    if grandparent is not None:
        objs[2] = f"<< /Type /Pages /Kids [5 0 R] /Count {pages} {levels['grandparent']} >>"
        objs[5] = f"<< /Type /Pages /Parent 2 0 R /Kids [{kids}] /Count {pages} {levels['parent']} >>"
    else:
        objs[2] = f"<< /Type /Pages /Kids [{kids}] /Count {pages} {levels['parent']} >>"
        objs[5] = "<< >>"
    for i in range(pages):
        objs[first + i] = f"<< /Type /Page /Parent {holder} 0 R {MEDIA} {levels['page']} /Contents 4 0 R >>"
    out = bytearray(b"%PDF-1.7\n")
    offsets = []
    for n in range(1, len(objs) + 1):
        offsets.append(len(out))
        body = objs[n] if isinstance(objs[n], bytes) else objs[n].encode("latin-1")
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    Path(path).write_bytes(bytes(out))


def parsed(path, page_no):
    page = DoclingPdfParser(loglevel="fatal").load(str(path)).get_page(page_no)
    words = {}
    for c in page.word_cells:
        r = c.rect
        words[c.text] = (r.r_x0, r.r_y0, r.r_x1, r.r_y1, r.r_x2, r.r_y2, r.r_x3, r.r_y3)
    return (page.dimension.width, page.dimension.height), words


def editor_size(path, page_no):
    with PdfEditor(source=str(path)) as editor:
        return editor.render_page(page_no=page_no, scale=1.0).size


def pdfium_view(path, page_no):
    page = pdfium.PdfDocument(str(path))[page_no - 1]
    return f"{page.get_rotation()}, {page.get_width():g}x{page.get_height():g}"


def worst(a, b):
    if set(a) != set(b):
        return "n/a"
    return f"{max(max(abs(x - y) for x, y in zip(a[w], b[w])) for w in a):.1f}"


CASES = [
    # label, inherited file arguments, twin file arguments
    ("/Rotate 90 on /Pages", dict(parent="/Rotate 90"), dict(page="/Rotate 90")),
    ("/Rotate 180 on /Pages", dict(parent="/Rotate 180"), dict(page="/Rotate 180")),
    ("/Rotate 270 on /Pages", dict(parent="/Rotate 270"), dict(page="/Rotate 270")),
    ("/Rotate -90 on /Pages", dict(parent="/Rotate -90"), dict(page="/Rotate -90")),
    ("/CropBox on /Pages", dict(parent=CROP), dict(page=CROP)),
    ("/CropBox /Rotate 90 on /Pages", dict(parent=CROP + " /Rotate 90"), dict(page=CROP + " /Rotate 90")),
    ("/Rotate 90 on the grandparent", dict(grandparent="/Rotate 90"), dict(page="/Rotate 90")),
    ("/Rotate 90 on /Pages, 2 pages", dict(parent="/Rotate 90", pages=2), dict(page="/Rotate 90", pages=2)),
    ("/Resources on /Pages", dict(resources="parent"), dict()),
    ("/Resources on the grandparent", dict(grandparent="", resources="grandparent"), dict(grandparent="")),
    ("/Resources on grandparent, 2 pages", dict(grandparent="", resources="grandparent", pages=2), dict(grandparent="", pages=2)),
]

print(f"docling-parse {version('docling-parse')}, pypdfium2 {version('pypdfium2')}")
print(f"{'set on':36} {'pdfium':12} {'size':19} {'worst pt':>8} {'words':>7} {'editor image':>22}")
with tempfile.TemporaryDirectory() as tmp:
    for i, (label, inherited_args, twin_args) in enumerate(CASES):
        inh, twin = Path(tmp) / f"inherited_{i}.pdf", Path(tmp) / f"twin_{i}.pdf"
        write(inh, **inherited_args)
        write(twin, **twin_args)
        (size_i, words_i), (size_t, words_t) = parsed(inh, 1), parsed(twin, 1)
        sizes = f"{size_i[0]:g}x{size_i[1]:g} / {size_t[0]:g}x{size_t[1]:g}"
        ed_i, ed_t = editor_size(inh, 1), editor_size(twin, 1)
        editor = f"{ed_i[0]}x{ed_i[1]} / {ed_t[0]}x{ed_t[1]}"
        print(
            f"{label:36} {pdfium_view(inh, 1):12} {sizes:19} {worst(words_i, words_t):>8} "
            f"{len(words_i):>3} / {len(words_t):<1} {editor:>22}"
        )
