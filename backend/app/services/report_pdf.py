import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.schemas.report import ReportView


def render_report_pdf(report: ReportView) -> bytes:
    if report.status != "ready":
        raise ValueError("Report is not ready")
    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, title="RoundZero Interview Report")
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#35308C")
    body = []

    def line(value: str, style: str = "BodyText") -> None:
        body.append(Paragraph(escape(value), styles[style]))
        body.append(Spacer(1, 8))

    line("RoundZero AI — Interview Coaching Report", "Title")
    line("Practice feedback only. Scores are coaching estimates, not hiring decisions.")
    line(f"Overall score: {report.overall_score:.1f}/100 ({report.sample_count} assessed answers)" if report.overall_score is not None else "Overall score: insufficient evidence")
    line(report.summary)
    for item in report.questions:
        line(f"Question {item.sequence}: {item.question}", "Heading2")
        line(f"Coaching score: {item.score:.1f}/100" if item.score is not None else "Coaching score: insufficient evidence")
        line(item.feedback)
        if item.evidence_quotes:
            line("Answer evidence: " + "; ".join(item.evidence_quotes))
        if item.strengths:
            line("Strengths: " + "; ".join(item.strengths))
        if item.missing_concepts:
            line("Study next: " + "; ".join(item.missing_concepts))
        line("Suggested answer: " + item.suggested_answer)
        if item.uncertainty:
            line("Evidence limit: " + item.uncertainty)
        for source in item.sources:
            line(f"Source: {source.title} — {source.url}")
    document.build(body)
    return output.getvalue()
