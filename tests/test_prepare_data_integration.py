"""End-to-end integration tests for ml/scripts/prepare_data.py and source discovery."""

import json
from types import SimpleNamespace

import pandas as pd

from ml.scripts.data_schema import COLUMNS, validate_schema
from ml.scripts.prepare_data import prepare_splits
from ml.scripts.sources import discover_sources


def _make_sample_source_df() -> pd.DataFrame:
    rows = []
    # 20 ham messages across distinct groups + 2 duplicates
    for i in range(20):
        rows.append(
            {
                "id": f"toy_ham_{i:03d}",
                "text": f"Hola amigo &amp; familia, nos vemos el dia {i} en casa",
                "label": "ham",
                "category": "general",
                "source": "toy_source",
                "origin": "synthetic",
                "country": "ES",
                "group_key": f"grp_ham_{i}",
                "split": "train",
            }
        )
    # Exact duplicate and quasi-duplicate
    rows.append(
        {
            "id": "toy_ham_dup",
            "text": "Hola amigo &amp; familia, nos vemos el dia 0 en casa",
            "label": "ham",
            "category": "general",
            "source": "toy_source",
            "origin": "synthetic",
            "country": "ES",
            "group_key": "",
            "split": "train",
        }
    )
    rows.append(
        {
            "id": "toy_ham_qdup",
            "text": "hola amigo & familia nos vemos el día 0 en casa!",
            "label": "ham",
            "category": "general",
            "source": "toy_source",
            "origin": "synthetic",
            "country": "ES",
            "group_key": "",
            "split": "train",
        }
    )
    # 10 spam messages with IMC25 markers, grouped in 5 pairs (shared group_key per pair)
    for i in range(10):
        pair_idx = i // 2
        rows.append(
            {
                "id": f"toy_spam_{i:03d}",
                "text": f"Urgente <NAMED_ENTITY>: verifica tu cuenta {i} en <URL> o llama <PHONE_NUMBER> antes de <DATE_TIME>",
                "label": "spam",
                "category": "phishing",
                "source": "toy_source",
                "origin": "synthetic",
                "country": "ES",
                "group_key": f"grp_spam_pair_{pair_idx}",
                "split": "train",
            }
        )
    return pd.DataFrame(rows)[COLUMNS]


def test_discover_sources_loads_modules_from_directory(tmp_path):
    src_dir = tmp_path / "sources"
    src_dir.mkdir()
    (src_dir / "__init__.py").write_text("", encoding="utf-8")
    (src_dir / "_helper.py").write_text(
        "NAME = 'ignored'\ndef load(): pass\n", encoding="utf-8"
    )
    (src_dir / "alpha.py").write_text(
        "NAME = 'alpha'\ndef load(): return None\n", encoding="utf-8"
    )
    (src_dir / "incomplete.py").write_text("NAME = 'no_loader'\n", encoding="utf-8")

    modules = discover_sources(sources_dir=src_dir)
    assert [m.NAME for m in modules] == ["alpha"]


def test_prepare_splits_end_to_end_in_temp_dir(tmp_path):
    processed_dir = tmp_path / "processed"
    config_path = tmp_path / "sources.json"
    manifest_path = tmp_path / "MANIFEST.md"

    config_path.write_text(
        json.dumps(
            {
                "sources": {
                    "toy_source": {
                        "name": "toy_source",
                        "license": "MIT-Test",
                        "max_rows": None,
                        "enabled": True,
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    fake_source = SimpleNamespace(NAME="toy_source", load=_make_sample_source_df)

    train_df, test_df = prepare_splits(
        processed_dir=processed_dir,
        sources_config_path=config_path,
        manifest_path=manifest_path,
        challenge_dir=None,
        sources=[fake_source],
        random_state=42,
        n_splits=5,
    )

    # 32 raw rows -> 2 duplicates removed -> 30 unique rows
    assert len(train_df) + len(test_df) == 30
    test_ratio = len(test_df) / 30
    assert 0.15 <= test_ratio <= 0.25

    validate_schema(train_df, allowed_splits=["train"])
    validate_schema(test_df, allowed_splits=["test"])

    # Zero leakage by text and group_key
    assert set(train_df["text"]).isdisjoint(set(test_df["text"]))
    assert set(train_df["group_key"]).isdisjoint(set(test_df["group_key"]))

    # IMC25 markers normalized and HTML entities decoded
    all_texts = " ".join(pd.concat([train_df, test_df])["text"])
    assert "TOKEN_URL" in all_texts
    assert "TOKEN_TEL" in all_texts
    assert "TOKEN_NUM" in all_texts
    assert "<NAMED_ENTITY>" not in all_texts
    assert "&amp;" not in all_texts

    # Manifest generated with matching counts and license
    manifest = manifest_path.read_text(encoding="utf-8")
    assert "toy_source" in manifest
    assert "MIT-Test" in manifest
    assert str(len(train_df)) in manifest
    assert str(len(test_df)) in manifest

    # Deterministic on second run
    train_df_2, test_df_2 = prepare_splits(
        processed_dir=processed_dir,
        sources_config_path=config_path,
        manifest_path=manifest_path,
        challenge_dir=None,
        sources=[fake_source],
        random_state=42,
        n_splits=5,
    )
    pd.testing.assert_frame_equal(train_df, train_df_2)
    pd.testing.assert_frame_equal(test_df, test_df_2)
