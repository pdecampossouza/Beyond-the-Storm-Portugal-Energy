"""Independent arithmetic audit; no model fitting, no source modification.
Usage: python recalculate.py /path/to/original_experiment_archives
"""
from pathlib import Path
import sys, io, json, zipfile, hashlib
import pandas as pd, numpy as np
ROOT=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/mnt/data')
P=Path(__file__).resolve().parents[1]
checks=[]
def check(name, actual, expected, tolerance=1e-8):
    actual=float(actual); expected=float(expected)
    checks.append(dict(check=name,recalculated=actual,archived_or_expected=expected,abs_difference=abs(actual-expected),tolerance=tolerance,passed=bool(abs(actual-expected)<=tolerance)))
def csv(e,tail,**kw):
    z=next(ROOT.glob(f'Beyond_the_Storm_E{e}*.zip'))
    with zipfile.ZipFile(z) as f:
        names=[n for n in f.namelist() if n==tail or n.endswith('/'+tail)]
        assert len(names)==1,(e,tail,names)
        return pd.read_csv(io.BytesIO(f.read(names[0])),**kw)
# E1 independent balance closure and change in net imports
x=csv(1,'results/monthly_audit.csv'); rr=x.total_generation+x.net_import-x.storage_charge-x.consumption
check('E1 monthly max absolute balance residual (GWh)',rr.abs().max(),1)
for year,g in x[x.month<=3].groupby('year'):
    q=csv(1,'results/q1_summary.csv').set_index('year').loc[year]
    for c in ['total_generation','renewable','gas','net_import','consumption']:
        check(f'E1 Q1 {year} {c}',g[c].sum(),q[c])
# E2 capacity; membership and denominator from municipal inputs, not totals table
c=pd.read_csv(P/'data/municipal_capacity_2025.csv'); check('municipal inventory',len(c),278);check('initial calamity group',c.initial_calamity.sum(),59)
for tech,expected in [('Wind',29.060837436081457),('Hydropower',9.406308188764555),('Solar PV',22.050918718902192)]:
    check(f'E2 {tech} calamity share (%)',100*c.loc[c.initial_calamity,tech].sum()/c[tech].sum(),expected)
# E5 hourly overlap, balance; integrate hourly MW over 1h
h=csv(5,'results/hourly_mw.csv');check('E5 hourly rows',len(h),288)
check('E5 maximum balance closure (MW)',(h.generation+h.net_import-h.charge-h.load).abs().max(),28.5)
for event,day,expected in [('Kristin','2026-01-28',.153746),('Bruna–Charles','2026-11-11',.594197)]:
    d=pd.Timestamp(day); h['date']=pd.to_datetime(h.date); a=h[h.date==d].sort_values('hour').set_index('hour'); b=h[h.date==d-pd.Timedelta(days=1)].sort_values('hour').set_index('hour'); assert len(a)==len(b)==24
    L=np.maximum(0,(b.wind+b.solar-a.wind-a.solar)/1000);H=np.maximum(0,(a.hydro_total-b.hydro_total)/1000)
    overlap=np.minimum(L,H).sum();pooled=min(L.sum(),H.sum());check(f'E5 {event} overlap fraction',overlap/L.sum(),expected,1e-6)
    check(f'E5 {event} pooling identity',pooled-overlap,(abs(L-H).sum()-abs((L-H).sum()))/2)
# E6 independent balanced panel from municipal aggregates; each group is separate
m=pd.read_csv(P/'data/municipality_month_voltage.csv');m['month']=pd.PeriodIndex(m.data,freq='M'); check('E6 distinct months',m.month.nunique(),69); eligible=[]
for tech,g in m.groupby('nivel_de_tensao'):
    w=g.pivot(index='month',columns='dtmn',values='energia_ativa_kwh').sort_index();w=w.loc[:,w.notna().all()&(w>0).all()];eligible.append(w.shape[0]*w.shape[1]);
    group=g.drop_duplicates('dtmn').set_index('dtmn').initial_calamity.reindex(w.columns)
    v=w.div(w.index.days_in_month,axis=0);a=v.loc[:,group].sum(axis=1);b=v.loc[:,~group].sum(axis=1)
    ga=100*(a/a.shift(12)-1);gb=100*(b/b.shift(12)-1);gap=ga-gb;feb=gap[pd.Period('2026-02','M')];historic=gap[(gap.index.year<2026)&(gap.index.month==2)].dropna();
    expected=-5.254962 if tech=='Baixa Tensão' else -11.625519
    check(f'E6 {tech} February gap pp',feb,expected,1e-6)
    check(f'E6 {tech} Feb historical count <= observed',(historic<=feb).sum(),0)
check('E6 balanced municipal observations',sum(eligible),38157)
# E6 load reference and accumulation, use raw extended daily+E4 as source
n=csv(6,'results/national_daily_recovery.csv');
for ev,g in n.groupby('event'):
    base=g[g.phase=='baseline'].groupby('weekday').consumption.mean();t=g[g.day.between(0,21)].sort_values('day');p=t.weekday.map(base);check(f'E6 {ev} baseline reconstruction',abs(p-t.ref_two_weeks).max(),0)
    check(f'E6 {ev} positive load gap GWh',np.maximum(0,p-t.consumption).sum(),303.5 if ev=='Kristin' else 4.5)
# E7 original archived individual predictions, MAE, RMSE, counts, selection, sign
v=csv(7,'results/validation_predictions.csv');p=csv(7,'results/holdout_predictions.csv');s=csv(7,'results/validation_scores.csv').set_index(['tech','model']);t=csv(7,'results/holdout_scores.csv').set_index(['tech','model']);check('E7 validation rows',len(v),4338);check('E7 evaluation rows',len(p),1638)
for data,table,period in [(v,s,'historical'),(p[~p.capacity_provisional],t,'2026 nonprovisional')]:
    for k,g in data.groupby(['tech','model']):
        e=g.pred_hours-g.true_hours
        check(f'E7 {period} {k} MAE',e.abs().mean(),table.loc[k,'mae_hours']);check(f'E7 {period} {k} RMSE',np.sqrt((e**2).mean()),table.loc[k,'rmse_hours'])
for tech,model in [('wind','Resource shape'),('solar','Ridge')]:
    best=s.loc[tech].drop(index='Seasonal mean').mae_hours.idxmin();assert best==model
    q=p[(p.tech==tech)&(p.model==model)&(p.phase=='event')&(~p.capacity_provisional)]
    arch=csv(7,'results/event_scores_all_models.csv').set_index(['tech','model','event'])
    for ev,g in q.groupby('event'):
        res=((g.true_hours-g.pred_hours)*g.capacity_mw/1000).sum();check(f'E7 {tech} {ev} energy residual',res,arch.loc[(tech,model,ev),'sum_residual_gwh'])
        check(f'E7 {tech} {ev} observed',sum(g.true_hours*g.capacity_mw/1000),arch.loc[(tech,model,ev),'sum_observed_gwh'])
    pre=p[(p.tech==tech)&(p.model==model)&(p.event=='Kristin')&(p.phase=='pre')].sort_values('date');g=q[q.event=='Kristin'];cap=g.capacity_mw.iloc[0];r=(g.true_hours-g.pred_hours).sum();a=(r-6*(pre.true_hours-pre.pred_hours).mean())*cap/1000
    z=csv(8,'results/block_sensitivity.csv');check(f'E8 {tech} all-pre-days adjusted GWh',a,z[(z.tech==tech)&(z.event=='Kristin')].pre_bias_adjusted_gwh.iloc[0])
# SHAP additive accounting from daily attribution tables; not a new fit
sh=pd.read_csv(P/'shap_results/daily_group_shapley.csv');check('SHAP rows',len(sh),712);check('SHAP closure max GWh',(sh.observed_gwh-sh.base_gwh-sh.resource_gwh-sh.secondary_gwh-sh.calendar_gwh-sh.residual_gwh).abs().max(),0,1e-10)
# compare all recorded result snapshots with archived experiment members by path or hash
reg=pd.read_csv(P/'data/results_source/source_registry.csv'); matches=[]
for z in ROOT.glob('Beyond_the_Storm_E[1-8]*.zip'):
    with zipfile.ZipFile(z) as f:
        for member in f.namelist():
            if member.endswith('.csv'):
                matches.append((z.name,member,hashlib.sha256(f.read(member)).hexdigest()))
for row in reg.itertuples():
    fn=P/'data/results_source'/row.snapshot;sha=hashlib.sha256(fn.read_bytes()).hexdigest();check('snapshot '+row.snapshot+' registry hash',int(sha==row.sha256),1);check('snapshot '+row.snapshot+' archived match',int(any(hh==sha for _,_,hh in matches)),1)
res=pd.DataFrame(checks);res.to_csv(P/'audit/numeric_checks.csv',index=False); print('CHECKS',len(res),'PASS',res.passed.sum());print(res[~res.passed].to_string(index=False));print(res[res.check.str.contains('overlap fraction|February gap|all-pre-days|positive load gap|SHAP closure|calamity share')].to_string(index=False))
