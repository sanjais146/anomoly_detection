"""Daily consensus orderings of the activity and two-branch product forecasts."""
import numpy as np
from phase1.early_warning import order_products


def consensus_orders(day, products, activity, combined):
    n = len(products)
    ranks = np.arange(1, n+1)
    reciprocal = np.zeros(n)
    for order in (activity, combined):
        reciprocal[order] += 1 / (10 + ranks)
    return {"reciprocal":order_products(day, products, reciprocal),
            "interleaved":nominate((activity,combined),(0,1))}


def nominate(orders, cycle):
    """Take the highest still-unused product from each scheduled nominator."""
    streams = [iter(order) for order in orders]
    used, result = set(), []
    for turn in range(len(orders[0])):
        stream = streams[cycle[turn % len(cycle)]]
        candidate = next(i for i in stream if i not in used)
        used.add(candidate)
        result.append(candidate)
    return result
