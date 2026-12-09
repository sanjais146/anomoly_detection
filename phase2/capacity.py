"""Replay matched daily investigation budgets on the development decision stream."""
from phase1.early_warning import lead, metrics
from phase1.rolling_forecast import allocate
from phase2.decision_metrics import confusion

BUDGETS = (1, 3, 5, 10)
POLICIES = ("tree_cycle", "activity_only")


class CapacityReplay:
    def __init__(self):
        self.previous = {(budget, policy): {} for budget in BUDGETS for policy in POLICIES}
        self.alerts = {key: [] for key in self.previous}

    def issue(self, day, products, orders):
        queues = {}
        for (budget, policy), previous in self.previous.items():
            selected = allocate(day,products,orders[policy],previous,budget=budget)
            queue = [products[i] for i,_ in selected]
            self.alerts[budget, policy].extend((day,p) for p in queue)
            queues.setdefault(str(budget), {})[policy] = queue
        return queues

    def summary(self, span, posts, population):
        result = {}
        for (budget, policy), alerts in self.alerts.items():
            tp = sum(bool(lead(d,p,posts)) for d,p in alerts)
            counts = confusion(tp,len(alerts),population["labeled_positive_days"],population["product_days"])
            result.setdefault(str(budget), {})[policy] = {
                **metrics(alerts,posts,span), **counts}
        return result
