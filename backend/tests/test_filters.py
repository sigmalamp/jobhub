from app.filters import (
    SearchQuery,
    matches_it_role,
    matches_location_rules,
    passes_it_level,
    passes_it_title,
)
from app.models import Category, SourceName, Vacancy, WorkFormat


def _vac(**kw) -> Vacancy:
    base = dict(
        id="t:1",
        source=SourceName.HH,
        category=Category.IT,
        title="Python разработчик",
        url="https://example.com",
        work_format=WorkFormat.UNKNOWN,
    )
    base.update(kw)
    return Vacancy(**base)


def test_it_spb_office_ok():
    q = SearchQuery("Python разработчик", Category.IT, remote_only_outside_spb=True)
    v = _vac(city="Санкт-Петербург", work_format=WorkFormat.OFFICE)
    assert matches_location_rules(v, q)


def test_it_moscow_office_rejected():
    q = SearchQuery("Python разработчик", Category.IT, remote_only_outside_spb=True)
    v = _vac(city="Москва", work_format=WorkFormat.OFFICE)
    assert not matches_location_rules(v, q)


def test_it_moscow_remote_ok():
    q = SearchQuery("Python разработчик", Category.IT, remote_only_outside_spb=True)
    v = _vac(city="Москва", work_format=WorkFormat.REMOTE)
    assert matches_location_rules(v, q)


def test_other_remote_only():
    q = SearchQuery("frontend разработчик", Category.OTHER, remote_only=True)
    assert matches_location_rules(
        _vac(category=Category.OTHER, city="Москва", work_format=WorkFormat.REMOTE), q
    )
    assert not matches_location_rules(
        _vac(category=Category.OTHER, city="Москва", work_format=WorkFormat.OFFICE), q
    )


def test_drops_senior():
    assert not passes_it_level("Senior Python Developer", None)
    assert passes_it_level("Python разработчик", "Junior")


def test_it_role_python_only():
    q = SearchQuery("Python разработчик", Category.IT, remote_only_outside_spb=True)
    assert matches_it_role("Python разработчик", q)
    assert matches_it_role("Backend Python/Django", q)
    assert not matches_it_role("Frontend-разработчик React", q)
    assert not matches_it_role("Java developer", q)
    assert passes_it_title("Middle Python Developer", q)


def test_it_role_java_not_javascript():
    q = SearchQuery("Java разработчик", Category.IT, remote_only_outside_spb=True)
    assert matches_it_role("Java-разработчик", q)
    assert not matches_it_role("JavaScript разработчик", q)


def test_it_role_go_devops():
    assert matches_it_role(
        "Golang Developer",
        SearchQuery("Go разработчик", Category.IT, remote_only_outside_spb=True),
    )
    assert matches_it_role(
        "DevOps инженер",
        SearchQuery("DevOps инженер", Category.IT, remote_only_outside_spb=True),
    )
