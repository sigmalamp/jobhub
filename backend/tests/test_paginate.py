from app.store import paginate


def test_paginate_slice():
    items = list(range(25))
    page_items, total, pages = paginate(items, page=2, page_size=20)
    assert total == 25
    assert pages == 2
    assert page_items == list(range(20, 25))


def test_paginate_empty():
    page_items, total, pages = paginate([], page=1, page_size=20)
    assert page_items == []
    assert total == 0
    assert pages == 0
