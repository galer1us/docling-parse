#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write inherited-rotate-cropbox.pdf: one page that inherits /Rotate and /CropBox from its /Pages node.

The page dictionary sets only /MediaBox [0 0 612 792]. The /Pages node above it sets /Rotate 90 and
/CropBox [36 36 576 756] (ISO 32000-1, 7.7.3.4: both are inheritable). A viewer shows a landscape page,
720 x 540 pt, with every line of text upright: the content stream draws the text turned a quarter turn
counter-clockwise, as a landscape page stored in portrait orientation is drawn.

Standard library only. The output is the same byte for byte on every run.

usage: python3 make_inherited_rotate_cropbox.py [out.pdf]
"""

import sys
from pathlib import Path

MEDIA_BOX = (0, 0, 612, 792)
CROP_BOX = (36, 36, 576, 756)
ROTATE = 90

TITLE = "Community Garden Notes"
LINES = [
    "The north beds were turned over in early spring and planted with beans and peas.",
    "Rain was steady through April, so the water butts stayed full for most of May.",
    "Volunteers met on Saturday mornings to weed, mulch and repair the fence.",
    "The herb corner now holds thyme, sage, mint and two kinds of basil.",
    "Next season the group plans a second compost bay and a small seed library.",
]


def display_to_user(x_disp, y_disp):
    """Map a point of the displayed page (bottom-left origin, after /Rotate 90 and the crop) to user space."""
    cx0, cy0, cx1, _ = CROP_BOX
    width = cx1 - cx0
    return cx0 + (width - y_disp), cy0 + x_disp


def show(text, size, x_disp, y_disp):
    x, y = display_to_user(x_disp, y_disp)
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    # text matrix [0 1 -1 0 x y]: the baseline runs up the stored page, which reads left to right once displayed
    return f"BT /F1 {size} Tf 0 1 -1 0 {x:g} {y:g} Tm ({escaped}) Tj ET\n"


def content():
    ops = show(TITLE, 20, 60, 470)
    for i, line in enumerate(LINES):
        ops += show(line, 12, 60, 420 - 28 * i)
    return ops.encode("latin-1")


def build():
    stream = content()
    box = lambda b: "[" + " ".join(str(v) for v in b) + "]"  # noqa: E731
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [3 0 R] /Count 1 /Rotate {ROTATE} /CropBox {box(CROP_BOX)} >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox {box(MEDIA_BOX)} "
        "/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< /Title (Inherited /Rotate and /CropBox)"
        "/Subject (Synthetic test document. Licensed under the Apache License, Version 2.0.) "
        "/Producer (make_inherited_rotate_cropbox.py) >>",
    ]
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        body = obj if isinstance(obj, bytes) else obj.encode("latin-1")
        out += f"{number} 0 obj\n".encode("latin-1") + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("latin-1")
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 6 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    ).encode("latin-1")
    return bytes(out)


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "inherited-rotate-cropbox.pdf")
    target.write_bytes(build())
    print(target)
