"""E4 exploratory weather-conditioned generation reference (not outage attribution)."""
from pathlib import Path
import hashlib,json
import numpy as np,pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import mean_absolute_error,mean_squared_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent; D=ROOT/'data'; R=ROOT/'results'; F=ROOT/'figures'; R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
weights=pd.read_csv(D/'grid_weights.csv'); assert len(weights)==123 and weights.grid_id.is_unique
sums=weights[['Wind','Solar PV']].sum(); groups=[pd.read_csv(D/f'weather_group{i}.csv').set_index('date').sort_index() for i in range(3)]
assert all(len(g)==48 and g.index.is_unique and g.index.equals(groups[0].index) and np.isfinite(g.values).all() for g in groups)
assert np.allclose([weights.iloc[:40]['Wind'].sum(),weights.iloc[40:80]['Wind'].sum(),weights.iloc[80:]['Wind'].sum()],[633.932,1978.044,3249.652])
assert np.allclose([weights.iloc[:40]['Solar PV'].sum(),weights.iloc[40:80]['Solar PV'].sum(),weights.iloc[80:]['Solar PV'].sum()],[2795.896,2506.693,1533.843])
a=groups[0]+groups[1]+groups[2];a['gust']=pd.concat([x.gust for x in groups],axis=1).max(axis=1)
x=pd.DataFrame(index=a.index);x['wind_mean']=a.wmean/sums.Wind;x['wind_max']=a.wmax/sums.Wind;x['wind_cube']=a.wcube/sums.Wind;x['wind_gust']=a.wgust/sums.Wind;x['solar_rad']=a.srad/sums['Solar PV'];x['rain_uniform']=a.precip/123;x['rad_uniform']=a.rad/123;x['wind_uniform']=a['mean']/123;x['wind_max_uniform']=a['max']/123;x['gust_max_grid']=a.gust
x=x.reset_index();x['month']=x.date.str[:7];x['year']=x.date.str[:4].astype(int);x['season']=np.where(x.date.str[5:7]=='01','Jan','Nov');
# independent aggregate comparison with earlier frozen E3 snapshot, not validation of meteorology itself.
e3=pd.read_csv(D/'e3_window_aggregates.csv').groupby(['year','event']).agg(rain=('precip_mm','mean'),rad=('rad_mj_m2','mean'),wind=('mean_daily_max_wind_kmh','mean'),gust=('gust_kmh','max')).reset_index().rename(columns={'event':'season'})
now=x.groupby(['year','season']).agg(rain_new=('rain_uniform','sum'),rad_new=('rad_uniform','sum'),wind_new=('wind_max_uniform','mean'),gust_new=('gust_max_grid','max')).reset_index();audit=now.merge(e3,on=['year','season'],validate='1:1');
for v in ['rain','rad','wind','gust']:audit[v+'_difference']=audit[v+'_new']-audit[v]
audit.to_csv(R/'crosscheck_e3.csv',index=False)
ren=pd.read_csv(D/'ren_daily.csv'); cap=pd.read_csv(D/'ren_capacity.csv');p=x.merge(ren,on='date',validate='1:1').merge(cap,on='month',validate='m:1').sort_values('date');assert len(p)==48 and not p.isna().any().any()
p['balance_residual']=p.total_generation+p.net_import-p.storage_charge-p.consumption
assert p.balance_residual.abs().max()<=1
for s in ['solar','wind','hydro']:p[s+'_hours']=1000*p[s]/p[s+'_mw'];assert p[s+'_hours'].between(0,24).all()
p.to_csv(R/'integrated_daily.csv',index=False)
# Candidate models specified independently of event outcomes; chronological historical validation and LOO sensitivity.
models={'solar':{'seasonal':None,'rad_origin':('solar_rad',False),'rad_linear':('solar_rad',True),'uniform_origin':('rad_uniform',False)},'wind':{'seasonal':None,'mean_linear':('wind_mean',True),'cube_linear':('wind_cube',True),'max_linear':('wind_max',True),'mean_isotonic':('wind_mean','isotonic'),'uniform_linear':('wind_uniform',True)}}

def pred(s,m,tr,te):
 y=tr[s+'_hours'].values
 if m=='seasonal':
  med=tr.groupby('season')[s+'_hours'].median();yhat=te.season.map(med).values
 else:
  col,typ=models[s][m];X=tr[[col]].values;T=te[[col]].values
  if typ=='isotonic':reg=IsotonicRegression(y_min=0,y_max=24,out_of_bounds='clip').fit(X.ravel(),y);yhat=reg.predict(T.ravel())
  else:reg=LinearRegression(fit_intercept=typ,positive=True).fit(X,y);yhat=reg.predict(T)
 return np.clip(yhat,0,24)

hist=p[p.year<2026].copy();test=p[p.year==2026].copy();scores=[];val=[];ev=[];foldpred=[];fits=[]
for s,methods in models.items():
 for m in methods:
  for scheme,ys in [('forward',[2024,2025]),('leave_year_out',[2023,2024,2025])]:
   for yr in ys:
    tr=hist[hist.year<yr] if scheme=='forward' else hist[hist.year!=yr];te=hist[hist.year==yr];pr=pred(s,m,tr,te)
    for (idx,r),v in zip(te.iterrows(),pr):val.append(dict(source=s,model=m,scheme=scheme,year=yr,date=r.date,observed_hours=r[s+'_hours'],pred_hours=v,observed_gwh=r[s],pred_gwh=v*r[s+'_mw']/1000))
  pr=pred(s,m,hist,test)
  for (idx,r),v in zip(test.iterrows(),pr):ev.append(dict(source=s,model=m,date=r.date,season=r.season,observed_gwh=r[s],pred_gwh=v*r[s+'_mw']/1000,residual_gwh=r[s]-v*r[s+'_mw']/1000,observed_hours=r[s+'_hours'],pred_hours=v))
  # train-subset predictions on 2026, sensitivity rather than calibrated uncertainty.
  for yr in [2023,2024,2025]:
   pr=pred(s,m,hist[hist.year!=yr],test)
   for (idx,r),v in zip(test.iterrows(),pr):foldpred.append(dict(source=s,model=m,excluded_year=yr,date=r.date,pred_gwh=v*r[s+'_mw']/1000,residual_gwh=r[s]-v*r[s+'_mw']/1000))
v=pd.DataFrame(val);e=pd.DataFrame(ev);fp=pd.DataFrame(foldpred)
v['error_hours']=v.observed_hours-v.pred_hours;v['error_gwh']=v.observed_gwh-v.pred_gwh
for (s,m,sch),g in v.groupby(['source','model','scheme']):scores.append(dict(source=s,model=m,scheme=sch,n=len(g),mae_hours=g.error_hours.abs().mean(),rmse_hours=np.sqrt(np.mean(g.error_hours**2)),mae_gwh=g.error_gwh.abs().mean(),bias_hours=g.error_hours.mean(),max_abs_hours=g.error_hours.abs().max()))
sc=pd.DataFrame(scores).sort_values(['source','scheme','mae_hours']);sc.to_csv(R/'validation_scores.csv',index=False);v.to_csv(R/'validation_predictions.csv',index=False);e.to_csv(R/'all_event_predictions.csv',index=False);fp.to_csv(R/'event_leave_year_out.csv',index=False)
# primary from forward validation only; exclude uniform variants from selection (sensitivity), no 2026 outcomes.
primary=sc[(sc.scheme=='forward') & ~sc.model.str.startswith('uniform')].sort_values('mae_hours').groupby('source').first().model.to_dict();print('PRIMARY',primary)
# get historical support flags for all key weather predictors; plus out of range for selected model.
for s,m in primary.items():
 q=e[(e.source==s)&(e.model==m)].merge(test[['date','wind_mean','wind_max','wind_cube','wind_gust','solar_rad','gust_max_grid','wind_mw','solar_mw']],on='date')
 base=e[(e.source==s)&(e.model=='seasonal')][['date','pred_gwh']].rename(columns={'pred_gwh':'seasonal_gwh'});q=q.merge(base,on='date');q['meteo_component_gwh']=q.pred_gwh-q.seasonal_gwh;q['total_anomaly_gwh']=q.observed_gwh-q.seasonal_gwh
 col=models[s][m][0] if models[s][m] else None;q['outside_training_feature_range']=False if col is None else ~q[col].between(hist[col].min(),hist[col].max());
 q['gust_above_training_max']=q.gust_max_grid>hist.gust_max_grid.max();q['weighted_gust_above_training_max']=q.wind_gust>hist.wind_gust.max();
 h=v[(v.source==s)&(v.model==m)&(v.scheme=='forward')];q['exceeds_historical_max_abs_error']=q.residual_gwh.abs()/(q[s+'_mw']/1000)>h.error_hours.abs().max()
 sens=fp[(fp.source==s)&(fp.model==m)].groupby('date').pred_gwh.agg(['min','max']).reset_index().rename(columns={'min':'loyo_min_pred_gwh','max':'loyo_max_pred_gwh'});q=q.merge(sens,on='date');fits.append(q)
z=pd.concat(fits,ignore_index=True);z.to_csv(R/'primary_event_predictions.csv',index=False)
# non-seasonal weather-reference model robustness for 2026 and all windows
summary=z.groupby(['source','season']).agg(observed=('observed_gwh','sum'),seasonal=('seasonal_gwh','sum'),weather_expected=('pred_gwh','sum'),meteorological_component=('meteo_component_gwh','sum'),unexplained_residual=('residual_gwh','sum'),total_anomaly=('total_anomaly_gwh','sum'),outside_days=('outside_training_feature_range','sum'),gust_outside_days=('gust_above_training_max','sum')).reset_index();summary['relative_residual_pct']=100*summary.unexplained_residual/summary.weather_expected;summary.to_csv(R/'event_summary.csv',index=False)
allm=e.groupby(['source','season','model']).agg(observed=('observed_gwh','sum'),expected=('pred_gwh','sum'),residual=('residual_gwh','sum')).reset_index();allm.to_csv(R/'model_sensitivity.csv',index=False)
# Reference day comparisons, direct measured changes and accounting decomposition, not cause.
obs=p.groupby(['year','season'])[['wind','solar','hydro','gas','net_import','consumption','storage_charge','storage_discharge','total_generation','balance_residual']].sum().reset_index();obs.to_csv(R/'observed_window_balance.csv',index=False)
# plots
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130,'axes.titleweight':'bold'})
colors={'solar':'#be892b','wind':'#187d73'}
def save(fig,n):fig.savefig(F/(n+'.png'),dpi=240,bbox_inches='tight');fig.savefig(F/(n+'.svg'),bbox_inches='tight');plt.close(fig)
fig,axs=plt.subplots(2,2,figsize=(11.5,7.7),sharex=False);fig.suptitle('Weather-conditioned generation references during the 2026 storms',fontsize=16,fontweight='bold',y=.99)
for i,s in enumerate(['wind','solar']):
 for j,season in enumerate(['Jan','Nov']):
  ax=axs[i,j];q=z[(z.source==s)&(z.season==season)].sort_values('date');t=np.arange(6);event=3 if season=='Jan' else 4
  ax.axvspan(event-.35,event+.35,color='#d77b36',alpha=.13);ax.fill_between(t,q.loyo_min_pred_gwh.to_numpy(),q.loyo_max_pred_gwh.to_numpy(),color=colors[s],alpha=.14,label='Omit-one-year sensitivity');ax.plot(t,q.seasonal_gwh,'--',color='#8a949d',lw=1.5,label='Seasonal reference');ax.plot(t,q.pred_gwh,'o-',color=colors[s],lw=2,label='Weather reference');ax.plot(t,q.observed_gwh,'s-',color='#182b40',lw=2,label='REN observed');
  for k,flag in enumerate(q.outside_training_feature_range):
   if flag:ax.scatter(k,q.pred_gwh.iloc[k],marker='x',s=75,color='#cf593d',zorder=8)
  ax.set_title(f'{"Kristin window" if season=="Jan" else "Bruna–Charles window"} | {s.title()}');ax.set_ylabel('Daily generation (GWh)');ax.set_xticks(t,[d[8:] for d in q.date]);ax.set_xlabel('January 2026' if season=='Jan' else 'November 2026');ax.set_ylim(bottom=0);ax.grid(axis='y',alpha=.16)
handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,ncol=4,loc='lower center',bbox_to_anchor=(.5,.04),frameon=False);fig.text(.5,.015,'Shading: event date. Cross: predictor outside historical training range. Band is sensitivity, not a confidence interval.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.08,1,.95));save(fig,'01_observed_expected')
fig,axs=plt.subplots(1,2,figsize=(10,4.7));fig.suptitle('Historical forward validation (2024–2025)',fontsize=15,fontweight='bold')
for ax,s in zip(axs,['wind','solar']):
 q=sc[(sc.source==s)&(sc.scheme=='forward')].sort_values('mae_hours',ascending=False);ax.barh(q.model,q.mae_hours,color=[colors[s] if m==primary[s] else '#a7b7c3' for m in q.model]);ax.set_title(s.title());ax.set_xlabel('MAE (equivalent full-load hours/day)');ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
fig.tight_layout(rect=(0,0,1,.92));save(fig,'02_forward_validation')
fig,axs=plt.subplots(2,2,figsize=(11,6.6));fig.suptitle('Renewable generation and balancing resources | REN observed',fontsize=15,fontweight='bold')
for j,season in enumerate(['Jan','Nov']):
 q=test[test.season==season];t=np.arange(6);event=3 if season=='Jan' else 4
 for i,series in enumerate([['wind','hydro','solar'],['gas','net_import','storage_discharge','storage_charge']]):
  ax=axs[i,j];ax.axvspan(event-.35,event+.35,color='#d77b36',alpha=.13);ax.axhline(0,color='#89939c',lw=.8)
  for k in series:ax.plot(t,q[k],marker='o',label=k.replace('_',' ').title(),lw=2)
  ax.set_xticks(t,[d[8:] for d in q.date]);ax.set_title(('January' if season=='Jan' else 'November')+(' | renewables' if i==0 else ' | balancing resources'));ax.set_ylabel('GWh/day');ax.grid(axis='y',alpha=.15);ax.legend(fontsize=8,frameon=False,ncol=2)
fig.tight_layout(rect=(0,0,1,.93));save(fig,'03_daily_balance')
info={'primary_model':primary,'n_days':len(p),'historical_days':len(hist),'test_days':len(test),'max_abs_balance_residual_gwh':int(p.balance_residual.abs().max()),'balance_zero_days':int((p.balance_residual==0).sum()),'grid_weights_mw':sums.to_dict(),'max_e3_differences':{k:float(audit[k+'_difference'].abs().max()) for k in ['rain','rad','wind','gust']},'input_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in D.glob('*.csv')},'limitations':['Only 36 historical days in six non-contiguous seasonal windows, not a continuous annual sample.','Fixed ex-post DGEG 2025 location weights as proxy; REN monthly capacity is a different inventory/scope. Retrospective diagnostics only.','Weather observed/reanalyzed, not ex ante forecast. Out-of-range and omitted-year sensitivities not probabilistic confidence bands.','Daily 10m winds cannot identify cut-out or damage at hub height. Hydro generation not modeled from contemporaneous rain; catchments/inflows/storage and dispatch necessary.','Daily GWh rounded; no causal or statistical significance claims.']}
(R/'audit.json').write_text(json.dumps(info,indent=2));print('AUDIT',json.dumps(info,indent=2));print('SCORES',sc.to_string(index=False));print('SUMMARY',summary.to_string(index=False));print('EVENT',z[['source','date','observed_gwh','pred_gwh','residual_gwh','seasonal_gwh','outside_training_feature_range','gust_above_training_max','exceeds_historical_max_abs_error','loyo_min_pred_gwh','loyo_max_pred_gwh']].to_string(index=False));print('MODEL SENSITIVITY',allm.to_string(index=False));print('OBS',obs.to_string(index=False))
# Didactic decomposition, in GWh; no causal meaning attached to residual.
fig,axs=plt.subplots(2,2,figsize=(11,7.3));fig.suptitle('Decomposing generation relative to its seasonal reference',fontsize=16,fontweight='bold',y=.99)
for i,s in enumerate(['wind','solar']):
 for j,season in enumerate(['Jan','Nov']):
  ax=axs[i,j];r=summary[(summary.source==s)&(summary.season==season)].iloc[0];b,wx,obs=r.seasonal,r.weather_expected,r.observed
  vals=[b,wx-b,obs-wx,obs];bottom=[0,min(b,wx),min(wx,obs),0];heights=[b,abs(wx-b),abs(obs-wx),obs];cs=['#7b8998','#218c81' if vals[1]>=0 else '#d79a4d','#218c81' if vals[2]>=0 else '#c96c47','#192f48'];ax.bar(range(4),heights,bottom=bottom,color=cs,width=.62);ax.plot([.31,.69],[b,b],'--',color='#8c969f',lw=1);ax.plot([1.31,1.69],[wx,wx],'--',color='#8c969f',lw=1);ax.plot([2.31,2.69],[obs,obs],'--',color='#8c969f',lw=1)
  for k,v in enumerate(vals):ax.text(k,bottom[k]+heights[k]+max(b,wx,obs)*.025,f'{v:+.1f}' if k in [1,2] else f'{v:.1f}',ha='center',fontsize=11,fontweight='bold')
  ax.set_ylim(0,max(b,wx,obs)*1.20);ax.set_xticks(range(4),['Seasonal\nreference','Weather\ncomponent','Unexplained\nresidual','REN\nobserved']);ax.set_ylabel('Generation over 6 days (GWh)');ax.set_title(f'{"Kristin" if season=="Jan" else "Bruna–Charles"} | {s.title()}');ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
fig.text(.5,.015,'Historical references estimated from 36 days in 2023–2025. Decomposition is descriptive; residual is not measured energy loss.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.04,1,.95));save(fig,'04_generation_decomposition')
