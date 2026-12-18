"""Reproduce the municipal comparisons from the supplied aggregate observations.

Requires pandas >= 2.0 and numpy. Run python municipal_analysis.py to verify
the published extracts, or python municipal_analysis.py --output NEW_FOLDER
to write the derived tables to a new directory.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
KEYS = ["voltage", "municipality_id"]

def read_panel():
    frame = pd.read_csv(HERE / "municipal_electricity.csv", dtype={"municipality_id":str, "district_id":str})
    assert not frame.duplicated(KEYS + ["month"]).any()
    assert frame.municipality_id.nunique()==278 and frame.month.nunique()==69
    assert len(frame)==38225 and frame.energy_kwh.notna().all()
    g = frame.groupby(KEYS)["energy_kwh"]
    frame["balanced"] = (g.transform("size")==69) & (g.transform("min")>0)
    p = frame[frame.balanced].copy().sort_values(KEYS + ["month"])
    assert len(p)==38157
    assert p.groupby("voltage").municipality_id.nunique().to_dict()=={"LV":278,"MV_HV_EHV":275}
    assert (p.loc[p.designated==1].groupby("voltage").municipality_id.nunique()==59).all()
    p["daily_kwh"] = p.energy_kwh / pd.PeriodIndex(p.month,freq="M").days_in_month
    p["previous_kwh"] = p.groupby(KEYS).daily_kwh.shift(12)
    p = p.dropna(subset=["previous_kwh"]).copy()
    p["growth_pct"] = 100*(p.daily_kwh/p.previous_kwh - 1)
    p["calendar_month"] = p.month.str[-2:]
    return p

def contrast(p):
    z = p.groupby(["voltage","month","designated"]).agg(
        n=("municipality_id","size"), current=("daily_kwh","sum"),
        previous=("previous_kwh","sum"), median=("growth_pct","median"))
    z["rate"] = 100*(z.current/z.previous - 1)
    a = z.xs(1,level="designated")
    b = z.xs(0,level="designated")
    return pd.DataFrame(dict(n_declared=a.n, n_other=b.n,
                             declared_pct=a.rate, other_pct=b.rate,
                             gap_pp=a.rate-b.rate, median_gap_pp=a["median"]-b["median"])).reset_index()

def derive():
    p = read_panel()
    c = contrast(p)
    c["calendar_month"] = c.month.str[-2:]
    k = ["voltage","calendar_month"]
    hist = c[c.month<"2026-01"].groupby(k).gap_pp.median().rename("historical_median_pp")
    c = c.join(hist,on=k)
    c["adjusted_gap_pp"] = c.gap_pp-c.historical_median_pp
    c = c.drop(columns="calendar_month")
    feb = p[p.month=="2026-02"]
    loo = pd.concat([contrast(feb[feb.district_id!=d]).assign(excluded_district_id=d)
                     for d in sorted(feb.district_id.unique())],ignore_index=True)
    hh = feb[feb.voltage=="MV_HV_EHV"].copy()
    hh["change"] = hh.daily_kwh-hh.previous_kwh
    worst = hh[hh.designated==1].nsmallest(4,"change").municipality_id
    influence = contrast(hh[~hh.municipality_id.isin(worst)]).assign(excluded_ids=" ".join(worst))
    med = p[p.month<"2026-01"].groupby(KEYS+["calendar_month"]).growth_pct.median().rename("historical_median_pct")
    m = p[p.month>="2026-01"].join(med,on=KEYS+["calendar_month"])
    m["anomaly_pp"] = m.growth_pct-m.historical_median_pct
    maps = m[["voltage","month","municipality_id","growth_pct","historical_median_pct","anomaly_pp"]]
    return {"monthly_contrasts":c,"district_omissions":loo,"four_omissions":influence,"municipal_growth_2026":maps}

if __name__=="__main__":
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--output",type=Path)
    folder = opts.parse_args().output
    if folder is not None:
        folder.mkdir(parents=True,exist_ok=False)
    for name, result in derive().items():
        result = result.reset_index(drop=True)
        if folder is not None:
            result.to_csv(folder / (name+".csv"),index=False,float_format="%.10f")
        else:
            expected = pd.read_csv(HERE/"tables"/(name+".csv"),
                dtype={"municipality_id":str,"excluded_district_id":str})
            pd.testing.assert_frame_equal(expected,result,check_dtype=False,check_exact=False,atol=1e-8,rtol=0)
        if name=="monthly_contrasts":
            print(result[result.month=="2026-02"].round(5).to_string(index=False))
        print(name,len(result),"rows", "written" if folder else "verified")
