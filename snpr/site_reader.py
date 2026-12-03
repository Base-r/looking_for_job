"""Чтение страниц вакансий по ссылкам из подборок — только с разрешённых сайтов.

Ссылку в пост может вставить кто угодно, поэтому бот открывает не любые
адреса, а только страницы вакансий сайтов из SITES, включённых в
[search.sources].follow_sites. Правила:

- только https, точное имя сайта и точный вид адреса вакансии;
- без входа в аккаунт и cookies; ничего не отправляет и не нажимает;
- перенаправления на другие адреса не выполняет;
- берёт только текст (HTML до 2 МБ), файлы не скачивает;
- не больше MAX_PAGES страниц за поиск, с паузой; после двух сбоев подряд
  останавливается (сайт лежит или просит не ходить).

Новый сайт добавляется сюда после проверки его robots.txt.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Iterable
from urllib.parse import urlsplit

from .channel_rules import TASHKENT
from .home_city import HomeCities

# сайт → вид адреса вакансии. youngjunior.ru: robots.txt разрешает страницы
# вакансий (закрыты /api/, /admin/, /profile), проверено 03.12.2026
SITES = {"youngjunior.ru": re.compile(r"/[a-z0-9-]+/jobs/\d+")}
MAX_PAGES = 30
MAX_BYTES = 2_000_000
MAX_FAILURES = 2
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) hh-sniper"
_LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)


def allowed(url: str, sites: Iterable[str]) -> bool:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    host = parts.hostname or ""
    return (
        parts.scheme == "https" and port is None and "@" not in parts.netloc
        and host in set(sites) and host in SITES and bool(SITES[host].fullmatch(parts.path))
    )


def parse_job(page: str) -> dict[str, Any] | None:
    """Данные вакансии из разметки JobPosting: текст, удалёнка, город."""
    from .telegram_jobs import post_text

    for raw in _LD.findall(page):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for job in data if isinstance(data, list) else [data]:
            if not isinstance(job, dict) or job.get("@type") != "JobPosting":
                continue
            text = post_text(re.sub(r"</(?:p|li|ul|ol|div|h\d)>", "\n", str(job.get("description") or "")))
            if not text:
                return None
            places = job.get("jobLocation") or []
            address = [
                (p.get("address") or {}) for p in (places if isinstance(places, list) else [places])
                if isinstance(p, dict)
            ]
            city = ", ".join(str(a["addressLocality"]) for a in address if isinstance(a, dict) and a.get("addressLocality"))
            title = re.search(r"<title>(.*?)</title>", page, re.S)
            remote = job.get("jobLocationType") == "TELECOMMUTE" or bool(
                title and re.search(r"удал[её]нн?о", title.group(1), re.I)
            )
            return {"text": text, "remote": remote, "city": city}
    return None


class SiteReader:
    def __init__(self, sites: Iterable[str] = (), pause: float = 3.0, get: Any = None):
        self.sites = [s for s in sites if s in SITES]
        self.pause = pause
        self._get = get
        self.pages = self.failures = 0

    def read(self, url: str) -> dict[str, Any] | None:
        """Вакансия со страницы или None (сайт не разрешён, лимит, сбой)."""
        if not allowed(url, self.sites) or self.pages >= MAX_PAGES or self.failures >= MAX_FAILURES:
            return None
        if self.pages:
            time.sleep(self.pause)
        self.pages += 1
        try:
            job = parse_job(self._fetch(url))
        except Exception as ex:  # noqa: BLE001 — сайт недоступен: вакансия остаётся без описания
            self.failures += 1
            print(f"[ссылки] {url}: {type(ex).__name__}: {str(ex)[:120]}")
            return None
        self.failures = 0
        return job

    def _fetch(self, url: str) -> str:
        get = self._get
        if get is None:
            import requests

            get = requests.get
        with get(url, headers={"User-Agent": USER_AGENT}, timeout=20, allow_redirects=False, stream=True) as resp:
            if resp.status_code != 200:
                raise RuntimeError(f"ответ {resp.status_code}")
            if "text/html" not in str(resp.headers.get("content-type") or ""):
                raise RuntimeError("не страница")
            body = b""
            for chunk in resp.iter_content(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    raise RuntimeError("страница слишком большая")
        return body.decode("utf-8", "replace")


def complete(
    items: list[dict[str, Any]], reader: SiteReader, cities: HomeCities | None = None
) -> list[dict[str, Any]]:
    """Вакансиям из подборок — описание с сайта. Где так и не ясно, что это
    удалёнка или ваш город, — мимо (просмотренной не помечается)."""
    out = []
    for vacancy in items:
        if vacancy.get("digest") and (job := reader.read(str((vacancy.get("apply") or {}).get("url") or ""))):
            if job["remote"]:
                vacancy["work_format"] = [{"id": "REMOTE"}]
            place = ", ".join(x for x in ("удалённо" if vacancy["work_format"] else "", job["city"]) if x)
            vacancy["digest"] = (f"Формат и город: {place}\n" if place else "") + job["text"]
            vacancy["digest_full"] = True
            if TASHKENT.search(job["city"]):
                vacancy["area"] = {"id": "2759", "name": "Ташкент"}
            elif cities and (city := cities.find(job["city"])):
                vacancy["area"] = city
            from .telegram_digest import digest_text

            vacancy["description"] = digest_text(vacancy)
        # ссылка на hh: формат и город возьмутся из самой вакансии
        if (
            vacancy.get("digest") and not vacancy["work_format"] and not vacancy["area"]["id"]
            and (vacancy.get("apply") or {}).get("kind") != "hh"
        ):
            continue
        out.append(vacancy)
    return out
