"""Write two one-page PDFs that differ only in where /Resources sits.

inherited-resources-grandparent.pdf: /Resources on the root /Pages node, two levels above the page.
resources-on-page.pdf: the same /Resources on the page itself (the control).

Standard library only; the output is deterministic. Licence: Apache-2.0.
"""

import sys
from pathlib import Path

LINES = [
    "Community library notice",
    "The reading room opens at nine on weekdays and at ten on Saturdays.",
    "Returned books go in the drop box beside the main entrance.",
    "Study rooms can be booked at the front desk for up to two hours.",
    "Thank you for keeping the library quiet.",
]


def content_stream() -> bytes:
    ops = ["BT", "/F1 18 Tf", "72 700 Td", f"({LINES[0]}) Tj", "/F1 12 Tf"]
    for line in LINES[1:]:
        ops += ["0 -28 Td", f"({line}) Tj"]
    ops.append("ET")
    return "\n".join(ops).encode("ascii")


def build(resources_on_page: bool) -> bytes:
    resources = "<< /Font << /F1 5 0 R >> >>"
    stream = content_stream()
    objects = {
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        2: "<< /Type /Pages /Kids [3 0 R] /Count 1"
        + ("" if resources_on_page else f" /Resources {resources}")
        + " >>",
        3: "<< /Type /Pages /Parent 2 0 R /Kids [4 0 R] /Count 1 >>",
        4: "<< /Type /Page /Parent 3 0 R /MediaBox [0 0 612 792] /Contents 6 0 R"
        + (f" /Resources {resources}" if resources_on_page else "")
        + " >>",
        5: "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        7: "<< /Title (Community library notice) /Keywords (License: Apache-2.0) >>",
    }
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for num in range(1, 8):
        offsets[num] = len(out)
        if num == 6:
            out += f"6 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\nendobj\n"
        else:
            out += f"{num} 0 obj\n{objects[num]}\nendobj\n".encode()
    xref = len(out)
    out += b"xref\n0 8\n0000000000 65535 f \n"
    for num in range(1, 8):
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size 8 /Root 1 0 R /Info 7 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def main() -> None:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "inherited-resources-grandparent.pdf").write_bytes(build(resources_on_page=False))
    (out_dir / "resources-on-page.pdf").write_bytes(build(resources_on_page=True))


if __name__ == "__main__":
    main()
