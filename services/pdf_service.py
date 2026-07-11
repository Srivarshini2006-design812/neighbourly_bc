import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

_AGREEMENTS_DIR = "static/agreements"

# ── Palette ──────────────────────────────────────────────────────────────────
_PRIMARY     = colors.HexColor("#2563EB")   # brand blue
_PRIMARY_DARK = colors.HexColor("#1E40AF")
_SURFACE     = colors.HexColor("#F8FAFC")
_BORDER      = colors.HexColor("#E2E8F0")
_TEXT_PRI    = colors.HexColor("#0F172A")
_TEXT_SEC    = colors.HexColor("#64748B")
_GREEN       = colors.HexColor("#16A34A")

_TIME_SLOT_LABELS = {
    "morning":   "Morning  (6 AM – 12 PM)",
    "afternoon": "Afternoon (12 PM – 6 PM)",
    "evening":   "Evening  (6 PM – 10 PM)",
}

_TASK_LABELS = {
    "cleaning":     "Cleaning",
    "cooking":      "Cooking",
    "gardening":    "Gardening",
    "construction": "Construction",
    "delivery":     "Delivery",
    "caregiving":   "Caregiving",
    "tutoring":     "Tutoring",
    "other":        "Other",
}

_CATEGORY_LABELS = {
    "paid":      "Paid Work",
    "volunteer": "Volunteer",
    "barter":    "Barter",
}


def _fmt_date(raw) -> str:
    """Accept a date/datetime object or ISO string and return DD MMM YYYY."""
    if raw is None:
        return "—"
    if isinstance(raw, str):
        try:
            raw = datetime.fromisoformat(raw)
        except ValueError:
            return raw
    return raw.strftime("%d %b %Y")


class PdfService:

    @staticmethod
    def generate_agreement(
        chat_id: str,
        chat: dict,
        post: dict,
        poster: dict,
        worker: dict,
    ) -> str:
        """
        Build a job-agreement PDF, save it to static/agreements/{chat_id}_agreement.pdf,
        and return the URL path  /static/agreements/{chat_id}_agreement.pdf.
        """
        os.makedirs(_AGREEMENTS_DIR, exist_ok=True)
        # Sanitise chat_id to UUID characters only — prevents path traversal
        safe_id = "".join(c for c in chat_id if c.isalnum() or c == "-")
        file_path = os.path.join(_AGREEMENTS_DIR, f"{safe_id}_agreement.pdf")

        W, H = A4          # 595.27 x 841.89 pt
        c = canvas.Canvas(file_path, pagesize=A4)

        # ── Header band ──────────────────────────────────────────────────────
        c.setFillColor(_PRIMARY)
        c.rect(0, H - 72, W, 72, fill=1, stroke=0)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(30, H - 38, "NEIGHBOURLY")

        c.setFont("Helvetica", 10)
        c.drawString(30, H - 56, "Job Agreement")

        # Agreement ID (top-right)
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 30, H - 38, f"Agreement ID: {chat_id[:8].upper()}")
        c.drawRightString(
            W - 30, H - 52,
            f"Generated: {datetime.utcnow().strftime('%d %b %Y, %H:%M UTC')}"
        )

        # ── Status pill ───────────────────────────────────────────────────────
        pill_y = H - 100
        c.setFillColor(_GREEN)
        c.roundRect(30, pill_y, 90, 18, 9, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(75, pill_y + 5, "✓  CONFIRMED")

        # ── Section helper ────────────────────────────────────────────────────
        def section_header(label: str, y: float) -> float:
            c.setFillColor(_PRIMARY)
            c.rect(30, y - 2, W - 60, 20, fill=1, stroke=0)
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(36, y + 4, label.upper())
            return y - 2 - 6          # return y below the band

        def row(label: str, value: str, y: float) -> float:
            """Draw one label/value row; returns next y."""
            # light alternating background handled by caller if needed
            c.setFillColor(_TEXT_SEC)
            c.setFont("Helvetica", 9)
            c.drawString(36, y, label)

            c.setFillColor(_TEXT_PRI)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(200, y, str(value) if value else "—")

            # thin separator
            c.setStrokeColor(_BORDER)
            c.setLineWidth(0.4)
            c.line(30, y - 5, W - 30, y - 5)

            return y - 18

        # ── JOB DETAILS section ───────────────────────────────────────────────
        y = pill_y - 30
        y = section_header("Job Details", y)
        y -= 4

        y = row("Task",        _TASK_LABELS.get(post.get("task_type", ""), post.get("task_type", "—")), y)
        y = row("Category",    _CATEGORY_LABELS.get(post.get("post_category", ""), post.get("post_category", "—")), y)
        y = row("Title",       post.get("title", "—"), y)
        y = row("Location",    f"{post.get('area_name', '')}  {post.get('district', '')}".strip() or "—", y)

        # Description (may be long — wrap manually)
        desc = post.get("description") or "—"
        c.setFillColor(_TEXT_SEC)
        c.setFont("Helvetica", 9)
        c.drawString(36, y, "Description")
        c.setFillColor(_TEXT_PRI)
        c.setFont("Helvetica", 9)

        # Simple word-wrap at ~65 chars
        words = desc.split()
        line, lines = "", []
        for w in words:
            if len(line) + len(w) + 1 <= 65:
                line = (line + " " + w).strip()
            else:
                lines.append(line)
                line = w
        if line:
            lines.append(line)

        for i, ln in enumerate(lines[:4]):          # cap at 4 lines
            c.drawString(200, y - i * 12, ln)
        y -= max(len(lines[:4]), 1) * 12 + 10

        c.setStrokeColor(_BORDER)
        c.setLineWidth(0.4)
        c.line(30, y, W - 30, y)
        y -= 10

        # ── SCHEDULE & PAY section ────────────────────────────────────────────
        y = section_header("Schedule & Pay", y)
        y -= 4

        y = row("Work Date",  _fmt_date(chat.get("work_date")), y)
        y = row("Time Slot",  _TIME_SLOT_LABELS.get(chat.get("work_time_slot", ""), chat.get("work_time_slot", "—")), y)
        y = row("Agreed Pay", f"\u20b9{chat.get('agreed_pay', '—')}/day", y)
        y -= 6

        # ── PARTIES section ───────────────────────────────────────────────────
        y = section_header("Parties", y)
        y -= 4

        y = row("Poster (Client)", poster.get("name", "—"), y)
        y = row("Worker",          worker.get("name", "—"), y)
        y -= 6

        # ── Footer ────────────────────────────────────────────────────────────
        footer_y = 40
        c.setFillColor(_BORDER)
        c.rect(0, 0, W, footer_y, fill=1, stroke=0)

        c.setFillColor(_TEXT_SEC)
        c.setFont("Helvetica", 7.5)
        c.drawCentredString(
            W / 2, footer_y - 14,
            "This document is auto-generated by Neighbourly and serves as a record of the agreed job terms."
        )
        c.drawCentredString(
            W / 2, footer_y - 26,
            "Neighbourly is not liable for disputes arising from this agreement."
        )

        c.save()
        return f"/static/agreements/{safe_id}_agreement.pdf"
