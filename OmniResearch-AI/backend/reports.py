"""Generate a real, downloadable PDF from the stored result."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

def create_pdf(job):
    out = BytesIO()
    styles = getSampleStyleSheet()
    styles["Heading2"].textColor = colors.HexColor("#385032")
    styles["BodyText"].leading = 15
    story = []

    def add(text, style="BodyText"):
        # Standard Helvetica supports Latin-1; replace unsupported glyphs in PDF.
        clean = str(text).encode("cp1252", "replace").decode("cp1252")
        story.append(Paragraph(escape(clean).replace("\n", "<br/>"), styles[style]))
        story.append(Spacer(1, 8))

    report = job["result"]
    add("OMNIRESEARCH / EVIDENCE REPORT", "Heading2")
    add(report["title"], "Title")
    add(f"Research ID: {job['id']} | {job['mode']} | {job['created_at']}")
    add("Summary", "Heading2")
    add(report["summary"])
    add("Evidence ledger", "Heading2")
    for claim in report["claims"]:
        add(f"{claim['assessment'].upper()}: {claim['claim']}", "Heading3")
        add(claim["reason"])
        for evidence in claim["evidence"]:
            add(f"[{evidence['source_id']}] {evidence['quote']}")
    add("Limitations", "Heading2")
    add("AI-assisted evidence assessment, not independent fact verification. Web sources are search excerpts, not necessarily full pages.")
    for item in report["limitations"]:
        add(item)
    add("Sources", "Heading2")
    for source in report["sources"]:
        add(f"[{source['id']}] {source['title']} — {source.get('url') or ('Page ' + str(source.get('page')))}")
    SimpleDocTemplate(out, title="OmniResearch AI Research Report").build(story)
    return out.getvalue()
