"""Fixed label sets for tagging."""
from __future__ import annotations

CATEGORIES: dict[str, str] = {
    "music": "music",
    "gaming": "gaming",
    "programming": "programming and software",
    "science_education": "science and education",
    "news_politics": "news and politics",
    "comedy_entertainment": "comedy and entertainment",
    "sports": "sports",
    "fitness_health": "fitness and health",
    "food_cooking": "food and cooking",
    "self_help_mental_health": "self-help and mental health",
    "finance_business": "finance and business",
    "film_tv": "film and TV",
    "vlog_lifestyle": "vlogs and lifestyle",
    "travel": "travel",
    "beauty_fashion": "beauty and fashion",
    "kids_animation": "kids and animation",
    "asmr_ambient_sleep": "ASMR, ambient and sleep",
    "other": "other",
}

MOODS: dict[str, str] = {
    "uplifting": "uplifting",
    "calm": "calm",
    "informative": "informative",
    "funny": "funny",
    "intense": "intense",
    "dark": "dark",
    "anxious": "anxious",
    "outrage": "outrage",
    "nostalgic": "nostalgic",
    "neutral": "neutral",
}

SENSITIVE_CATEGORIES = frozenset({"self_help_mental_health", "news_politics"})

PROTOTYPES: dict[str, str] = {
    # categories
    "music": "music videos, songs, albums and live concerts",
    "gaming": "videos about video games and gaming",
    "programming": "programming, coding tutorials and software engineering",
    "science_education": "science explainers, education and documentaries",
    "news_politics": "news, politics, elections and heated public debate",
    "comedy_entertainment": "comedy, funny clips, pranks and entertainment",
    "sports": "sports matches, athletes and highlights",
    "fitness_health": "fitness, workouts, yoga and healthy living",
    "food_cooking": "cooking, recipes and food",
    "self_help_mental_health": "self-help, mental health, anxiety and personal growth",
    "finance_business": "personal finance, investing, business and economics",
    "film_tv": "movies, TV shows, trailers and film analysis",
    "vlog_lifestyle": "daily vlogs and lifestyle videos",
    "travel": "travel guides and trips around the world",
    "beauty_fashion": "beauty, makeup and fashion",
    "kids_animation": "kids shows, cartoons and animation",
    "asmr_ambient_sleep": "ASMR, ambient sounds, white noise and sleep",
    "other": "miscellaneous videos",
    # moods
    "uplifting": "uplifting, cheerful and motivating videos",
    "calm": "calm, relaxing and soothing videos",
    "informative": "informative, instructive and explanatory videos",
    "funny": "funny and humorous videos",
    "intense": "intense, high-energy and competitive videos",
    "dark": "dark, eerie and mysterious videos",
    "anxious": "worried, stressful and anxious videos",
    "outrage": "angry, outrageous and controversial videos",
    "nostalgic": "nostalgic videos about the past",
    "neutral": "neutral everyday videos",
}

CATEGORY_SYNONYMS: dict[str, list[str]] = {
    "programming": ["coding", "programming", "code", "coder", "tech", "developer", "software"],
    "gaming": ["game", "games", "gaming", "gamer"],
    "fitness_health": ["workout", "workouts", "fitness", "gym", "exercise", "yoga", "running"],
    "food_cooking": ["cooking", "recipe", "recipes", "meal", "meals"],
    "music": ["music", "song", "songs", "playlist"],
    "finance_business": ["money", "investing", "invest", "finance", "stocks", "crypto"],
    "self_help_mental_health": ["self-help", "motivation", "productivity", "anxiety", "stress"],
    "news_politics": ["news", "politics", "election"],
    "comedy_entertainment": ["funny", "comedy", "memes"],
    "science_education": ["science", "documentary", "documentaries"],
    "film_tv": ["movie", "movies", "film", "films", "series"],
}
