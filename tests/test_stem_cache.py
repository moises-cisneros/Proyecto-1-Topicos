"""Pruebas del cache de stemming usado en el camino critico de inferencia."""

from pipeline.nlp import tokenizer


class _CountingStemmer:
    def __init__(self) -> None:
        self.calls = 0

    def stem(self, token: str) -> str:
        self.calls += 1
        return token[:4]


def test_default_stemmer_results_are_cached_per_token(monkeypatch):
    counting = _CountingStemmer()
    monkeypatch.setattr(tokenizer, "_get_default_stemmer", lambda: counting)
    tokenizer._stem_with_default.cache_clear()

    first = tokenizer.stem_tokens(["premios", "premios", "gratis"])
    second = tokenizer.stem_tokens(["premios", "gratis"])

    assert first == ["prem", "prem", "grat"]
    assert second == ["prem", "grat"]
    assert counting.calls == 2  # una sola vez por token distinto
    tokenizer._stem_with_default.cache_clear()


def test_explicit_stemmer_is_never_cached():
    counting = _CountingStemmer()

    tokenizer.stem_tokens(["premios", "premios"], stemmer=counting)

    assert counting.calls == 2


def test_synthetic_tokens_are_preserved_with_default_stemmer():
    assert tokenizer.stem_tokens(["TOKEN_URL", "TOKEN_TEL"]) == [
        "TOKEN_URL",
        "TOKEN_TEL",
    ]
