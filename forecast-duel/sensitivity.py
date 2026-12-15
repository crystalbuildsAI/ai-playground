"""Measure how much each resolved question affects the model ordering."""
import json
from math import fsum
from pathlib import Path


def losses(cards, side):
    return [(c["forecasts"][side] - c["result"]) ** 2 for c in cards]


def ordering(cards):
    return [fsum(losses(cards, i)) / len(cards) for i in (0, 1)]


def frozen_score(cards):
    """Score the May 1 probability supplied to both models on the same questions."""
    return fsum((c["market"] - c["result"]) ** 2 for c in cards) / len(cards)


def reversals(cards):
    a, b = ordering(cards)
    for i, card in enumerate(cards):
        other = cards[:i] + cards[i+1:]
        left, right = ordering(other)
        if (a - b) * (left - right) < 0:
            yield card["title"], left, right


if __name__ == "__main__":
    data = json.loads((Path(__file__).parent / "data/round.json").read_text(encoding="utf-8"))
    cards = data["cards"]
    print("Model order:", *data["models"])
    print("All questions:", *ordering(cards))
    print("Frozen market / community input:", frozen_score(cards))
    flipped = list(reversals(cards))
    print(f"{len(flipped)} of {len(cards)} omissions reverse the ordering")
    for title, left, right in flipped:
        print(f"{left:.6f} | {right:.6f} | Omitting {title}")
