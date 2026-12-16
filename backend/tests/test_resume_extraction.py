import pymupdf
import pytest
from fastapi import HTTPException

from app.api.resumes import extract_pdf


def test_extracts_skills_from_text_pdf() -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Python and SQL project experience building a web application")
    pdf = document.tobytes()
    document.close()

    skills, projects, experience = extract_pdf(pdf)

    assert skills == ["python", "sql"]
    assert projects
    assert experience


def test_rejects_scanned_pdf_without_selectable_text() -> None:
    document = pymupdf.open()
    document.new_page()
    pdf = document.tobytes()
    document.close()

    with pytest.raises(HTTPException) as error:
        extract_pdf(pdf)

    assert error.value.status_code == 422
