#!/usr/bin/env python3
"""Integration tests for reproducible source downloading against a local HTTP server (HU-14)."""

from __future__ import annotations

import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ml.scripts.download_sources import compute_sha256, download_all_sources


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


@pytest.fixture()
def local_source_server(tmp_path: Path):
    serve_dir = tmp_path / "server_files"
    serve_dir.mkdir()

    imc_csv = (
        "id,text,label,category,country\n"
        'imc_1,"BBVA alerta de seguridad https://bbva-test.net",spam,smishing_bank,ES\n'
        'imc_2,"Hola nos vemos manana a las 10",ham,personal,ES\n'
    )
    tanaos_csv = (
        "id,text,label,category,country\n"
        'tan_1,"Ganaste un premio reclama en https://premio-test.com",spam,scam_prize,LATAM\n'
        'tan_2,"Tu codigo de verificacion es 123456",ham,security_2fa,LATAM\n'
    )
    (serve_dir / "imc25_es.csv").write_text(imc_csv, encoding="utf-8")
    (serve_dir / "tanaos_es.csv").write_text(tanaos_csv, encoding="utf-8")

    handler = partial(_QuietHandler, directory=str(serve_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f"http://{host}:{port}", serve_dir
    finally:
        server.shutdown()
        server.server_close()


def _write_test_config(
    config_path: Path, imc_sha: str | None = None, min_rows: int = 2
) -> None:
    payload = {
        "version": "1.0",
        "random_state": 42,
        "sources": [
            {
                "name": "imc25",
                "adapter": "ml.scripts.sources.imc25",
                "origin": "real",
                "license": "CC BY 4.0",
                "url": "https://example.invalid/imc25_es.csv",
                "raw_path": "ml/data/raw/imc25/imc25_es.csv",
                "max_rows": 1500,
                "min_rows": min_rows,
                "sha256": imc_sha,
            },
            {
                "name": "tanaos",
                "adapter": "ml.scripts.sources.tanaos",
                "origin": "synthetic",
                "license": "MIT",
                "url": "https://example.invalid/tanaos_es.csv",
                "raw_path": "ml/data/raw/tanaos/tanaos_es.csv",
                "max_rows": 1000,
                "min_rows": min_rows,
                "sha256": None,
            },
            {
                "name": "synthetic_bo",
                "adapter": "ml.scripts.sources.synthetic_bo",
                "origin": "synthetic",
                "license": "MIT",
                "url": None,
                "raw_path": "ml/data/raw/synthetic_bo/synthetic_bo.csv",
                "max_rows": 800,
                "min_rows": 10,
                "sha256": None,
            },
        ],
    }
    config_path.write_text(json.dumps(payload), encoding="utf-8")


def test_download_sources_reproducible_against_local_http_server(
    tmp_path: Path, local_source_server
):
    base_url, serve_dir = local_source_server
    expected_imc_sha = compute_sha256(serve_dir / "imc25_es.csv")

    config_path = tmp_path / "sources.json"
    _write_test_config(config_path, imc_sha=expected_imc_sha, min_rows=2)

    run1_dir = tmp_path / "clean_run_1"
    run2_dir = tmp_path / "clean_run_2"

    res1 = download_all_sources(
        config_path=config_path, output_root=run1_dir, base_url=base_url
    )
    res2 = download_all_sources(
        config_path=config_path, output_root=run2_dir, base_url=base_url
    )

    assert set(res1.keys()) == {"imc25", "tanaos"}
    assert res1["imc25"]["rows"] == 2
    assert res1["tanaos"]["rows"] == 2
    assert res1["imc25"]["sha256"] == res2["imc25"]["sha256"] == expected_imc_sha
    assert res1["tanaos"]["sha256"] == res2["tanaos"]["sha256"]


def test_download_sources_fails_on_row_count_or_checksum_mismatch(
    tmp_path: Path, local_source_server
):
    base_url, _ = local_source_server

    bad_count_cfg = tmp_path / "bad_count.json"
    _write_test_config(bad_count_cfg, imc_sha=None, min_rows=99)
    with pytest.raises(ValueError, match="Row count check failed"):
        download_all_sources(
            config_path=bad_count_cfg,
            output_root=tmp_path / "out_bad_count",
            base_url=base_url,
        )

    bad_sha_cfg = tmp_path / "bad_sha.json"
    _write_test_config(bad_sha_cfg, imc_sha="0" * 64, min_rows=2)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        download_all_sources(
            config_path=bad_sha_cfg,
            output_root=tmp_path / "out_bad_sha",
            base_url=base_url,
        )
