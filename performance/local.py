"""Small repeatable, sequential HTTP timing check for local development."""
from time import perf_counter
from statistics import median
import httpx


def main():
    with httpx.Client(base_url="http://127.0.0.1:5173/api/", trust_env=False) as client:
        for path in ("movies?size=24", "movies?title=star&sort=recent",
                     "users/10001/recommendations?limit=25"):
            samples = []
            for i in range(55):
                start = perf_counter()
                response = client.get(path).raise_for_status()
                elapsed = (perf_counter()-start)*1000
                data = response.json()
                if not (data if isinstance(data, list) else data["items"]):
                    raise ValueError("Empty results")
                if i >= 5:
                    samples.append(elapsed)
            print(f"{path} median {median(samples):.1f} ms p95 {sorted(samples)[47]:.1f} ms")


if __name__ == "__main__":
    main()
