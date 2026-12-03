"""Незаполненные настройки видны до поиска."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from snpr.setup_check import problems, sources_state


def _config(tmp_path: Path, **search: Any) -> dict[str, Any]:
    return {"search": search, "files": {
        "profile": str(tmp_path / "profile.md"), "letter_style": str(tmp_path / "letter_style.md"),
    }}


def test_empty_setup_lists_everything(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("SNE_AI_API_KEY", raising=False)
    text = "\n".join(problems(_config(tmp_path)))
    for part in ("queries", "profile.md", "letter_style.md", "SNE_AI_API_KEY"):
        assert part in text


def test_template_is_not_a_profile(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SNE_AI_API_KEY", "sk-test")
    (tmp_path / "letter_style.md").write_text("На вы", encoding="utf-8")
    (tmp_path / "profile.md").write_text("Имя: ЗАПОЛНИТЕ", encoding="utf-8")
    cfg = _config(tmp_path, queries=["дизайнер"])
    assert len(problems(cfg)) == 1 and "ЗАПОЛНИТЕ" in problems(cfg)[0]
    (tmp_path / "profile.md").write_text("Имя: Анна", encoding="utf-8")
    assert problems(cfg) == []


def test_sources_state(monkeypatch) -> None:
    monkeypatch.delenv("SJ_KEY", raising=False)
    cfg = {"search": {"sources": {"telegram": True, "telegram_channels": ["c"], "superjob": True, "superjob_queries": ["x"]}}}
    state = {name: (ok, note) for name, ok, note in sources_state(cfg)}
    assert state["Telegram"] == (True, "")
    assert state["SuperJob"] == (False, "нет SJ_KEY в .env")
    assert state["GeekJob"] == (False, "выключен")


def test_example_settings_are_valid() -> None:
    import re

    from snpr.cli import _load_toml

    example = _load_toml(str(Path(__file__).parent.parent / "examples" / "config.local.toml"))
    title_must = re.compile(example["search"]["sources"]["title_must"], re.I)
    assert title_must.search("UX-дизайнер") and not title_must.search("Инженер Linux")
