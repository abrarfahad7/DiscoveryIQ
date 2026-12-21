import argparse
import json

import numpy as np

from .data import load
from .evaluate import evaluate
from .model import MODELS, Ranker


def main():
    parser = argparse.ArgumentParser(description="DiscoverIQ offline ranking")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("recommend", "similar", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("-k", type=int, default=10)
        if name == "recommend":
            command.add_argument("user", type=int)
            command.add_argument("--model", choices=MODELS, default="item_cf")
        elif name == "similar":
            command.add_argument("movie", type=int)
    args = parser.parse_args()
    if not 1 <= args.k <= 100:
        parser.error("k must be between 1 and 100")
    if min(getattr(args, "user", 1), getattr(args, "movie", 1)) <= 0:
        parser.error("IDs must be positive")

    try:
        snapshot = load(include_demo=args.command == "recommend")
        if args.command == "evaluate":
            result = evaluate(snapshot, args.k)
        else:
            ranker = Ranker(snapshot.features, snapshot.events)
            if args.command == "similar":
                indices = np.flatnonzero(snapshot.movie_ids == args.movie)
                if not len(indices):
                    parser.error("Unknown movie")
                picks = ranker.similar(indices[0], args.k)
            else:
                picks = ranker.recommend(args.user, args.model, args.k)
            result = [dict(id=int(snapshot.movie_ids[i]), title=snapshot.titles[i]) for i in picks]
    except (KeyError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
