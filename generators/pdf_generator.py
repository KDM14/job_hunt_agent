import os
import logging

logger = logging.getLogger(__name__)

def _pdf_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_lines(text: str, max_chars: int) -> list[str]:
    """
    Simple wrap by character count (monospace-ish approximation).
    Keeps existing newlines; wraps long lines at whitespace when possible.
    """
    out: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            out.append("")
            continue
        while len(line) > max_chars:
            cut = line.rfind(" ", 0, max_chars + 1)
            if cut <= 0:
                cut = max_chars
            out.append(line[:cut].rstrip())
            line = line[cut:].lstrip()
        out.append(line)
    return out


def generate_pdf(text_content: str, output_path: str) -> bool:
    """
    Generates a minimal, ATS-friendly PDF from plain text with **no native deps**.
    This avoids environment-specific segfaults seen with some PDF libraries.
    """
    try:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        # PDF basics (Letter size)
        page_w, page_h = 612, 792  # points
        margin_x, margin_top, margin_bottom = 54, 54, 54
        font_size = 10
        leading = 14
        max_chars = 95  # heuristic for 10pt Helvetica at our margins

        lines = _wrap_lines(text_content or "", max_chars=max_chars)

        # Build page contents as PDF text commands.
        pages: list[str] = []
        y = page_h - margin_top
        page_cmds: list[str] = []

        def flush_page():
            pages.append("\n".join(page_cmds))

        for line in lines:
            if y <= margin_bottom:
                flush_page()
                page_cmds = []
                y = page_h - margin_top

            if not line.strip():
                y -= leading
                continue

            stripped = line.strip()
            if stripped.startswith(("-", "*", "•")):
                content = stripped.lstrip("-*•").strip()
                line_out = f"• {content}"
            else:
                line_out = stripped

            # Set text position and draw string.
            page_cmds.append(f"1 0 0 1 {margin_x} {y} Tm ({_pdf_escape(line_out)}) Tj")
            y -= leading

        flush_page()

        # Construct a minimal PDF with Helvetica (built-in Type1 font).
        # Objects: catalog, pages, font, per-page objects + content streams.
        objects: list[bytes] = []
        xref: list[int] = []

        def add_obj(obj: str) -> int:
            objects.append(obj.encode("utf-8"))
            return len(objects)

        # 1) Font
        font_obj = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

        # 2) Pages placeholder (filled later)
        pages_kids: list[int] = []
        pages_obj_num = add_obj("<< /Type /Pages /Kids [] /Count 0 >>")

        # 3) Catalog
        catalog_obj = add_obj(f"<< /Type /Catalog /Pages {pages_obj_num} 0 R >>")

        # Page + content objects
        for content in pages:
            # Content stream
            stream = f"BT\n/F1 {font_size} Tf\n{content}\nET\n"
            stream_bytes = stream.encode("utf-8")
            content_obj = add_obj(
                f"<< /Length {len(stream_bytes)} >>\nstream\n{stream}\nendstream"
            )

            page_obj = add_obj(
                f"<< /Type /Page /Parent {pages_obj_num} 0 R "
                f"/MediaBox [0 0 {page_w} {page_h}] "
                f"/Resources << /Font << /F1 {font_obj} 0 R >> >> "
                f"/Contents {content_obj} 0 R >>"
            )
            pages_kids.append(page_obj)

        # Rewrite Pages object (object index pages_obj_num - 1)
        kids_refs = " ".join(f"{n} 0 R" for n in pages_kids)
        objects[pages_obj_num - 1] = f"<< /Type /Pages /Kids [{kids_refs}] /Count {len(pages_kids)} >>".encode(
            "utf-8"
        )

        # Write PDF file with xref
        out = bytearray()
        out.extend(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        xref.append(0)  # object 0
        for i, obj in enumerate(objects, start=1):
            xref.append(len(out))
            out.extend(f"{i} 0 obj\n".encode("utf-8"))
            out.extend(obj)
            out.extend(b"\nendobj\n")

        xref_start = len(out)
        out.extend(f"xref\n0 {len(xref)}\n".encode("utf-8"))
        out.extend(b"0000000000 65535 f \n")
        for off in xref[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("utf-8"))
        out.extend(
            f"trailer\n<< /Size {len(xref)} /Root {catalog_obj} 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode(
                "utf-8"
            )
        )

        with open(output_path, "wb") as f:
            f.write(out)

        logger.info("Generated PDF at %s", output_path)
        return True
    except Exception as e:
        logger.error("Error generating PDF at %s: %s", output_path, e)
        return False
