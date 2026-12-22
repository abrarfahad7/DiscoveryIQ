"""TMDB title lookup. Never forward assistant prompts or profile information."""
from functools import lru_cache
import os
import re

from fastapi import APIRouter, Body, HTTPException
import httpx

from .audit import Provider
from .data import connect
from .world import install_batch, normalize

router = APIRouter()


@lru_cache
def provider():
    token = os.getenv("TMDB_READ_TOKEN")
    if not token:
        raise HTTPException(503, "TMDB is disabled")
    return Provider(httpx.Client(base_url="https://api.themoviedb.org/3/", timeout=6,
                                headers={"Authorization": "Bearer " + token}))


@lru_cache
def genre_map(kind):
    return {g["id"]: g["name"] for g in provider().fetch(f"genre/{kind}/list")["genres"]}


def lookup(text):
    def search(term):
        return [r for r in provider().fetch("search/multi", query=term, include_adult="false")["results"]
                if r.get("media_type") in ("movie", "tv") and not r.get("adult")]
    results = search(text)
    if not results:
        shorter = re.sub(r"\b(to|for|of|the|a)\b", " ", text, flags=re.I).split()
        if len(shorter) >= 2 and len(shorter) < len(text.split()):
            results = search(" ".join(shorter))
            if not results:
                results = [r for r in search(max(shorter, key=len)) if all(
                    word.casefold() in (r.get("name") or r.get("title") or "").casefold() for word in shorter)]
    rows = [normalize(r["media_type"], r, genre_map(r["media_type"])) for r in results[:10]]
    with connect() as db:
        install_batch(db, rows)
        matches = []
        for row in rows:
            if row:
                item = db.execute("""select id,title,genres,c.kind from catalog c join movie_identities i
                                 on c.id=i.movie_id where i.kind=%s and tmdb_id=%s order by id limit 1""",
                                  row[:2]).fetchone()
                matches.append(dict(zip(("id","title","genres","kind"),item)))
        return matches


@router.post("/lookup")
def remote(text: str = Body(embed=True, min_length=1, max_length=200)):
    try:
        return lookup(text.strip())
    except (TimeoutError, ValueError, KeyError, httpx.HTTPError):
        raise HTTPException(503, "TMDB unavailable") from None
