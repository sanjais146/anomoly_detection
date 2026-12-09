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


def nominations(orders, cycle):
    """Take the highest still-unused product from each scheduled nominator."""
    streams = [iter(order) for order in orders]
    used = set()
    for turn in range(len(orders[0])):
        stream = streams[cycle[turn % len(cycle)]]
        candidate = next(i for i in stream if i not in used)
        used.add(candidate)
        yield candidate


def nominate(orders, cycle):
    return list(nominations(orders,cycle))

def eligible_nominations(day, products, orders, previous):
    """Pick each slot directly from its nominator, retaining pre-filter source ranks."""
    from phase1.campaign import BUDGET, COOLDOWN

    streams = {name:iter(enumerate(order,1)) for name,order in orders.items()}
    used = set()
    selected = []
    cycle = ("activity_only","two_branch","activity_only","two_branch","daily_tree")
    for slot in range(BUDGET):
        name = cycle[slot % len(cycle)]
        for source_rank, i in streams[name]:
            product = products[i]
            if product in used or (product in previous and day-previous[product] < COOLDOWN):
                continue
            selected.append((i,name,source_rank))
            used.add(product)
            break
        else:
            break  # Each stream contains the entire same catalog.
    return selected
