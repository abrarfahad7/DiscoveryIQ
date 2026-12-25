"""Fetch bounded chart pages and catch up after downtime, retaining the last good snapshot."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import logging
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .data import connect
from .remote import genre_map, provider
from .world import install_batch, normalize
from . import keywords

router = APIRouter()
log = logging.getLogger(__name__)


def charts(today):
    return [
        ("popular","movie","movie/popular",{"region":"US"}),
        ("trending","movie","trending/movie/week",{}),
        ("now","movie","movie/now_playing",{"region":"US"}),
        ("upcoming","movie","discover/movie",{"primary_release_date.gte":str(today+timedelta(days=1))}),
        ("series","tv","trending/tv/week",{}),
        ("airing","tv","tv/on_the_air",{}),
        ("soon","tv","discover/tv",{"first_air_date.gte":str(today+timedelta(days=1))}),
        ("korea","tv","discover/tv",{"with_origin_country":"KR"}),
        ("netflix","movie","discover/movie",{"watch_region":"US","with_watch_providers":8,
                                             "primary_release_date.lte":str(today),
                                             "sort_by":"primary_release_date.desc"})]


def update_details(db, kind, item):
    row = db.execute("select min(movie_id) from movie_identities where kind=%s and tmdb_id=%s",
                     (kind, item["id"])).fetchone()
    if not row[0]:
        return
    mid = row[0]
    if "keywords" in item:
        keywords.store(db, mid, item["keywords"])
    providers = item.get("watch/providers",{}).get("results",{}).get("US",{}).get("flatrate",[])
    names = item.get("alternative_titles",{})
    aliases = [a["title"] for a in names.get("titles",names.get("results",[])) if a.get("title")]
    db.execute("""update title_info set status=%s,runtime=%s,episode_count=%s,providers=%s,
                  aliases=%s,details_updated=now() where movie_id=%s""",
               (item.get("status"),item.get("runtime") or (item.get("episode_run_time") or [None])[0],
                item.get("number_of_episodes"), [p["provider_name"] for p in providers],
                " | ".join(aliases),mid))
    credits = item.get("credits",{})
    people = [("Actor",p["name"]) for p in credits.get("cast",[])[:10]]
    people += [("Director",p["name"]) for p in credits.get("crew",[]) if p.get("job")=="Director"]
    db.execute("delete from title_people where movie_id=%s",(mid,))
    with db.cursor() as cur:
        cur.executemany("insert into title_people values(%s,%s,%s) on conflict do nothing",
                        [(mid,role,name) for role,name in people])


def fetch_details(client, pool, targets):
    def fetch(target):
        k, tid = target
        item = client.fetch(f"{k}/{tid}", append_to_response="credits,watch/providers,alternative_titles,keywords")
        if item.get("id")==tid and normalize(k,item,{}):
            return k,item
    return list(filter(None,pool.map(fetch,targets)))


class Filters(BaseModel):
    language: str = Field("",pattern="^([a-z]{2})?$")
    country: str = Field("",pattern="^([A-Z]{2})?$")
    kind: str = Field("",pattern="^(movie|tv)?$")
    genre: str = Field("",max_length=64)
    status: str = Field("",max_length=32)
    service: str = Field("",max_length=50)
    minutes: int = Field(0,ge=0,le=1000)
    episodes: int = Field(0,ge=0,le=10000)
    score: int = Field(0,ge=0,le=10)
    since: str = Field("",pattern="^([0-9]{4})?$")
    page: int = Field(1,ge=1,le=100)


def discover(client, f):
    services = {"Netflix":8,"Amazon Prime Video":9,"Disney+":337,"Apple TV+":350,
                "Hulu":15,"Crunchyroll":283}
    states = {"Returning Series":0,"In Production":2,"Ended":3,"Canceled":4}
    targets = []
    for kind in ([f.kind] if f.kind else ["movie","tv"]):
        if kind=="movie" and (f.status or f.episodes):
            continue
        params={"page": f.page}
        if f.country:
            params["with_origin_country"]=f.country
        if f.language:
            params["with_original_language"]=f.language
        if f.status in states:
            params["with_status"]=states[f.status]
        if f.service in services:
            params.update(watch_region="US",with_watch_providers=services[f.service])
        if f.minutes:
            params["with_runtime.lte"]=f.minutes
        if f.since:
            field="primary_release_date" if kind=="movie" else "first_air_date"
            params[field+".gte"]=f.since+"-01-01"
        if f.score:
            params["vote_average.gte"]=f.score
        if f.genre:
            ids=[g for g,name in genre_map(kind).items() if name==f.genre]
            if ids:
                params["with_genres"]=ids[0]
        items=client.fetch(f"discover/{kind}",**params)["results"]
        targets.extend((kind,r["id"]) for r in items if not r.get("adult"))
    return targets


@router.post("/expand")
def expand(filters: Filters):
    client = provider()
    try:
        targets = discover(client, filters)
        with ThreadPoolExecutor(5) as pool:
            items = fetch_details(client,pool,targets)
        with connect() as db:
            install_batch(db,[normalize(k,r,{}) for k,r in items])
            for k,r in items:
                update_details(db,k,r)
        return len(items)
    except (TimeoutError, ValueError, KeyError):
        raise HTTPException(503,"Cannot refresh filters") from None


def weekly(client, db, pool):
    targets = db.execute("""
        select i.kind,i.tmdb_id from movie_identities i join title_info t using(movie_id)
        where details_updated is null or details_updated<now()-interval '7 days'
        order by exists(select from charts c where c.movie_id=t.movie_id) desc,
        popularity desc nulls last limit 300
    """).fetchall()

    details = fetch_details(client,pool,targets)
    with db.transaction():
        install_batch(db,[normalize(k,r,{}) for k,r in details])
        for k,r in details:
            update_details(db,k,r)
        checkpoint(db,"weekly")


def checkpoint(db, key):
    db.execute("""insert into sync_state(job) values(%s) on conflict(job)
                  do update set refreshed=now()""",(key,))


def sync(force=False):
    client = provider()
    with connect() as db, ThreadPoolExecutor(5) as pool:
        db.autocommit = True
        if not db.execute("select pg_try_advisory_lock(60403891)").fetchone()[0]:
            return
        today = date.today()
        state = dict(db.execute("select job,refreshed from sync_state where job in ('daily','weekly')"))
        if force or "daily" not in state or state["daily"].date()<today:
            shelves = {}
            rows = []
            for shelf,kind,path,params in charts(today):
                data = client.fetch(path,**params)["results"]
                batch = [normalize(kind,r,genre_map(kind)) for r in data]
                shelves[shelf] = [(r[0],r[1]) for r in batch if r]
                rows.extend(batch)
            start = state["daily"].date() if "daily" in state else today-timedelta(days=7)
            while start <= today:
                end = min(start+timedelta(days=6),today)
                for kind,key in [("movie","primary_release_date"),("tv","first_air_date")]:
                    for page in range(1,6):
                        data = client.fetch("discover/"+kind, page=page,
                                            **{key+".gte":str(start),key+".lte":str(end)})
                        rows.extend(normalize(kind,r,genre_map(kind)) for r in data["results"])
                        if page >= data["total_pages"]:
                            break
                start=end+timedelta(days=1)
            if not any(rows):
                raise ValueError("Empty refresh")
            with db.transaction():
                install_batch(db,rows)
                for shelf,ids in shelves.items():
                    if not ids:
                        continue
                    db.execute("delete from charts where shelf=%s",(shelf,))
                    for rank,(kind,tid) in enumerate(ids):
                        db.execute("""insert into charts select %s,%s,min(movie_id) from movie_identities
                                   where kind=%s and tmdb_id=%s on conflict do nothing""",(shelf,rank,kind,tid))
                checkpoint(db,"daily")
            if not force:
                keywords.backfill()
        if "weekly" not in state or (today-state["weekly"].date()).days>=7:
            weekly(client, db, pool)


status = {"running": False, "error": False}


async def run(force=False):
    if status["running"] or not os.getenv("TMDB_READ_TOKEN"):
        return
    status.update(running=True,error=False)
    try:
        await asyncio.to_thread(sync,force)
    except Exception as error:
        log.warning("Catalog refresh failed (%s). Keeping stored data.", type(error).__name__)
        status["error"] = True
    finally:
        status["running"] = False


async def scheduled():
    while True:
        await run()
        await asyncio.sleep(3600)


@router.put("/refresh")
async def manual():
    if not os.getenv("TMDB_READ_TOKEN"):
        return {"running":False,"error":True}
    if not status["running"]:
        asyncio.create_task(run(True))
    return {"running":True,"error":False}


@router.get("/refresh")
def current():
    return status.copy()
