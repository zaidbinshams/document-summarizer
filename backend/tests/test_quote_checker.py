import pytest

from services.quote_checker import quote_is_on_page


@pytest.mark.parametrize(
    "quote, page",
    [
        ("within thirty days", "A refund is possible within thirty days."),
        ("within thirty days", "possible within\n  thirty   days of"),
        ("international agreement", "an inter-\nnational agreement"),
        ("a well-known author", "a wellknown author"),
        ("a well known author", "a well-known author"),
        ("cooperation is needed", "co\u00adoperation is needed"),
        ("the final office file", "the \ufb01nal o\ufb03ce \ufb01le"),
        ("it's \"very\" good", "it\u2019s \u201cvery\u201d good"),
        ("5 days after delivery", "Pay 5 days after delivery."),
        ("costs $1,500.00 (net)", "It costs $1,500.00 (net)."),
        ("退款必须在三十天内申请", "所有退款必须在三十天\n内申请并附上收据"),
    ],
)
def test_real_quotes_are_accepted(quote, page):
    assert quote_is_on_page(quote, page)


@pytest.mark.parametrize(
    "quote, page",
    [
        ("within sixty days", "A refund is possible within thirty days."),
        ("5 days after delivery", "Pay 15 days after delivery."),
        ("5 days after delivery", "Pay 1.5 days after delivery."),
        ("5 percent growth", "We saw -5 percent growth."),
        ("5 percent growth", "We saw \u22125 percent growth."),
        ("we pay up to 100", "we pay up to 1000 euros"),
        ("we pay up to 100", "we pay up to 100,000 euros"),
        ("able to pay on time", "They were unable to pay on time."),
        ("The refund ... thirty days", "The refund is possible for thirty days"),
        ("the", "the page contains the word"),
        ("word " * 200, "word " * 300),
        ("", "Any text"),
        ("   ", "Any text"),
        ("within thirty days", ""),
    ],
)
def test_wrong_quotes_are_refused(quote, page):
    assert not quote_is_on_page(quote, page)


def test_a_long_page_that_almost_matches_is_checked_quickly():
    # A badly built pattern could take minutes here. pytest would hang.
    assert not quote_is_on_page("a" * 499 + "b", "a - " * 5000)
