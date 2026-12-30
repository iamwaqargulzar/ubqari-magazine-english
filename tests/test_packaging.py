from pathlib import Path


def test_env_example_and_dockerfile_match_spec():
    root = Path(__file__).resolve().parent.parent
    env_text = (root / ".env.example").read_text(encoding="utf-8")
    for key in [
        "PORT=",
        "AI_PROVIDER=",
        "GEMINI_API_KEY=",
        "OPENAI_API_KEY=",
        "OPENAI_BASE_URL=",
        "AI_MODEL=",
        "CHAT_RATE_LIMIT_PER_MIN=",
        "SITE_TITLE=",
    ]:
        assert key in env_text, f"Missing {key} in .env.example"

    df_text = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "python:3.12-slim" in df_text
    assert "/health" in df_text
    assert "uvicorn app.main:app" in df_text

    di_text = (root / ".dockerignore").read_text(encoding="utf-8")
    assert ".venv" in di_text
    assert "issues/*/extracted" in di_text
