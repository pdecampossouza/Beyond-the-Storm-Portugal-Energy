"""Reproduce the daily error scores, event estimates and model sensitivities.

Run python generation_analysis.py to verify the supplied tables.
Use --output NEW_DIRECTORY to write new copies. Requires NumPy and pandas.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
# One capacity per study window in MW, as reported in the article.
WIND_MW = (5445, 5744)
PV_MW = (4808, 5152)
WINDOWS = (("2026-01-25", "2026-01-30"), ("2026-11-07", "2026-11-12"))
KEY = ["technology", "model"]

def calculate():
    df = pd.read_csv(HERE / "daily_estimates.csv", parse_dates=["date"])
    df = df.sort_values(KEY + ["date"]).reset_index(drop=True)
    assert len(df)==5940 and not df.duplicated(KEY + ["date"]).any()
    assert df.prediction_h.between(0,24).all()
    df["observed_h"] = df.prediction_h + df.residual_h
    grouped = df.groupby(["technology","date"]).observed_h
    assert (grouped.size()==9).all() and (grouped.max()-grouped.min()).max()<1e-10
    scores, events, windows, adjustments, ranges = [], [], [], [], []
    for (tech, model), data in df.groupby(KEY):
        for period, group in data.groupby(np.where(data.date.dt.year==2026, "2026","2024-2025")):
            r = group.residual_h
            assert len(r)==(89 if period=="2026" else 241)
            scores.append([tech,model,period,len(r),r.abs().mean(),np.sqrt((r**2).mean()),-r.mean()])
    metrics=pd.DataFrame(scores,columns=KEY+["period","days","mae_h","rmse_h","bias_h"])
    validation=metrics[(metrics.period=="2024-2025") & (metrics.model!="Monthly mean")]
    selected=validation.loc[validation.groupby("technology").mae_h.idxmin()].set_index("technology").model.to_dict()
    assert selected=={"Wind":"Isotonic","PV":"Ridge"}
    rng=np.random.default_rng(42)
    for tech, caps in [("Wind",WIND_MW),("PV",PV_MW)]:
        models = df[df.technology==tech]
        for (start,end), mw in zip(WINDOWS,caps):
            season = [1,2] if start=="2026-01-25" else [11,12]
            data = models[models.date.dt.month.isin(season)]
            for model,g in data.groupby("model"):
                event = g[g.date.between(start,end)]
                assert len(event)==6
                residual = event.residual_h.sum()
                observed = event.observed_h.sum()*mw/1000
                expected = event.prediction_h.sum()*mw/1000
                events.append([tech,model,start,observed,expected,residual*mw/1000,100*(observed-expected)/expected])
                if model=="Monthly mean":
                    continue
                history = g[g.date.dt.year<2026]
                segments=[]
                for _,segment in history.groupby(history.date.dt.year):
                    assert segment.date.diff().dropna().eq(pd.Timedelta(days=1)).all()
                    segments.append(segment.residual_h.to_numpy())
                def block_sums(length):
                    return np.concatenate([np.convolve(x,np.ones(length),mode="valid") for x in segments])
                sums=block_sums(6)
                windows.append([tech,model,start,len(sums),int((sums<=residual).sum()),sums.min()*mw/1000])
                if model!=selected[tech]:
                    continue
                before=g[(g.date.dt.year==2026)&(g.date<start)]
                for n in sorted({min(x,len(before)) for x in (7,14,21,24)}):
                    adj=residual-6*before.residual_h.tail(n).mean()
                    adjustments.append([tech,model,start,n,adj*mw/1000])
                for length in (1,2,3,6):
                    blocks=block_sums(length)
                    indices=rng.integers(len(blocks),size=(30000,6//length))
                    sampled=blocks[indices].sum(axis=1)*mw/1000
                    lo,hi=np.quantile(sampled,[.025,.975])
                    ranges.append([tech,model,start,length,lo,hi])
    e=pd.DataFrame(events,columns=KEY+["start","observed_gwh","expected_gwh","residual_gwh","residual_pct"])
    months=e[e.model=="Monthly mean"].set_index(["technology","start"]).expected_gwh.rename("calendar_gwh")
    e=e.join(months,on=["technology","start"])
    e["reference_change_gwh"]=e.expected_gwh-e.calendar_gwh
    np.testing.assert_allclose(e.observed_gwh-e.calendar_gwh,e.reference_change_gwh+e.residual_gwh,rtol=0,atol=1e-9)
    shap=pd.read_csv(HERE/"group_contributions.csv",parse_dates=["date"])
    assert len(shap)==712 and not shap.duplicated(KEY+["date","background"]).any()
    terms=["base_gwh","resource_gwh","secondary_gwh","calendar_gwh"]
    np.testing.assert_allclose(shap[terms].sum(axis=1),shap.pred_gwh,atol=1e-8,rtol=0)
    for start,end in WINDOWS:
        k=shap[(shap.background=="month")&shap.date.between(start,end)]
        agg=k.groupby(KEY)[["pred_gwh","residual_gwh"]].sum()
        ref=e[e.start==start].set_index(KEY).loc[agg.index,["expected_gwh","residual_gwh"]]
        np.testing.assert_allclose(agg.to_numpy(),ref.to_numpy(),atol=1e-8,rtol=0)
    return {
        "scores": metrics,
        "events": e,
        "historical_ranks": pd.DataFrame(windows,columns=KEY+["start","n_windows","at_or_below","minimum_gwh"]),
        "recent_bias": pd.DataFrame(adjustments,columns=KEY+["start","preceding_days","adjusted_gwh"]),
        "historical_ranges": pd.DataFrame(ranges,columns=KEY+["start","block_days","q025_gwh","q975_gwh"])
    }

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path)
    destination=parser.parse_args().output
    if destination is not None:
        destination.mkdir(parents=True,exist_ok=False)
    for name, result in calculate().items():
        if destination is None:
            reference=pd.read_csv(HERE/"tables"/(name+".csv"))
            pd.testing.assert_frame_equal(reference,result.reset_index(drop=True),check_dtype=False,
                                          check_exact=False,atol=1e-8,rtol=0)
        else:
            result.to_csv(destination/(name+".csv"),index=False,float_format="%.11f")
        print(name,len(result),"rows", "written" if destination else "verified")
    print("All 712 additive decompositions checked.")
