"""Train the Phase 1 Electronics baseline using the source-verified event stream."""
import torch
from phase1.experiment import RESULTS,run

if __name__=="__main__":
    RESULTS.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1)
    run("electronics")
