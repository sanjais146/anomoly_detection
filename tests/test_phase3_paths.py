import numpy as np
import torch

from phase3.neighborhood import features, PathRanker


def test_paths_are_asof_order_independent_and_point_to_shared_partners():
    rows = [(99,"u","a",5.), (98,"u","b",4.), (95,"v","b",5.), (97,"v","a",4.),
            (99,"w","c",2.)]
    products, fields, paths, mask, counts = features(100, rows)
    other = features(100, [(101,"w","a",5.), (72,"z","a",1.), *reversed(rows)])
    assert products == other[0] == ["a","b","c"]
    for x,y in zip((fields,paths,mask,counts),other[1:]):
        np.testing.assert_equal(x,y)
    assert mask.sum(1).tolist() == [2,2,0]
    np.testing.assert_allclose(paths[0,:2,3], np.log1p(2))
    assert counts.tolist() == [2,2,1]


def test_padding_never_changes_ranker_output():
    model = PathRanker("paths").eval()
    mask = torch.tensor([[True,False],[False,False]])
    paths = torch.zeros((2,2,4))
    x = torch.zeros((2,14))
    before = model(x,paths,mask)
    paths[~mask] = 100
    torch.testing.assert_close(before,model(x,paths,mask))
    assert torch.isfinite(before).all()

