import os
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('MKL_NUM_THREADS','1')
import json, warnings, hashlib
from pathlib import Path
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler,SplineTransformer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LinearRegression,Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.isotonic import IsotonicRegression
from sklearn.neural_network import MLPRegressor
from sklearn.compose import TransformedTargetRegressor
from sklearn.exceptions import ConvergenceWarning
from xgboost import XGBRegressor
from catboost import CatBoostRegressor
warnings.filterwarnings('ignore',category=ConvergenceWarning)
P=Path(__file__).parent;D=P/'data';R=P/'results';F=P/'figures'; R.mkdir(exist_ok=True);F.mkdir(exist_ok=True)
# All dates are UTC, identical to local Portuguese winter civil time.
e=pd.read_csv(D/'energy_daily.csv',parse_dates=['date']);w=pd.read_csv(D/'weather_daily.csv',parse_dates=['date']);cap=pd.concat([pd.read_csv(D/'ren_capacity.csv'),pd.read_csv(D/'ren_capacity_more.csv')],ignore_index=True);assert cap.month.is_unique
x=e.merge(w,on='date',validate='one_to_one');assert len(x)==len(e)==len(w)==452
x['month']=x.date.dt.strftime('%Y-%m');x=x.merge(cap,on='month',how='left',validate='many_to_one');x['capacity_provisional']=x.wind_mw.isna();assert x.loc[x.capacity_provisional,'month'].eq('2026-12').all()
for col in ['wind_mw','solar_mw','hydro_mw']:x.loc[x.capacity_provisional,col]=cap.loc[cap.month.eq('2026-11'),col].iloc[0]
x['year']=x.date.dt.year;x['calendar_month']=x.date.dt.month
x['season']=np.where(x.calendar_month.isin([1,2]),'Jan-Feb','Nov-Dec')
x['sin_doy']=np.sin(2*np.pi*x.date.dt.dayofyear/365.25);x['cos_doy']=np.cos(2*np.pi*x.date.dt.dayofyear/365.25)
for s in ['wind','solar']:x[s+'_hours']=x[s+'_mwh']/x[s+'_mw'];assert x[s+'_hours'].between(0,24).all()
x['phase']='historical';x['event']='historical'
for en,start,end in [('Kristin','2026-01-25','2026-01-30'),('Bruna-Charles','2026-11-07','2026-11-12')]:
 ix=x.year.eq(2026)&x.season.eq('Jan-Feb' if en=='Kristin' else 'Nov-Dec');x.loc[ix,'event']=en;x.loc[ix,'phase']=np.select([x.loc[ix,'date']<pd.Timestamp(start),x.loc[ix,'date']<=pd.Timestamp(end)],['pre','event'],default='post')
x.to_csv(R/'integrated_daily.csv',index=False)
# Audit the reduced weather against the earlier 123-node data; audit both providers' generation.
e4=pd.read_csv(D/'e4_integrated_daily.csv',parse_dates=['date']);e6=pd.read_csv(D/'e6_daily.csv',parse_dates=['date']); weather=x.merge(e4,on='date',suffixes=('_reduced','_full'),validate='one_to_one');aa=[]
for col in ['wind_mean','wind_gust','solar_rad']:
 d=weather[col+'_reduced']-weather[col+'_full'];aa.append(dict(variable=col,n=len(d),mae=d.abs().mean(),bias=d.mean(),max_abs=d.abs().max(),pearson=weather[col+'_reduced'].corr(weather[col+'_full'])))
pd.DataFrame(aa).to_csv(R/'weather_reduction_audit.csv',index=False)
ref=pd.concat([e4[['date','wind','solar','consumption']],e6[['date','wind','solar','consumption']]]).drop_duplicates('date',keep='last');a=x.merge(ref,on='date',validate='one_to_one');aa=[]
for tech,ren in [('wind','wind'),('solar','solar'),('load','consumption')]:
 d=a[tech+'_mwh']/1000-a[ren];aa.append(dict(variable=tech,n=len(d),mae_gwh=d.abs().mean(),bias_gwh=d.mean(),max_abs_gwh=d.abs().max(),pearson=(a[tech+'_mwh']/1000).corr(a[ren])))
pd.DataFrame(aa).to_csv(R/'cross_provider_audit.csv',index=False)
for tech,ren in [('wind','wind'),('solar','solar'),('load','consumption')]:a[tech+'_diff_gwh']=a[tech+'_mwh']/1000-a[ren]
a[['date','wind_diff_gwh','solar_diff_gwh','load_diff_gwh']].to_csv(R/'cross_provider_daily.csv',index=False)
FEATURES={'wind':['wind_mean','wind_gust','wind_sd','sin_doy','cos_doy'],'solar':['solar_rad','solar_temp','sin_doy','cos_doy']}
RESOURCE={'wind':['wind_mean'],'solar':['solar_rad']}
GROUPS={'wind':{'Wind mean':['wind_mean'],'Gust + spatial dispersion':['wind_gust','wind_sd'],'Calendar':['sin_doy','cos_doy']},'solar':{'Solar radiation':['solar_rad'],'Temperature':['solar_temp'],'Calendar':['sin_doy','cos_doy']}}
MODELS=['Seasonal mean','Resource linear','Resource shape','Ridge','Additive spline','Random forest','XGBoost','CatBoost','MLP ensemble']
# Fixed hyperparameters, chosen in advance. No 2026 fitting or model selection.
def fit_predict(name,train,test,tech,cols=None):
 y=train[tech+'_hours'].to_numpy(); cols=FEATURES[tech] if cols is None else list(cols)
 if name=='Seasonal mean':
  p=test.calendar_month.map(train.groupby('calendar_month')[tech+'_hours'].mean()).fillna(y.mean()).to_numpy()
 elif name=='Resource linear':
  col=RESOURCE[tech];m=LinearRegression(fit_intercept=(tech=='wind')).fit(train[col],y);p=m.predict(test[col])
 elif name=='Resource shape':
  col=RESOURCE[tech][0];m=IsotonicRegression(y_min=0,y_max=24,out_of_bounds='clip').fit(train[col],y);p=m.predict(test[col])
 elif not cols:p=np.repeat(y.mean(),len(test))
 else:
  A=train[cols].to_numpy();B=test[cols].to_numpy()
  if name=='Ridge':model=make_pipeline(StandardScaler(),Ridge(alpha=2.))
  elif name=='Additive spline':model=make_pipeline(SplineTransformer(n_knots=5,degree=2,knots='quantile',extrapolation='linear',include_bias=False),StandardScaler(),Ridge(alpha=5.))
  elif name=='Random forest':model=RandomForestRegressor(n_estimators=300,max_depth=6,min_samples_leaf=5,max_features=1.,random_state=42,n_jobs=1)
  elif name=='XGBoost':model=XGBRegressor(n_estimators=250,max_depth=3,learning_rate=.035,min_child_weight=5,subsample=.85,colsample_bytree=.9,reg_lambda=5,objective='reg:squarederror',random_state=42,n_jobs=1,verbosity=0)
  elif name=='CatBoost':model=CatBoostRegressor(iterations=350,depth=4,learning_rate=.035,l2_leaf_reg=6,random_seed=42,thread_count=1,verbose=False,allow_writing_files=False)
  elif name=='MLP ensemble':
   preds=[]
   for seed in range(5):
    m=TransformedTargetRegressor(regressor=make_pipeline(StandardScaler(),MLPRegressor(hidden_layer_sizes=(16,8),activation='tanh',solver='lbfgs',alpha=.05,max_iter=500,random_state=seed)),transformer=StandardScaler());m.fit(A,y);preds.append(m.predict(B))
   p=np.mean(preds,axis=0);return np.clip(p,0,24)
  else:raise ValueError(name)
  model.fit(A,y);p=model.predict(B)
 return np.clip(np.asarray(p),0,24)
def evaluate(g):
 er=g.pred_hours-g.true_hours;ae=er.abs();mg=(er*g.capacity_mw/1000);return dict(n=len(g),mae_hours=ae.mean(),rmse_hours=np.sqrt((er**2).mean()),bias_hours=er.mean(),mae_gwh=mg.abs().mean(),rmse_gwh=np.sqrt((mg**2).mean()),sum_residual_gwh=-mg.sum(),sum_observed_gwh=(g.true_hours*g.capacity_mw/1000).sum(),sum_expected_gwh=(g.pred_hours*g.capacity_mw/1000).sum())
def frame(test,tech,name,p,fold):
 return pd.DataFrame(dict(date=test.date.to_numpy(),year=test.year.to_numpy(),season=test.season.to_numpy(),event=test.event.to_numpy(),phase=test.phase.to_numpy(),tech=tech,model=name,fold=fold,pred_hours=p,true_hours=test[tech+'_hours'].to_numpy(),capacity_mw=test[tech+'_mw'].to_numpy(),capacity_provisional=test.capacity_provisional.to_numpy()))
val=[];hold=[]
for tech in FEATURES:
 for y in [2024,2025]:
  tr=x[x.year<y];te=x[x.year==y]
  for name in MODELS:val.append(frame(te,tech,name,fit_predict(name,tr,te,tech),y))
 for name in MODELS:
  tr=x[x.year<2026];te=x[x.year==2026];hold.append(frame(te,tech,name,fit_predict(name,tr,te,tech),2026))
v=pd.concat(val,ignore_index=True);h=pd.concat(hold,ignore_index=True)
v.to_csv(R/'validation_predictions.csv',index=False);h.to_csv(R/'holdout_predictions.csv',index=False)
def scores(df,keys):return pd.DataFrame([{**dict(zip(keys,k if isinstance(k,tuple) else (k,))),**evaluate(g)} for k,g in df.groupby(keys,sort=False)])
vs=scores(v,['tech','model']);vs.to_csv(R/'validation_scores.csv',index=False);scores(v,['tech','model','fold']).to_csv(R/'validation_by_year.csv',index=False)
# Choose the best weather-conditioned model based only on historical forward errors.
sel=vs[vs.model!='Seasonal mean'].sort_values(['mae_hours','model']).groupby('tech',sort=False).first().reset_index();selection=dict(zip(sel.tech,sel.model));sel.to_csv(R/'selected_models.csv',index=False)
hp=h[~h.capacity_provisional].copy();ts=scores(hp,['tech','model']);ts.to_csv(R/'holdout_scores.csv',index=False);scores(hp,['tech','model','event','phase']).to_csv(R/'holdout_by_phase.csv',index=False)
# Primary event summary. Both storm windows are complete and have actual capacity.
es=scores(hp[hp.phase.eq('event')],['tech','model','event']);es['relative_residual_pct']=100*es.sum_residual_gwh/es.sum_expected_gwh;es.to_csv(R/'event_scores_all_models.csv',index=False)
chosen=h[h.apply(lambda z:z.model==selection[z.tech],axis=1)].copy();chosen['residual_hours']=chosen.true_hours-chosen.pred_hours;chosen['observed_gwh']=chosen.true_hours*chosen.capacity_mw/1000;chosen['expected_gwh']=chosen.pred_hours*chosen.capacity_mw/1000;chosen['residual_gwh']=chosen.observed_gwh-chosen.expected_gwh;chosen.to_csv(R/'primary_holdout.csv',index=False)
# Historical 6-day windows: dependent, descriptive benchmark only; never p-values.
roll=[];hist=v[v.apply(lambda z:z.model==selection[z.tech],axis=1)].copy();hist['residual_hours']=hist.true_hours-hist.pred_hours
for (tech,yr,season),g in hist.groupby(['tech','year','season']):
 g=g.sort_values('date');assert g.date.diff().dropna().eq(pd.Timedelta(days=1)).all()
 for end,z in zip(g.date.iloc[5:],g.residual_hours.rolling(6).sum().iloc[5:]):roll.append(dict(tech=tech,year=yr,season=season,end=end,residual_hours=z))
roll=pd.DataFrame(roll);roll.to_csv(R/'historical_rolling6.csv',index=False)
context=[]
for (tech,event),g in chosen[chosen.phase.eq('event')].groupby(['tech','event']):
 q=roll[(roll.tech==tech)&(roll.season==g.season.iloc[0])].residual_hours;res=g.residual_hours.sum();context.append(dict(tech=tech,event=event,model=selection[tech],event_residual_hours=res,historical_n=len(q),historical_min=q.min(),historical_q05=q.quantile(.05),historical_median=q.median(),historical_q95=q.quantile(.95),historical_max=q.max(),n_leq=(q<=res).sum(),fraction_leq=(q<=res).mean()))
pd.DataFrame(context).to_csv(R/'historical_event_context.csv',index=False)
# Refit feature-group ablations in each chronological historical fold, using a fixed flexible model
# (ridge and additive spline) independent of selection to avoid winner-driven attribution.
abl=[]
for tech in FEATURES:
 for name in ['Ridge','Additive spline']:
  for y in [2024,2025]:
   tr=x[x.year<y];te=x[x.year==y];full=fit_predict(name,tr,te,tech);truth=te[tech+'_hours'].to_numpy();mae=np.abs(full-truth).mean()
   for grp,cols in GROUPS[tech].items():
    p=fit_predict(name,tr,te,tech,[f for f in FEATURES[tech] if f not in cols]);ma=np.abs(p-truth).mean();abl.append(dict(tech=tech,model=name,year=y,group=grp,n=len(te),full_mae=mae,ablated_mae=ma,delta_mae=ma-mae))
abl=pd.DataFrame(abl);abl.to_csv(R/'feature_group_ablation_by_year.csv',index=False);ab=abl.groupby(['tech','model','group'],as_index=False)[['full_mae','ablated_mae','delta_mae']].mean();ab.to_csv(R/'feature_group_ablation.csv',index=False)
# Phase-specific model performance, not causal relevance. Extrapolation checks use all historical training min/max.
ood=[];tr=x[x.year<2026];te=x[x.year==2026]
for tech,cols in FEATURES.items():
 for c in cols:
  lo,hi=tr[c].min(),tr[c].max()
  for (en,ph),g in te.groupby(['event','phase']):ood.append(dict(tech=tech,variable=c,event=en,phase=ph,n=len(g),historical_min=lo,historical_max=hi,outside_count=((g[c]<lo)|(g[c]>hi)).sum(),min=g[c].min(),max=g[c].max()))
pd.DataFrame(ood).to_csv(R/'extrapolation_audit.csv',index=False)
# Optional calibration context: empirical 90% absolute residual quantile, not a calibrated prediction interval.
cal=[]
for tech,g in hist.groupby('tech'):
 q=np.quantile(abs(g.residual_hours),.9);z=chosen[chosen.tech==tech];
 for (en,ph),a in z.groupby(['event','phase']):cal.append(dict(tech=tech,event=en,phase=ph,n=len(a),historical_q90_abs_hours=q,inside_fraction=(abs(a.residual_hours)<=q).mean()))
pd.DataFrame(cal).to_csv(R/'empirical_error_band.csv',index=False)
# Visualizations
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160,'axes.titlesize':12,'axes.labelsize':10,'legend.fontsize':9,'font.family':'DejaVu Sans'})
C={'wind':'#227d73','solar':'#d99b35'}; labels={'wind':'Wind','solar':'Solar PV'}
def save(fig,stem):fig.savefig(F/(stem+'.png'),dpi=220,bbox_inches='tight',facecolor='white');fig.savefig(F/(stem+'.svg'),bbox_inches='tight',facecolor='white');plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout='constrained')
for ax,tech in zip(axs,FEATURES):
 g=vs[vs.tech==tech].sort_values('mae_hours',ascending=False); q=ts[ts.tech==tech].set_index('model').loc[g.model]; y=np.arange(len(g));ax.barh(y-.17,g.mae_hours,height=.32,color='#7b95ae',label='Forward validation 2024–25');ax.barh(y+.17,q.mae_hours,height=.32,color=C[tech],label='Held-out 2026');ax.set_yticks(y,g.model);ax.set_xlabel('MAE (equivalent full-load hours/day)');ax.set_title(labels[tech]+' | selected: '+selection[tech]);ax.grid(axis='x',alpha=.2);ax.legend(loc='center right',framealpha=.95)
fig.suptitle('Historical model selection vs. 2026 evaluation',fontsize=15,fontweight='bold');save(fig,'01_benchmark')
fig,axs=plt.subplots(2,2,figsize=(12,7),layout='constrained',sharey='row')
for i,tech in enumerate(FEATURES):
 for j,en in enumerate(['Kristin','Bruna-Charles']):
  ax=axs[i,j];g=chosen[(chosen.tech==tech)&(chosen.event==en)].sort_values('date'); b=h[(h.tech==tech)&(h.event==en)&(h.model=='Seasonal mean')].sort_values('date');ax.plot(g.date,g.observed_gwh,color='#24384b',lw=1.6,label='Observed');ax.plot(g.date,g.expected_gwh,color=C[tech],lw=1.8,label=selection[tech]);ax.plot(b.date,b.pred_hours*b.capacity_mw/1000,color='#9a9a9a',ls='--',lw=1,label='Seasonal mean');ev=g[g.phase=='event'];ax.axvspan(ev.date.min(),ev.date.max()+pd.Timedelta(days=1),color='#e4b7a0',alpha=.35,label='Event window');ax.fill_between(g.date,g.observed_gwh,g.expected_gwh,where=g.observed_gwh<g.expected_gwh,color='#c25e42',alpha=.20);ax.set_title(f'{labels[tech]} | {en}');ax.set_ylabel('Daily energy (GWh)');ax.tick_params(axis='x',rotation=25);ax.grid(alpha=.15);ax.legend(loc='best',ncols=2)
fig.suptitle('Weather-conditioned reference throughout the 2026 event periods',fontsize=15,fontweight='bold');save(fig,'02_observed_expected_extended')
fig,axs=plt.subplots(1,2,figsize=(10,4.4),layout='constrained')
for ax,tech in zip(axs,FEATURES):
 g=ab[ab.tech==tech];groups=list(GROUPS[tech]);y=np.arange(len(groups));
 for k,name in enumerate(['Ridge','Additive spline']):
  q=g[g.model==name].set_index('group').loc[groups];ax.barh(y+(k-.5)*.30,q.delta_mae,height=.27,color=['#7797b3',C[tech]][k],label=name)
 ax.axvline(0,color='#444',lw=.8);ax.set_yticks(y,groups);ax.invert_yaxis();ax.set_xlabel('Increase in validation MAE after removal (h/day)');ax.set_title(labels[tech]);ax.grid(axis='x',alpha=.2);ax.legend()
fig.suptitle('Out-of-year feature-group ablation (2024–25)',fontsize=15,fontweight='bold');save(fig,'03_feature_relevance')
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained')
for i,tech in enumerate(FEATURES):
 for j,en in enumerate(['Kristin','Bruna-Charles']):
  ax=axs[i,j];g=chosen[(chosen.tech==tech)&(chosen.event==en)&(chosen.phase=='event')];q=roll[(roll.tech==tech)&(roll.season==g.season.iloc[0])].residual_hours;res=g.residual_hours.sum();ax.hist(q,bins=16,color='#a5b8c8',edgecolor='white');ax.axvline(res,color='#b64f35',lw=2,label=f'2026: {res:+.1f} h');ax.axvline(0,color='#555',ls='--',lw=.8);ax.set_title(f'{labels[tech]} | {en}');ax.set_xlabel('6-day sum of observed − expected (full-load h)');ax.set_ylabel('Historical windows');ax.legend();ax.grid(axis='y',alpha=.15)
fig.suptitle('Residuals in 2026 compared with overlapping historical 6-day windows',fontsize=14,fontweight='bold');save(fig,'04_residual_context')
print('SELECTION',selection); print('\nAUDIT',pd.read_csv(R/'cross_provider_audit.csv').round(3).to_string(index=False));print('\nVALIDATION',vs[['tech','model','mae_hours','rmse_hours']].round(3).to_string(index=False));print('\nHOLDOUT',ts[['tech','model','n','mae_hours','rmse_hours','mae_gwh']].round(3).to_string(index=False));print('\nEVENT SELECTED',es[es.apply(lambda z:z.model==selection[z.tech],axis=1)].round(3).to_string(index=False));print('\nCONTEXT',pd.DataFrame(context).round(3).to_string(index=False));print('\nABLATION',ab.round(3).to_string(index=False));print('\nEVENT MODEL RANGES',es[es.model!='Seasonal mean'].groupby(['tech','event']).sum_residual_gwh.agg(['min','max']).round(2).to_string())

# All-model historical comparison, preserving negative and positive results.
rr=[]
for (tech,model,season),g in v[v.model!='Seasonal mean'].groupby(['tech','model','season']):
 g=g.assign(residual_hours=g.true_hours-g.pred_hours); q=pd.concat([a.sort_values('date').residual_hours.rolling(6).sum().dropna() for _,a in g.groupby('year')]); event='Kristin' if season=='Jan-Feb' else 'Bruna-Charles'
 z=h[(h.tech==tech)&(h.model==model)&(h.event==event)&(h.phase=='event')];res=(z.true_hours-z.pred_hours).sum();rr.append(dict(tech=tech,model=model,event=event,event_residual_hours=res,hist_min=q.min(),hist_q05=q.quantile(.05),n_windows=len(q),n_leq=(q<=res).sum(),fraction_leq=(q<=res).mean()))
pd.DataFrame(rr).to_csv(R/'historical_event_context_all_models.csv',index=False)
# Phase-wise signed deviations with unequal phase durations clearly reported.
phase=chosen[~chosen.capacity_provisional].groupby(['tech','event','phase']).agg(n=('date','size'),observed_gwh=('observed_gwh','sum'),expected_gwh=('expected_gwh','sum'),residual_gwh=('residual_gwh','sum'),negative_days=('residual_gwh',lambda q:(q<0).sum())).reset_index();phase['relative_residual_pct']=100*phase.residual_gwh/phase.expected_gwh;phase.to_csv(R/'selected_phase_summary.csv',index=False)
# Resource response plots; Ridge curve holds other inputs at the median of training data.
fig,axs=plt.subplots(1,2,figsize=(11,4.4),layout='constrained')
tr=x[x.year<2026]
for ax,tech in zip(axs,FEATURES):
 col=RESOURCE[tech][0];ax.scatter(tr[col],tr[tech+'_hours'],s=13,alpha=.32,color='#71869d',label='2023–25');
 b=pd.DataFrame({c:np.repeat(tr[c].median(),160) for c in FEATURES[tech]});b[col]=np.linspace(tr[col].min(),tr[col].max(),160);b['calendar_month']=1;pred=fit_predict(selection[tech],tr,b,tech);ax.plot(b[col],pred,lw=2.2,color=C[tech],label=selection[tech]+(' (other inputs fixed)' if tech=='solar' else ''));
 for en,marker in [('Kristin','^'),('Bruna-Charles','s')]:
  a=x[(x.event==en)&(x.phase=='event')];ax.scatter(a[col],a[tech+'_hours'],marker=marker,s=52,edgecolor='white',linewidth=.5,label=en,color='#b64f35' if en=='Kristin' else '#4c86b8',zorder=4)
 ax.set_title(labels[tech]);ax.set_xlabel('Capacity-weighted mean 10-m wind (km/h)' if tech=='wind' else 'Capacity-weighted solar radiation (MJ/m²/day)');ax.set_ylabel('Equivalent full-load hours/day');ax.grid(alpha=.15);ax.legend(loc='best')
fig.suptitle('Interpretable resource-response relationships',fontsize=15,fontweight='bold');save(fig,'05_resource_response')
