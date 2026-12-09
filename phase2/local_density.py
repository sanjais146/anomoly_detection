"""Local class-density ranking for the standardized product-day features."""
import numpy as np
from scipy.spatial import cKDTree


class LocalDensity:
    def __init__(self, x, y):
        positive = x[y]
        bg = x[~y]
        if len(positive) == 0 or len(bg) == 0:
            raise ValueError("Local density requires both classes")
        rng = np.random.default_rng(13)
        background = bg[rng.choice(len(bg), min(len(bg), 4*len(positive)), replace=False)]
        self.positive = cKDTree(positive)
        self.background = cKDTree(background)
        self.k = min(8,len(positive),len(background))

    def score(self, x):
        pos = self.positive.query(x,k=[self.k])[0][:,0]
        bg = self.background.query(x,k=[self.k])[0][:,0]
        return (x.shape[1]*(np.log(bg+1e-6)-np.log(pos+1e-6))
                + np.log(self.background.n/self.positive.n))
