from app.services.analysis.persona import calm_card


def test_exclamation_marks_are_removed_from_every_field():
    card = calm_card({"voice": "Playful and curious!!", "facts": ["You watch a lot!", "Plain fact."],
                      "catchphrase": "Byte-sized wisdom, every time!"})
    assert card["catchphrase"] == "Byte-sized wisdom, every time"
    assert card["voice"] == "Playful and curious."
    assert card["facts"] == ["You watch a lot.", "Plain fact."]
    assert "!" not in str(card)
