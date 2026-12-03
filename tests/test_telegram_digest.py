"""Подборки вакансий в Telegram: один пост → отдельные вакансии (синтетика)."""

from __future__ import annotations

from types import SimpleNamespace

from snpr.apply_link import apply_of
from snpr.approve import vacancy_url
from snpr.cross_dedupe import drop_cross_duplicates
from snpr.telegram_api import message_to_vacancies
from snpr.telegram_digest import NO_DESCRIPTION, is_digest_id
from snpr.telegram_jobs import TelegramSource, parse_channel

SITE = "https://jobs.example.com"


def _page(body: str) -> str:
    return ('<div class="tgme_widget_message_wrap"><div data-post="chan/77">'
            f'<div class="tgme_widget_message_text js-message_text" dir="auto">{body}</div>'
            '<time datetime="2026-12-03T10:00:00+00:00"></time></div>')


def _a(path: str, label: str) -> str:
    return f'<a href="{SITE}{path}?utm_source=telegram&amp;amp;utm_medium=x">{label}</a>'


BODY = ("<b>Подборка Junior/Стажёр удалённо</b><br/><br/><b>Разработка:</b><br/>- "
        + _a("/js/1", "Frontend-разработчик в Ромашка") + "<br/><br/><b>Стажёр:</b><br/>- "
        + _a("/pm/2", "Специалист в IT-отдел в Вектор") + "<br/>- "
        + _a("/pm/3", "Project Manager (IT)")
        + ' в Орион<br/><br/><a href="https://t.me/+invite">Вакансии</a> │ <a href="https://t.me/+ads">Реклама</a>')


def test_digest_becomes_separate_vacancies() -> None:
    items = parse_channel(_page(BODY))
    assert [(v["name"], v["employer"]["name"]) for v in items] == [
        ("Frontend-разработчик", "Ромашка"), ("Специалист в IT-отдел", "Вектор"), ("Project Manager (IT)", "Орион")]
    pm = items[2]
    assert pm["id"] == "tg:jobs.example.com/pm/3" and is_digest_id(pm["id"])
    assert pm["work_format"] == [{"id": "REMOTE"}] and pm["experience"] == {"id": "noExperience"}
    assert apply_of(pm) == {"url": f"{SITE}/pm/3", "kind": "link", "label": "jobs.example.com"}
    assert pm["alternate_url"] == "https://t.me/chan/77" and NO_DESCRIPTION in pm["description"]
    assert "Ромашка" not in pm["description"]


def test_digest_without_format_is_skipped() -> None:
    assert parse_channel(_page(BODY.replace("удалённо", "в офис / Москва"))) == []


def test_digest_through_api() -> None:
    labels = ["Project Manager в Орион", "Аналитик в Вектор"]
    text = "Подборка удалённых вакансий\n\nАналитика:\n- " + "\n- ".join(labels) + "\n\n" + "Ещё вакансии в канале. " * 8
    entities = [(SimpleNamespace(url=f"{SITE}/{n}"), label) for n, label in enumerate(labels)]
    msg = SimpleNamespace(id=5, message=text, date=None, entities=[e for e, _ in entities],
                          get_entities_text=lambda: entities)
    assert [v["id"] for v in message_to_vacancies("chan", msg)] == ["tg:jobs.example.com/0", "tg:jobs.example.com/1"]


def test_digest_id_without_saved_post() -> None:
    old = {"id": "tg:jobs.example.com/pm/3", "name": "PM", "employer": {"name": "Орион"}}
    assert vacancy_url(old["id"]) == f"{SITE}/pm/3" and vacancy_url("tg:chan/77") == "https://t.me/chan/77"
    assert "Орион" in TelegramSource(session=object()).description(old)  # в сеть не ходит


def test_full_post_wins_over_digest_copy() -> None:
    [copy] = [v for v in parse_channel(_page(BODY)) if v["name"].startswith("Project")]
    full = {"id": "sj:1", "name": copy["name"], "employer": copy["employer"], "description": "полный текст"}
    items = sorted([copy, full], key=lambda v: bool(v.get("digest")))
    assert [v["id"] for v in drop_cross_duplicates(items)[0]] == ["sj:1"]


JOB = ('<title>PM удалённо — вакансия</title><script type="application/ld+json">{"@type": "JobPosting", '
       '"description": "<p>Вести проекты</p><p>Опыт от года</p>", '
       '"jobLocation": {"address": {"addressLocality": "Ташкент"}}}</script>')


class _Resp:
    def __init__(self, body=JOB, status=200, ctype="text/html; charset=utf-8"):
        self.body, self.status_code, self.headers = body.encode(), status, {"content-type": ctype}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None

    def iter_content(self, size):
        yield self.body


def _reader(resp):
    from snpr.site_reader import SiteReader

    calls = []

    def get(url, **kw):
        calls.append((url, kw))
        return resp

    return SiteReader(["youngjunior.ru"], pause=0, get=get), calls


def test_only_allowed_vacancy_pages_are_opened() -> None:
    from snpr.site_reader import allowed

    ok = ["youngjunior.ru"]
    assert allowed("https://youngjunior.ru/project/jobs/1", ok)
    for url in (
        "http://youngjunior.ru/project/jobs/1", "https://evil.example/project/jobs/1",
        "https://youngjunior.ru.evil.example/project/jobs/1", "https://youngjunior.ru@evil.example/project/jobs/1",
        "https://youngjunior.ru:8080/project/jobs/1", "https://youngjunior.ru/api/jobs/1/apply",
        "https://youngjunior.ru/profile", "https://youngjunior.ru/project/jobs/1/../../../profile",
        "https://127.0.0.1/project/jobs/1", "file:///c:/x",
    ):
        assert not allowed(url, ok), url
    assert not allowed("https://youngjunior.ru/project/jobs/1", [])
    assert not allowed("https://evil.example/a/jobs/1", ["evil.example"])  # нет в SITES


def test_reader_fills_description_and_stops_on_failures() -> None:
    from snpr.site_reader import complete

    def item(n):
        return {"id": f"tg:youngjunior.ru/project/jobs/{n}", "name": "PM", "employer": {"name": "Орион"},
                "digest": "Подборка", "work_format": [], "area": {"id": "", "name": ""},
                "apply": {"url": f"https://youngjunior.ru/project/jobs/{n}", "kind": "link", "label": ""}}

    reader, calls = _reader(_Resp())
    [v] = complete([item(1)], reader)
    assert "Вести проекты" in v["description"] and NO_DESCRIPTION not in v["description"]
    assert v["work_format"] == [{"id": "REMOTE"}] and v["area"]["id"] == "2759"
    assert calls[0][1]["allow_redirects"] is False and "cookies" not in calls[0][1]

    for bad in (_Resp(status=302), _Resp(ctype="application/pdf")):
        reader, calls = _reader(bad)
        assert complete([item(n) for n in range(5)], reader) == [] and len(calls) == 2
