import pytest

from app.services.chat.rewrite import is_follow_up

HISTORY = [{"role": "user", "text": "Do I watch workout videos?"},
           {"role": "assistant", "text": "Yes."}]


@pytest.mark.parametrize("message,expected", [
    ("and what about yoga?", True),
    ("why?", True),
    ("which one do I watch at night?", True),
    ("what about the second one", True),
    ("Do you think they are all the same kind of thing?", False),
    ("How many coding videos did I watch in November last year?", False),
    ("what is the most popular one among those", False),
    ("Tell me more about that", True),
    ("Which channels do I watch the most when I am working late at night?", False),
])
def test_is_follow_up_cases(message, expected):
    assert is_follow_up(message, HISTORY) is expected


def test_no_follow_up_without_earlier_user_turn():
    assert is_follow_up("and what about yoga?", []) is False
    assert is_follow_up("why?", [{"role": "assistant", "text": "Hi"}]) is False
