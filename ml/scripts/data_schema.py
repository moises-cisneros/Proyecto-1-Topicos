"""Data contract of the training corpus. Every source adapter must return these columns."""

COLUMNS = ["id", "text", "label", "category", "source", "origin", "country", "group_key", "split"]

LABELS = ["ham", "spam"]
ORIGINS = ["real", "synthetic"]
SPLITS = ["train", "test", "challenge_dev", "challenge_final"]
