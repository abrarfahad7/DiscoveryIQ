"""Check one known title through both search paths on the packaged loopback app."""
import argparse
from time import perf_counter
import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", help="A theme or story, without format or date restrictions")
    parser.add_argument("target", type=int, help="Local catalog ID of the expected result")
    parser.add_argument("--top", type=int, default=24)
    args = parser.parse_args()
    if not 1 <= args.top <= 24:
        parser.error("top must be between 1 and 24")

    failed = []
    with httpx.Client(base_url="http://127.0.0.1:5173/api/",trust_env=False,timeout=35) as client:
        title = client.get(f"movies/{args.target}").raise_for_status().json()
        print(title["title"],title["kind"])
        for kind in ("", "tv", "movie"):
            for route in ("semantic", "assistant"):
                start = perf_counter()
                if route == "semantic":
                    response = client.get(route,params=dict(title=args.query,kind=kind,size=24))
                else:
                    response = client.put(route,json=dict(text=args.query,kind=kind))
                result = response.raise_for_status().json()
                items = result["items"]
                ids = [item["id"] for item in items]
                rank = ids.index(args.target)+1 if args.target in ids else None
                print(f"{route} {kind or 'all'} rank={rank} size={len(ids)} "
                      f"elapsed={perf_counter()-start:.2f}s")
                wrong_kind = kind and any(item["kind"]!=kind for item in items)
                expected = not kind or kind == title["kind"]
                if (wrong_kind or len(set(ids))!=len(ids) or
                        (expected and (rank is None or rank>args.top)) or (not expected and rank)):
                    failed.append((route, kind))
    if failed:
        raise SystemExit(f"Inspect these result sets: {failed}")


if __name__ == "__main__":
    main()
