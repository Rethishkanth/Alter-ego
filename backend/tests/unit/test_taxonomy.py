from app.taxonomy import CATEGORIES, MOODS, PROTOTYPES, SENSITIVE_CATEGORIES


def test_category_and_mood_sets_exact():
    assert list(CATEGORIES) == ["music", "gaming", "programming", "science_education", "news_politics",
                                "comedy_entertainment", "sports", "fitness_health", "food_cooking",
                                "self_help_mental_health", "finance_business", "film_tv",
                                "vlog_lifestyle", "travel", "beauty_fashion", "kids_animation",
                                "asmr_ambient_sleep", "other"]
    assert set(MOODS) == {"uplifting", "calm", "informative", "funny", "intense", "dark", "anxious",
                          "outrage", "nostalgic", "neutral"}
    assert set(PROTOTYPES) == set(CATEGORIES) | set(MOODS)
    assert CATEGORIES["programming"] == "programming and software"


def test_sensitive_subset():
    assert SENSITIVE_CATEGORIES <= set(CATEGORIES)
    assert SENSITIVE_CATEGORIES == {"self_help_mental_health", "news_politics"}
