"""Full rulebook PDFs (often 50-300 MB, 300+ pages) must fit in the lore library."""

from __future__ import annotations

from fastapi.testclient import TestClient

from dndllm26.core.settings import Settings
from dndllm26.main import create_app


def test_default_limits_fit_a_full_rulebook(tmp_path) -> None:
    settings = Settings(app_root=tmp_path)
    assert settings.max_upload_bytes == 512 * 1024 * 1024
    assert settings.max_pdf_pages == 2_000
    assert settings.max_pdf_characters == 12_000_000
    assert settings.max_lore_chunks == 8_000
    assert settings.pdf_parse_timeout_seconds == 600
    assert settings.upload_seconds == 300


def test_too_big_pdf_says_the_limit_in_plain_words(settings) -> None:
    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/lore/upload",
            content=b"small",
            headers={
                "Content-Type": "multipart/form-data; boundary=x",
                "Content-Length": str(settings.max_upload_request_bytes + 1),
            },
        )
    assert response.status_code == 413
    limit_mb = settings.max_upload_bytes // (1024 * 1024)
    assert response.json()["message"] == f"That PDF is bigger than the {limit_mb} MB limit."
