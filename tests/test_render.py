import datetime

from stasis.render import FeedDate, paginate, rfc822


def test_paginate_counts_pages_exactly():
    assert paginate(0, 10) == 1
    assert paginate(10, 10) == 1  # 0.1.x said 2, giving a dead "Next" link
    assert paginate(11, 10) == 2
    assert paginate(51, 10) == 6


def test_rfc822():
    assert rfc822(datetime.date(2026, 4, 14)) == "Tue, 14 Apr 2026 00:00:00 +0000"


def test_feed_date_prints_as_rfc822_but_is_still_a_date():
    d = FeedDate(2026, 4, 14)
    assert str(d) == "Tue, 14 Apr 2026 00:00:00 +0000"
    assert d.strftime("%Y") == "2026"
    assert d == datetime.date(2026, 4, 14)
