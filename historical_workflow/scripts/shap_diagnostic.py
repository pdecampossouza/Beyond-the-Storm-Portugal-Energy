"""Post-hoc exact grouped empirical marginal Shapley values (not causal SHAP).
Reconstruct the archived E7 final fits; verify predictions before explanations.
All training and background observations precede 2026. No new model selection.
"""
import os
os.environ['OMP_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
from math import factorial
import json, hashlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.isotonic import IsotonicRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parents[1];D=P/'data/shap';R=P/'shap_results';F=P/'figures';R.mkdir(exist_ok=True)
# Recreate the E7 preprocessing from source CSVs rather than round-tripping integrated floats.
e=pd.read_csv(D/'energy_daily.csv',parse_dates=['date']);w=pd.read_csv(D/'weather_daily.csv',parse_dates=['date']);cap=pd.concat([pd.read_csv(D/'ren_capacity.csv'),pd.read_csv(D/'ren_capacity_more.csv')],ignore_index=True);assert cap.month.is_unique
x=e.merge(w,on='date',validate='one_to_one');x['month']=x.date.dt.strftime('%Y-%m');x=x.merge(cap,on='month',how='left',validate='many_to_one');x['capacity_provisional']=x.wind_mw.isna()
for col in ['wind_mw','solar_mw','hydro_mw']:x.loc[x.capacity_provisional,col]=cap.loc[cap.month.eq('2026-11'),col].iloc[0]
x['year']=x.date.dt.year;x['calendar_month']=x.date.dt.month;x['season']=np.where(x.calendar_month.isin([1,2]),'Jan-Feb','Nov-Dec')
x['sin_doy']=np.sin(2*np.pi*x.date.dt.dayofyear/365.25);x['cos_doy']=np.cos(2*np.pi*x.date.dt.dayofyear/365.25)
for tech in ['wind','solar']:x[tech+'_hours']=x[tech+'_mwh']/x[tech+'_mw']
x['phase']='historical';x['event']='historical'
for en,start,end in [('Kristin','2026-01-25','2026-01-30'),('Bruna-Charles','2026-11-07','2026-11-12')]:
 ix=x.year.eq(2026)&x.season.eq('Jan-Feb' if en=='Kristin' else 'Nov-Dec');x.loc[ix,'event']=en;x.loc[ix,'phase']=np.select([x.loc[ix,'date']<pd.Timestamp(start),x.loc[ix,'date']<=pd.Timestamp(end)],['pre','event'],default='post')
old=pd.read_csv(D/'integrated_daily.csv',parse_dates=['date']);assert x.date.equals(old.date);assert np.allclose(x.select_dtypes('number'),old.select_dtypes('number'),rtol=0,atol=1e-10)
h=pd.read_csv(D/'holdout_predictions.csv',parse_dates=['date']);s=pd.read_csv(D/'selected_models.csv')
assert len(x)==452 and x.date.is_unique
train=x[x.year<2026].copy();alltest=x[x.year==2026].copy();test=alltest[~alltest.capacity_provisional].copy();assert (len(train),len(alltest),len(test))==(361,91,89)
features={'wind':['wind_mean','wind_gust','wind_sd','sin_doy','cos_doy'],'solar':['solar_rad','solar_temp','sin_doy','cos_doy']}
groups={'wind':{'resource':['wind_mean'],'secondary':['wind_gust','wind_sd'],'calendar':['sin_doy','cos_doy']},'solar':{'resource':['solar_rad'],'secondary':['solar_temp'],'calendar':['sin_doy','cos_doy']}}
selected=dict(zip(s.tech,s.model));assert selected=={'solar':'Ridge','wind':'Resource shape'}
rows=[]; audits=[]
for tech in ['wind','solar']:
 for name in [selected[tech],'Random forest']:
  cols=features[tech];y=train[tech+'_hours'].to_numpy();A=train[cols].to_numpy()
  if name=='Resource shape':
   model=IsotonicRegression(y_min=0,y_max=24,out_of_bounds='clip').fit(A[:,0],y)
   def pred(B):return np.clip(model.predict(B[:,0]),0,24)
  elif name=='Ridge':
   model=make_pipeline(StandardScaler(),Ridge(alpha=2.)).fit(A,y)
   def pred(B):return np.clip(model.predict(B),0,24)
  elif name=='Random forest':
   model=RandomForestRegressor(n_estimators=300,max_depth=6,min_samples_leaf=5,max_features=1.,random_state=42,n_jobs=1).fit(A,y)
   def pred(B):return np.clip(model.predict(B),0,24)
  arch=h[(h.tech==tech)&(h.model==name)].set_index('date').loc[alltest.date]
  err=np.max(np.abs(pred(alltest[cols].to_numpy())-arch.pred_hours.to_numpy()));assert err<1e-8,(tech,name,err)
  audits.append(dict(tech=tech,model=name,predictions_checked=len(arch),max_prediction_difference_hours=float(err)))
  idx=[[cols.index(c) for c in cs] for cs in groups[tech].values()];m=len(idx);full=(1<<m)-1
  for bgmode in ['month','season']:
   for key,te in test.groupby('calendar_month' if bgmode=='month' else 'season'):
    bg=train[train['calendar_month' if bgmode=='month' else 'season']==key][cols].to_numpy();X=te[cols].to_numpy();n=len(X);nb=len(bg);assert nb>0
    v={0:np.repeat(pred(bg).mean(),n),full:pred(X)}
    for mask in range(1,full):
     B=np.broadcast_to(bg,(n,nb,len(cols))).copy()
     for j in range(m):
      if mask&(1<<j):
       for c in idx[j]:B[:,:,c]=X[:,c,None]
     v[mask]=pred(B.reshape(-1,len(cols))).reshape(n,nb).mean(axis=1)
    phi=np.zeros((n,m))
    for j in range(m):
     for mask in range(full+1):
      if mask&(1<<j):continue
      k=mask.bit_count();phi[:,j]+=factorial(k)*factorial(m-k-1)/factorial(m)*(v[mask|(1<<j)]-v[mask])
    assert np.max(np.abs(v[0]+phi.sum(axis=1)-v[full]))<1e-9
    for i,(_,r) in enumerate(te.iterrows()):
     K=r[tech+'_mw'];obs=r[tech+'_hours'];d=dict(date=r.date,tech=tech,model=name,background=bgmode,background_n=nb,event=r.event,phase=r.phase,capacity_mw=K,base_hours=v[0][i],pred_hours=v[full][i],observed_hours=obs,resource_hours=phi[i,0],secondary_hours=phi[i,1],calendar_hours=phi[i,2],residual_hours=obs-v[full][i]);
     for c in ['base','pred','observed','resource','secondary','calendar','residual']:d[c+'_gwh']=d[c+'_hours']*K/1000
     d['closure_gwh']=d['observed_gwh']-sum(d[c+'_gwh'] for c in ['base','resource','secondary','calendar','residual']);rows.append(d)
a=pd.DataFrame(rows).sort_values(['tech','model','background','date']);assert len(a)==712;assert a.closure_gwh.abs().max()<1e-8
assert a[(a.tech=='wind')&(a.model=='Resource shape')][['secondary_hours','calendar_hours']].abs().to_numpy().max()<1e-9
a.to_csv(R/'daily_group_shapley.csv',index=False)
keys=['tech','model','background','event','phase'];cols=[c+'_gwh' for c in ['base','pred','observed','resource','secondary','calendar','residual']]
phase=a.groupby(keys).agg(n=('date','size'),**{c:(c,'sum') for c in cols}).reset_index()
for c in cols:phase[c+'_per_day']=phase[c]/phase.n
phase.to_csv(R/'phase_summary.csv',index=False)
# Relative rankings: magnitude over individual dates, not absolute value of signed mean.
imp=a.groupby(keys)[['resource_hours','secondary_hours','calendar_hours']].agg(lambda z:z.abs().mean()).reset_index();imp.to_csv(R/'mean_absolute_attributions.csv',index=False)
# Compare month and season values, while holding the actual prediction and residual fixed.
b=a.pivot(index=['date','tech','model'],columns='background',values=['pred_gwh','residual_gwh','resource_gwh','secondary_gwh','calendar_gwh','base_gwh']);assert (b[('pred_gwh','month')]-b[('pred_gwh','season')]).abs().max()<1e-9;assert (b[('residual_gwh','month')]-b[('residual_gwh','season')]).abs().max()<1e-9
sens=phase.pivot(index=['tech','model','event','phase','n'],columns='background',values=['base_gwh_per_day','resource_gwh_per_day','secondary_gwh_per_day','calendar_gwh_per_day','residual_gwh_per_day']);sens.columns=['_'.join(c) for c in sens.columns];sens.reset_index().to_csv(R/'background_sensitivity.csv',index=False)
# Focal days plus seven days later, fixed chronological selection, not largest errors.
focal=a[a.date.isin(pd.to_datetime(['2026-01-28','2026-02-04','2026-11-11','2026-11-18']))];focal.to_csv(R/'focal_days.csv',index=False)
# Main figure: phase mean signed contributions and unexplained residual, same-month background.
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
fig,axs=plt.subplots(2,2,figsize=(11.1,7.5),sharex=False,constrained_layout=True)
colors=['#2A7C78','#668BB3','#AB8C54','#B84B44'];fields=['resource','secondary','calendar','residual'];labs=['Primary resource','Secondary weather','Calendar','Unexplained residual']
for row,tech in enumerate(['wind','solar']):
 for col,name in enumerate([selected[tech],'Random forest']):
  ax=axs[row,col];q=phase[(phase.tech==tech)&(phase.model==name)&(phase.background=='month')].set_index(['event','phase']);order=[(e,p) for e in ['Kristin','Bruna-Charles'] for p in ['pre','event','post']];q=q.loc[order];yp=np.arange(6)[::-1]
  for j,(f,c) in enumerate(zip(fields,colors)):ax.barh(yp+(1.5-j)*.16,q[f+'_gwh_per_day'],height=.15,color=c,label=labs[j])
  ax.axvline(0,color='#444444',lw=.8);ax.axhline(2.5,color='#b0b0b0',lw=.8);ax.grid(axis='x',alpha=.18);ax.set_yticks(yp,labels=['K: pre','K: event','K: post','C: pre','C: event','C: post']);ax.set_xlabel('Mean signed contribution (GWh/day)');ax.set_title(f'({chr(97+row*2+col)}) {"Wind" if tech=="wind" else "PV"}: {"isotonic" if name=="Resource shape" else name}',loc='left',fontweight='bold',fontsize=11)
# Match scales for each technology across models.
for row in range(2):
 lim=[min(ax.get_xlim()[0] for ax in axs[row]),max(ax.get_xlim()[1] for ax in axs[row])];[ax.set_xlim(lim) for ax in axs[row]]
handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,ncol=4,loc='outside lower center',frameon=False,fontsize=9)
for ext in ['png','pdf','svg']:fig.savefig(F/f'fig17_group_shapley.{ext}',dpi=220,bbox_inches='tight');
plt.close(fig)
# Waterfalls: 6-day event total for the selected models. Baseline -> contribution -> prediction -> residual -> observed.
fig,axs=plt.subplots(2,2,figsize=(10.8,7.4),constrained_layout=True)
for i,tech in enumerate(['wind','solar']):
 for j,event in enumerate(['Kristin','Bruna-Charles']):
  ax=axs[i,j];r=phase[(phase.tech==tech)&(phase.model==selected[tech])&(phase.event==event)&(phase.phase=='event')&(phase.background=='month')].iloc[0];vals=[r.base_gwh,r.resource_gwh,r.secondary_gwh,r.calendar_gwh,r.pred_gwh,r.residual_gwh,r.observed_gwh];labels=['Base','Resource','Other\nweather','Calendar','Expected','Residual','Observed'];total=0
  for k,v in enumerate(vals):
   if k in [0,4,6]:bot=0;height=v;total=v;c='#526B82' if k!=6 else '#303E4B'
   else:bot=min(total,total+v);height=abs(v);total+=v;c='#2A7C78' if v>=0 else '#B84B44'
   ax.bar(k,height,bottom=bot,width=.64,color=c);ax.text(k,bot+height+max(vals)*.02,('0.0' if abs(v)<.05 else f'{v:+.1f}') if k not in [0,4,6] else f'{v:.1f}',ha='center',va='bottom',fontsize=8)
   if k<6:ax.plot([k+.32,k+.68],[total,total],color='#999999',lw=.7)
  ax.set_xticks(range(7),labels,fontsize=8);ax.set_ylabel('Energy (GWh)');ax.set_ylim(0,max(vals)*1.21);ax.set_title(f'({chr(97+i*2+j)}) {"Wind" if tech=="wind" else "PV"}: {event}',loc='left',fontweight='bold',fontsize=11);ax.grid(axis='y',alpha=.16)
for ext in ['png','pdf','svg']:fig.savefig(F/f'figS_shapley_waterfalls.{ext}',dpi=220,bbox_inches='tight')
plt.close(fig)
report={'training_days':len(train),'evaluation_days':len(test),'reconstructed_days_per_fit':len(alltest),'max_additivity_error_gwh':float(a.closure_gwh.abs().max()),'fits':audits,'versions':{'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'matplotlib':matplotlib.__version__},'source_hashes':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in D.iterdir() if f.is_file()}}
(R/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));print(phase[(phase.background=='month')][['tech','model','event','phase','n']+[c+'_gwh_per_day' for c in ['base','resource','secondary','calendar','residual','observed']]].round(3).to_string(index=False));print('Focal selected:');print(focal[(focal.background=='month')&focal.apply(lambda r:r.model==selected[r.tech],axis=1)][['date','tech','base_gwh','resource_gwh','secondary_gwh','calendar_gwh','pred_gwh','residual_gwh','observed_gwh']].round(3).to_string(index=False))
