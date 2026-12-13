import pytest

from app.services.chat.retrieval import clean_query


@pytest.mark.parametrize("text,expected", [
    ("Do I watch workout videos?", "workout"),
    ("did I ever watch yoga", "yoga"),
    ("What games do I watch?", "games"),
    ("Tell me about knitting", "knitting"),
    ("What car do I drive?", "car drive"),
    ("Do I watch cooking shows about Italian pasta?", "cooking shows Italian pasta"),
])
def test_clean_query(text, expected):
    assert clean_query(text) == expected


def test_empty_result_returns_original():
    assert clean_query("Do I watch videos?") == "Do I watch videos?"
    assert clean_query("my videos") == "my videos"
