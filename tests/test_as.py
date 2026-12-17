import numpy as np
import pytest

from lob_mm.as_model import Params,simulate,spread


def test_inventory_strategy_cuts_risk():
    p=Params()
    inv=simulate(p,"inventory",500,seed=3)
    sym=simulate(p,"symmetric",500,seed=3)
    assert inv["pnl"].std()<0.7*sym["pnl"].std()
    assert inv['q'].std()<0.5*sym['q'].std()


def test_spread_limits():
    p=Params(gamma=1e-6)
    assert spread(p,0.0)==pytest.approx(2/p.k,rel=1e-4)
    p=Params()
    assert spread(p,1.0)-spread(p,0.0)==pytest.approx(p.gamma*p.sigma**2)
    assert np.isclose(spread(Params(gamma=0.1),0.0),1.29,atol=0.005)
