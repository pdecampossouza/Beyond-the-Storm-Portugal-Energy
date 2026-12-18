from pathlib import Path
import pandas as pd, numpy as np
import matplotlib.pyplot as plt
p=Path(__file__).parent
v=pd.read_csv(p/'data/validation_predictions.csv',parse_dates=['date']); h=pd.read_csv(p/'data/primary_holdout.csv',parse_dates=['date']); s=pd.read_csv(p/'data/selected_models.csv'); d=pd.read_csv(p/'data/integrated_daily.csv',parse_dates=['date']); v=v.merge(s[['tech','model']],on=['tech','model']); v['residual_hours']=v.true_hours-v.pred_hours
rng=np.random.default_rng(42); rows=[]; windows=[]; biases=[]
for tech in ['wind','solar']:
 for season,event in [('Jan-Feb','Kristin'),('Nov-Dec','Bruna-Charles')]:
  a=v[(v.tech==tech)&(v.season==season)].sort_values('date'); b=h[(h.tech==tech)&(h.event==event)&(~h.capacity_provisional)].sort_values('date'); ev=b[b.phase=='event']; pre=b[b.phase=='pre']; obs=ev.residual_hours.sum(); cap=ev.capacity_mw.iloc[0]; n=len(ev); assert n==6
  for year,g in a.groupby('year'):
   x=g.residual_hours.to_numpy(); dates=g.date.to_numpy();
   for j in range(len(x)-5):
    windows.append(dict(tech=tech,event=event,year=year,start=dates[j],residual_hours=x[j:j+6].sum(),nonoverlap=j%6==0))
  for L in [1,2,3,6]:
   blocks=np.concatenate([np.lib.stride_tricks.sliding_window_view(g.residual_hours.to_numpy(),L) for _,g in a.groupby('year')]); draws=blocks[rng.integers(len(blocks),size=(30000,int(np.ceil(n/L))))].reshape(30000,-1)[:,:n].sum(1); lo,hi=np.quantile(draws,[.025,.975]); rows.append(dict(tech=tech,event=event,block_days=L,observed_residual_gwh=obs*cap/1000,reference_error_q025_gwh=lo*cap/1000,reference_error_q975_gwh=hi*cap/1000,descriptive_tail_fraction=np.mean(draws<=obs),pre_bias_adjusted_gwh=(obs-n*pre.residual_hours.mean())*cap/1000))
  for k in [7,14,21]:
   q=pre.tail(k); biases.append(dict(tech=tech,event=event,pre_days=len(q),adjusted_residual_gwh=(obs-n*q.residual_hours.mean())*cap/1000))
w=pd.DataFrame(windows); r=pd.DataFrame(rows); z=pd.DataFrame(biases); w.to_csv(p/'results/historical_windows.csv',index=False);r.to_csv(p/'results/block_sensitivity.csv',index=False);z.to_csv(p/'results/pre_bias_sensitivity.csv',index=False)
print(r.to_string(index=False));print(z.to_string(index=False));print(w[w.nonoverlap].groupby(['tech','event']).residual_hours.agg(['count','min','max']))
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained');
for ax,((tech,event),g) in zip(axs.flat,r.groupby(['tech','event'],sort=False)):
 ax.axvline(0,color='gray',lw=1); ax.hlines(g.block_days,g.reference_error_q025_gwh,g.reference_error_q975_gwh,color='#4477aa',lw=4);ax.axvline(g.observed_residual_gwh.iloc[0],color='#bb4433',label='Event residual');ax.axvline(g.pre_bias_adjusted_gwh.iloc[0],color='#228877',ls='--',label='Pre-bias adjusted');ax.set(title=f'{tech.title()} | {event}',xlabel='Six-day residual (GWh)',ylabel='Block length (days)',yticks=[1,2,3,6]);ax.legend(fontsize=8)
fig.suptitle('Historical error sensitivity (descriptive resampling, not confidence intervals)');fig.savefig(p/'figures/error_sensitivity.png',dpi=180);fig.savefig(p/'figures/error_sensitivity.svg')
