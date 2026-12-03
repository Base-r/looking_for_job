"""Особенности новых каналов: узбекский Ташкент, хвосты постов, контакты (синтетика)."""

from __future__ import annotations

from snpr.apply_link import choose
from snpr.channel_rules import TASHKENT
from snpr.fraud import suspicious
from snpr.telegram_jobs import set_apply, to_vacancy

WARN = "\u26a0\ufe0f Работодатель не просит денег, данных карты, паспорта или SMS-кодов. Просят — это мошенники."
POST = ("Product Owner\nРомашка Банк · Toshkent · Офис\nРазвитие платежных решений\n• Стек: some.data\n"
        f"Контакт: @hr_anna\n{WARN}\n🔔 Переходи в бот\n@itjobsu — свежие IT-вакансии")
SITE = ("https://it-jobs.uz/ru/jobs/product-owner-1", "Product Owner")


def _v(channel, text):
    return to_vacancy(channel, "1", text, "2026-12-03T10:00:00+00:00")


def test_uzbek_tashkent_and_remote() -> None:
    for city in ("Ташкент", "Tashkent", "Toshkent", "To\u015fkent", "Тошкент", "Taskent"):
        assert TASHKENT.search(city), city
    assert _v("jobmakon", "Junior Project Manager\nManzil: To\u015fkent")["area"]["id"] == "2759"
    assert _v("jobmakon", "Junior Project Manager\nIsh turi: Masofaviy")["work_format"] == [{"id": "REMOTE"}]


def test_itjobsu_post() -> None:
    v = _v("itjobsu", POST)
    assert v["employer"]["name"] == "Ромашка Банк" and v["area"]["id"] == "2759" and v["work_format"] == []
    assert suspicious(v["description"]) == [] and "Переходи в бот" not in v["description"]
    set_apply(v, [SITE, ("http://some.data/", "some.data"), ("https://t.me/hr_anna", "@hr_anna")])
    assert v["apply"]["url"] == "https://t.me/hr_anna"
    assert _v("itjobsu", "Analyst\nToshkent · Ofis\nтекст")["employer"]["name"] == "@itjobsu"


def test_warning_is_kept_in_other_channels() -> None:
    assert suspicious(_v("other", POST)["description"])
    scam = POST.replace("Развитие платежных решений", "Пришлите скан паспорта")
    assert suspicious(_v("itjobsu", scam)["description"])


def test_site_with_login_is_the_last_choice() -> None:
    assert choose([SITE, ("https://lnkd.in/x1", "lnkd.in/x1")], "PO\nОтклик: lnkd.in/x1", "PO")["url"] == "https://lnkd.in/x1"
    assert choose([SITE], "PO\nКонтакт: hr@bank.example", "PO")["kind"] == "email"
    assert choose([SITE], "PO", "PO")["url"] == SITE[0]


def test_neighbour_channel_links_are_not_remote_work() -> None:
    text = ("Стажёр-аналитик\nМосква, офис\nОписание\n———\n🖤 Разместить вакансию\n💙 Удалёнка\n🙂 Создать резюме →")
    v = _v("juniors_rabota_jobs", text)
    assert v["work_format"] == [] and "Удалёнка" not in v["description"]
    set_apply(v, [("https://site.example/jobs/1", "Стажёр-аналитик"), ("https://site.example/b2b", "Разместить вакансию"),
                  ("https://site.example/promo", "Узнать подробнее")])
    assert v["apply"]["url"] == "https://site.example/jobs/1"
    assert "условия" in _v("other", "PM\nтекст\n———\nусловия")["description"]  # обычный разделитель
