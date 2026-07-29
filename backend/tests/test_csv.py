from app.main import _vacancies_csv
from app.models import Category, SourceName, Vacancy, WorkFormat


def test_vacancies_csv_header_and_row():
    items = [
        Vacancy(
            id="hh:1",
            source=SourceName.HH,
            category=Category.IT,
            title='Python, "remote"',
            company="Acme",
            url="https://example.com/1",
            city="СПб",
            work_format=WorkFormat.REMOTE,
            salary="100–200",
        )
    ]
    text = _vacancies_csv(items).decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].startswith("id,source,category,title")
    assert "hh:1" in lines[1]
    assert 'Python, ""remote""' in lines[1] or '"Python, ""remote"""' in lines[1]
    assert "https://example.com/1" in lines[1]
