# SPDX-License-Identifier: MIT
"""Safety and causal checks for RFC 002, separate from performance trials."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from ppc_demand import Dashboard, Demand, decode, encode
from ppc_study import source


def check(ok):
    if not ok:
        raise RuntimeError("dashboard contract")


def refuse(fn):
    try:
        fn()
    except ValueError:
        return
    raise RuntimeError("expected rejection")


def seed(d, data):
    d.tick(data[0],120000)
    d.tick(data[1],220000)
    return d


def main():
    data = list(source(17,"step","clean"))
    d = Demand(policy="predictive", predict=True)
    refuse(lambda: Dashboard(d,grant=("rh",)))
    refuse(lambda: Dashboard(Demand(budget=1)))
    refuse(lambda: decode(encode(dict(v=2, kind="observation"))))
    for graph in [Dashboard(),Dashboard(d),Dashboard(Demand(policy="predictive"),allow_prediction=True)]:
        check(seed(graph,data).view(300000)[0]=="held")
    def active():
        return seed(Dashboard(d,allow_prediction=True),data)
    a=active()
    check(a.view(299999)[0]=="held" and a.view(300000)[0]=="prediction")
    check(a.view(345000)[0]=="held" and not a.cache)
    refuse(lambda:a.view(300000))
    check(a.view(350000)[0]=="unavailable")
    a=active()
    a.revoke()
    check(a.view(300000)[0]=="unavailable" and not a.cache)
    a.tick(data[2],320000)
    check(a.view(400000)[0]=="unavailable")
    a=active()
    refuse(lambda:a.tick(dict(data[2],visible=320001),320000))
    check(not a.cache)
    a=active()
    a.tick(dict(data[2],celsius=33),320000)
    check(a.view(321000)[1][0]==33 and any(decode(x).get("miss") for x in a.log))
    a=seed(Dashboard(Demand(policy="adaptive",predict=True,events=1),
                     allow_prediction=True),data)
    a.tick(data[2],320000)
    check(a.used<=1 and not a.cache)
    a=seed(Dashboard(Demand(fields=("rh",),tolerance=(1.5,)),grant=("rh",)),data)
    check(all(b"celsius" not in x for x in a.log) and len(a.view(300000)[1])==1)
    a=active()
    a.tick(None,320000)
    refuse(lambda:a.tick(data[1],420000))
    check(not a.active)
    a=Dashboard(Demand(policy="passive"))
    a.tick(data[0],120000)
    check(a.view(200000)[0]=="unavailable")
    a.tick(data[1],220000,requested=True)
    check(a.view(221000)[0]=="held" and not a.cache)
    a=active()
    a.tick(dict(data[2],raw=300001),320000)
    check(not a.cache and decode(a.log[-1]).get("reason")=="cadence")
    a=seed(Dashboard(Demand(policy="adaptive",predict=True),allow_prediction=True),data)
    a.tick(dict(data[2],celsius=33),320000)
    for i in range(4,8):
        a.tick(None,i*100000+20000)
    check(a.cool==0)
    a.tick(data[7],820000)
    a.tick(data[8],920000)
    check(a.view(1000000)[0]=="prediction")
    # Signed-area cancellation before a heartbeat. A large excursion need not notify.
    a=Dashboard(Demand(policy="area",fields=("celsius",),tolerance=(0.4,)))
    for i,x in enumerate((20,21,17)):
        a.tick(dict(data[i],celsius=x),data[i]["capture"]+20000)
    check(a.last["seq"]==1 and abs(a.area[0])<0.06)
    print("PPC-3 grant, freshness, cancellation, miss, budget and causality checks passed")


if __name__=="__main__":
    main()
