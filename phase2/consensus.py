"""Daily consensus orderings of the activity and two-branch product forecasts."""
import numpy as np
from phase1.early_warning import order_products


def consensus_orders(day, products, activity, combined):
    n = len(products)
    ranks = np.arange(1, n+1)
    reciprocal = np.zeros(n)
    for order in (activity, combined):
        reciprocal[order] += 1 / (10 + ranks)
    # Each model nominates its highest remaining product when it gets a turn.
    streams = (iter(activity), iter(combined))
    selected = set()
    interleaved = []
    for turn in range(n):
        candidate = next(i for i in streams[turn % 2] if i not in selected)
        selected.add(candidate)
        interleaved.append(candidate)
    return {"reciprocal":order_products(day, products, reciprocal),
            "interleaved":interleaved}
