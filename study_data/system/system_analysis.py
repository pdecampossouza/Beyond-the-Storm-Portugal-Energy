"""Recalculate the hourly overlap and national consumption results from derived measures."""
from pathlib import Path
import numpy as np
import pandas as pd
import argparse

HERE = Path(__file__).resolve().parent

def compute():
    h = pd.read_csv(HERE / "hourly_changes.csv")
    assert len(h) == 144 and not h.duplicated(["date", "reference", "hour"]).any()
    response = {"hydro":"hydro_increase_gwh", "domestic":"domestic_increase_gwh",
                "balance":"balance_increase_gwh"}
    blocks = []
    for (date,ref), group in h.groupby(["date","reference"]):
        g = group.sort_values("hour")
        np.testing.assert_array_equal(g.hour, np.arange(24))
        x = g.wind_pv_reduction_gwh.to_numpy()
        for name, column in response.items():
            if name == "balance" and ref != "previous_day":
                continue
            y = g[column].to_numpy()
            assert (x>=0).all() and (y>=0).all()
            joint = np.minimum(x,y).sum()
            pooled = min(x.sum(),y.sum())
            np.testing.assert_allclose(pooled-joint, (np.abs(x-y).sum()-abs((x-y).sum()))/2,atol=1e-10)
            if name == "balance":
                assert x.sum()-joint <= g.abs_imbalance_change_gwh.sum()+1e-10
            values = {}
            for size in (1,2,3,4,6,8,12,24):
                energy = np.minimum(x.reshape(-1,size).sum(axis=1),y.reshape(-1,size).sum(axis=1)).sum()
                values[size] = energy
                pct = 100*energy/x.sum() if x.sum()>0 else np.nan
                blocks.append([date,ref,name,size,x.sum(),energy,pct])
            assert all(values[i]<=values[j]+1e-10 for i in values for j in values if j%i==0)
    rows=[]
    series = pd.read_csv(HERE/"national_deviations.csv")
    for event,g in series.groupby("event"):
        t = g.sort_values("day")
        np.testing.assert_array_equal(t.day,np.arange(22))
        for ref in ["two_weeks","first_week","last_week"]:
            delta = t["dev_"+ref].abs().to_numpy()
            shortfall = t["shortfall_"+ref+"_gwh"].sum()
            for tau in [5,10]:
                ok = delta<=tau
                for length in [1,3,7]:
                    starts = np.flatnonzero(np.convolve(ok.astype(int),np.ones(length),mode="valid")==length)
                    first = starts[0] if starts.size else np.nan
                    rows.append([event,ref,tau,length,ok.sum(),first,first+length-1,shortfall])
    return {"overlap":pd.DataFrame(blocks,columns=["date","reference","response","block_hours",
                          "total_reduction_gwh","matched_gwh","coverage_pct"]),
            "runs":pd.DataFrame(rows,columns=["event","reference","tolerance_pct","run_length",
                           "days_in_band","start_day","confirmation_day","total_shortfall_gwh"])}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path)
    folder=parser.parse_args().output
    if folder is not None:
        folder.mkdir(parents=True,exist_ok=False)
    for name,df in compute().items():
        if folder is None:
            saved=pd.read_csv(HERE/"tables"/(name+".csv"))
            pd.testing.assert_frame_equal(df,saved,check_dtype=False,check_exact=False,atol=1e-8,rtol=0)
        else:
            df.to_csv(folder/(name+".csv"),index=False,float_format="%.11f")
        print(name,len(df),"rows","written" if folder else "verified")

