from pathlib import Path
import json,base64
import numpy as np,pandas as pd
from sklearn.linear_model import LinearRegression
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent; D=P/'data'; R=P/'results'; F=P/'figures'; R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
cols=['wind100_mean_ms','wind100_max_ms','proxy_no_cut_h','cut20_h','cut25_h','cut30_h']
def fnv(b):
 h=2166136261
 for z in b: h=((h^z)*16777619)&0xffffffff
 return h
rows=[]; meta=[]
for l in (D/'wind100_transfer.jsonl').read_text().splitlines():
 a=json.loads(l); b=base64.b64decode(a['b64'],validate=True); assert fnv(b)==a['fnv'] and len(b)==2*a['n']
 z=np.frombuffer(b,dtype='<u2').reshape(-1,6).astype(float); z/=np.array([100,100,1000,1000,1000,1000]); assert len(z)==a['days'] and a['raw_points']==len(z)*24*8
 assert abs(z[:,1].max()-a['max'])<1e-8
 assert np.allclose(z[:,3:].sum(0),a['cutout_hours'],atol=len(z)*.0005+1e-7)
 t=pd.DataFrame(z,columns=cols); t['date']=pd.date_range(a['start'],periods=len(t));rows.append(t);meta.append({k:v for k,v in a.items() if k!='b64'})
w=pd.concat(rows).sort_values('date'); assert len(w)==452 and w.date.is_unique and (w.proxy_no_cut_h<=24).all(); assert (w.cut20_h>=w.cut25_h).all() and (w.cut25_h>=w.cut30_h).all()
w.to_csv(D/'wind100_daily.csv',index=False); pd.DataFrame(meta).to_csv(R/'transfer_audit.csv',index=False)
full=[]
for start in ['2026-01-25','2026-11-07']:
 g=[json.loads(l) for l in (D/'wind100_full_grid.jsonl').read_text().splitlines()]; g=[a for a in g if a['start']==start]; assert len(g)==3 and {a['group'] for a in g}=={0,1,2}; assert abs(sum(a['weight'] for a in g)-5861.628)<1e-7
 a=np.array([v['rows'] for v in g]); z=a.sum(0);z[:,1]=a[:,:,1].max(0); t=pd.DataFrame(z,columns=cols);t['date']=pd.date_range(start,periods=6);full.append(t)
full=pd.concat(full);full.to_csv(R/'full_grid_daily.csv',index=False)
x=pd.read_csv(D/'integrated_daily.csv',parse_dates=['date']).merge(w,on='date',validate='one_to_one');assert len(x)==452
for cut in [20,25,30]:x[f'proxy_cut{cut}_h']=x.proxy_no_cut_h-x[f'cut{cut}_h']
# Chronological validation of identical simple calibration for each predefined scenario.
models={'no cut':'proxy_no_cut_h',**{f'cut {c}':f'proxy_cut{c}_h' for c in [20,25,30]}}
preds=[];coefs=[]
for model,col in models.items():
 for y in [2024,2025,2026]:
  tr=x[x.year<y]; te=x[x.year==y].copy(); m=LinearRegression(positive=True).fit(tr[[col]],tr.wind_hours)
  te['model']=model;te['pred_hours']=np.clip(m.predict(te[[col]]),0,24);te['true_hours']=te.wind_hours;te['residual_hours']=te.true_hours-te.pred_hours;te['residual_gwh']=te.residual_hours*te.wind_mw/1000;te['pred_gwh']=te.pred_hours*te.wind_mw/1000;te['true_gwh']=te.wind_mwh/1000; preds.append(te);coefs.append(dict(year=y,model=model,n=len(tr),intercept=m.intercept_,slope=m.coef_[0]))
p=pd.concat(preds);c=pd.DataFrame(coefs);p.to_csv(R/'physical_predictions.csv',index=False);c.to_csv(R/'physical_calibration.csv',index=False)
# No historical exceedances in the eight-point record, so coefficients are identical.
assert np.allclose(c.groupby('year').slope.max(),c.groupby('year').slope.min())
sc=[]
for (model,year),g in p[~p.capacity_provisional].groupby(['model','year']):sc.append(dict(model=model,year=year,n=len(g),mae_h=g.residual_hours.abs().mean(),rmse_h=np.sqrt((g.residual_hours**2).mean()),bias_h=g.residual_hours.mean()))
for model,g in p[p.year<2026].groupby('model'):sc.append(dict(model=model,year='2024-2025',n=len(g),mae_h=g.residual_hours.abs().mean(),rmse_h=np.sqrt((g.residual_hours**2).mean()),bias_h=g.residual_hours.mean()))
pd.DataFrame(sc).to_csv(R/'physical_scores.csv',index=False)
ph=[]
for (event,phase,model),g in p[(p.year==2026)&~p.capacity_provisional].groupby(['event','phase','model']):
 ph.append(dict(event=event,phase=phase,model=model,n=len(g),observed_gwh=g.true_gwh.sum(),expected_gwh=g.pred_gwh.sum(),residual_gwh=g.residual_gwh.sum(),residual_pct=100*g.residual_gwh.sum()/g.pred_gwh.sum(),mean_residual_h=g.residual_hours.mean()))
ph=pd.DataFrame(ph);ph.to_csv(R/'physical_phase_summary.csv',index=False)
# Compare spatially resolved physical *scenario* differences, without fitting unvalidated full-grid models.
sp=[]
for grid,z in [('8 representatives',w),('75 positive-weight cells',full)]:
 for event,s in [('Kristin','2026-01-25'),('Bruna-Charles','2026-11-07')]:
  g=z[z.date.between(s,pd.Timestamp(s)+pd.Timedelta(days=5))].merge(x[['date','wind_mw']],on='date',validate='one_to_one');assert len(g)==6
  for cut in [20,25,30]:
   sp.append(dict(grid=grid,event=event,cut_ms=cut,max_ms=g.wind100_max_ms.max(),proxy_h=g.proxy_no_cut_h.sum(),removed_proxy_h=g[f'cut{cut}_h'].sum(),nameplate_equivalent_gwh=(g[f'cut{cut}_h']*g.wind_mw/1000).sum(),pct_proxy=100*g[f'cut{cut}_h'].sum()/g.proxy_no_cut_h.sum()))
sp=pd.DataFrame(sp);sp.to_csv(R/'spatial_cutout_sensitivity.csv',index=False)
# Reference residuals for original primary models: historical out-of-time, then held-out 2026.
val=pd.read_csv(D/'validation_predictions.csv',parse_dates=['date']);val=val[((val.tech=='wind')&(val.model=='Resource shape'))|((val.tech=='solar')&(val.model=='Ridge'))].copy();val['residual_hours']=val.true_hours-val.pred_hours
hold=pd.read_csv(D/'primary_holdout.csv',parse_dates=['date']);orig=pd.concat([val,hold]); assert len(val)==482 and len(hold)==182
xx=x[x.year>=2024].copy();
for tech in ['wind','solar']:
 a=orig[orig.tech==tech][['date','residual_hours']].rename(columns={'residual_hours':tech+'_resid_e7_h'});xx=xx.merge(a,on='date',validate='one_to_one')
a=p[p.model=='cut 25'][['date','residual_hours']].rename(columns={'residual_hours':'wind_resid_physical_h'});xx=xx.merge(a,on='date',validate='one_to_one');xx=xx[~xx.capacity_provisional].copy();assert len(xx)==330
variables=['wind100_mean_ms','wind100_max_ms','wind_gust','solar_rad','wind_resid_e7_h','wind_resid_physical_h','solar_resid_e7_h']
# Month median centre, pooled within-season standard deviation of month-centred errors.
ref=xx[xx.year<2026];med=ref.groupby('calendar_month')[variables].median();scale=(ref[variables]-med.loc[ref.calendar_month].set_axis(ref.index)).groupby(ref.season).std().clip(lower=.1)
centres=med.reset_index();centres.to_csv(R/'cusum_reference_month.csv',index=False);scale.reset_index().to_csv(R/'cusum_reference_scale.csv',index=False)
for v in variables:xx[v+'_z']=(xx[v]-xx.calendar_month.map(med[v]))/xx.season.map(scale[v]);
alarms=[];traces=[]
# Fixed-reference, two-sided CUSUM (not adaptive Page-Hinkley). Resets at season boundaries/gaps and after alarm.
for (year,season),g in xx.sort_values('date').groupby(['year','season']):
 for v in variables:
  for h in [4,5,8]:
   up=down=0.;last=None
   for row in g.itertuples():
    z=getattr(row,v+'_z');
    if last is None or (row.date-last).days!=1:up=down=0.
    up=max(0.,up+z-.5);down=max(0.,down-z-.5);hit='positive' if up>=h else 'negative' if down>=h else ''
    d=dict(date=row.date,year=year,season=season,phase=row.phase,variable=v,h=h,z=z,positive=up,negative=down,alarm=hit);traces.append(d)
    if hit:alarms.append(d);up=down=0.
    last=row.date
tr=pd.DataFrame(traces);al=pd.DataFrame(alarms);tr.to_csv(R/'cusum_trace.csv',index=False);al.to_csv(R/'cusum_alarms.csv',index=False)
summary=tr.assign(alert=tr.alarm!='').groupby(['variable','h','year','season'],as_index=False).agg(days=('date','size'),alerts=('alert','sum'));summary.to_csv(R/'cusum_counts.csv',index=False)
# Six-day mean comparisons versus historical contiguous same-season windows (descriptive, dependent).
roll=[]
for (year,season),g in xx[xx.year<2026].sort_values('date').groupby(['year','season']):
 for j in range(len(g)-5):
  a=g.iloc[j:j+6];
  if (a.date.iloc[-1]-a.date.iloc[0]).days!=5:continue
  roll.append(dict(year=year,season=season,date=a.date.iloc[0],**{v:a[v].mean() for v in variables}))
roll=pd.DataFrame(roll);roll.to_csv(R/'historical_six_day_windows.csv',index=False)
ws=[]
for event,season,s in [('Kristin','Jan-Feb','2026-01-25'),('Bruna-Charles','Nov-Dec','2026-11-07')]:
 g=xx[xx.date.between(s,pd.Timestamp(s)+pd.Timedelta(days=5))];r=roll[roll.season==season];assert len(g)==6
 for v in variables:
  q=g[v].mean();hist=r[v];ws.append(dict(event=event,variable=v,mean_event=q,hist_n=len(hist),hist_median=hist.median(),hist_min=hist.min(),hist_max=hist.max(),n_le=(hist<=q).sum(),n_ge=(hist>=q).sum()))
ws=pd.DataFrame(ws);ws.to_csv(R/'six_day_context.csv',index=False)
# Phase statistics incl. prior and following periods, with same month reference standardisation.
ps=xx[xx.year==2026].groupby(['event','phase'])[variables].agg(['mean','median']);ps.to_csv(R/'drift_phase_summary.csv')
# Figure: physical reference and cut-out sensitivity
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130})
fig,axs=plt.subplots(2,2,figsize=(11,6.6),layout='constrained'); colors={'wind':'#26778a','obs':'#263238','ref':'#d18a30','alert':'#b2484b'}
for j,(event,season,s,stop) in enumerate([('Kristin','Jan-Feb','2026-01-25','2026-01-30'),('Bruna–Charles','Nov-Dec','2026-11-07','2026-11-12')]):
 a=p[(p.year==2026)&(p.season==season)&(p.model=='cut 25')&~p.capacity_provisional];base=p[(p.year==2026)&(p.season==season)&(p.model=='no cut')&~p.capacity_provisional]
 ax=axs[0,j];ax.plot(a.date,a.true_gwh,label='Observed',color=colors['obs'],lw=1.5);ax.plot(a.date,a.pred_gwh,label='100 m physical proxy (25 m/s cut)',color=colors['ref'],lw=1.5);ax.axvspan(pd.Timestamp(s),pd.Timestamp(stop)+pd.Timedelta(days=1),alpha=.12,color=colors['alert']);ax.set_title(event);ax.set_ylabel('Daily wind energy (GWh)');ax.tick_params(axis='x',labelrotation=25);ax.legend(fontsize=8,loc='upper right')
 ax=axs[1,j];a=sp[sp.event==('Kristin' if j==0 else 'Bruna-Charles')];
 for i,(grid,g) in enumerate(a.groupby('grid',sort=False)):ax.bar(np.arange(3)+(.19 if i else -.19),g.nameplate_equivalent_gwh,width=.36,label=grid,color=['#4b86a1','#d18a30'][i]);
 ax.set_xticks(np.arange(3),['20','25','30']);ax.set_xlabel('Illustrative cut-out threshold (m/s)');ax.set_ylabel('Removed proxy energy (GWh)');ax.set_ylim(0, max(3.2,1.15*sp.nameplate_equivalent_gwh.max()));ax.legend(fontsize=8);ax.grid(axis='y',alpha=.2)
fig.savefig(F/'physical_sensitivity.pdf');fig.savefig(F/'physical_sensitivity.png',dpi=180);plt.close(fig)
# Drift figure: signed standardized values and alerts at h=5; show actual alarm dates, not selected post hoc.
fig,axs=plt.subplots(4,2,figsize=(11.5,8.2),sharex='col',layout='constrained')
for j,(season,s,e,title) in enumerate([('Jan-Feb','2026-01-25','2026-01-30','Kristin'),('Nov-Dec','2026-11-07','2026-11-12','Bruna–Charles')]):
 for i,(v,label) in enumerate([('wind100_mean_ms','Wind at 100 m'),('solar_rad','Solar radiation'),('wind_resid_e7_h','Wind residual: isotonic'),('wind_resid_physical_h','Wind residual: physical proxy')]):
  g=tr[(tr.year==2026)&(tr.season==season)&(tr.variable==v)&(tr.h==5)];ax=axs[i,j];ax.axhline(0,color='#89949c',lw=.8);ax.plot(g.date,g.z,color='#26778a',lw=1.4);hit=g[g.alarm!=''];ax.scatter(hit.date,hit.z,color='#b2484b',marker='D',s=30,zorder=3,label='CUSUM alarm');ax.axvspan(pd.Timestamp(s),pd.Timestamp(e)+pd.Timedelta(days=1),color='#d18a30',alpha=.13);ax.set_ylabel(label+'\n(standardised)');ax.grid(axis='y',alpha=.15);ax.tick_params(axis='x',labelrotation=25)
  if i==0:ax.set_title(title);ax.legend(loc='upper right',fontsize=8)
fig.savefig(F/'drift_diagnostics.pdf');fig.savefig(F/'drift_diagnostics.png',dpi=180);plt.close(fig)
print('PHYSICAL SCORES\n',pd.DataFrame(sc).to_string(index=False));print('EVENT PHASE\n',ph[ph.phase=='event'].to_string(index=False));print('POST PHASE\n',ph[(ph.phase=='post')&(ph.model=='cut 25')].to_string(index=False));print('CUTOUT\n',sp.to_string(index=False));print('WINDOWS\n',ws.to_string(index=False));print('ALARMS 2026 H5\n',al[(al.year==2026)&(al.h==5)][['date','season','phase','variable','alarm']].to_string(index=False));print('ALARM COUNTS 2026 / HIST\n',summary.groupby(['variable','h',summary.year==2026])[['days','alerts']].sum().to_string())
