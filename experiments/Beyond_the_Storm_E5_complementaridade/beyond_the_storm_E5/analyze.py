"""E5: hourly complementarity and national energy flexibility. Frozen snapshots only."""
from pathlib import Path
import base64, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
P=Path(__file__).resolve().parent; D=P/'data'; R=P/'results'; F=P/'figures'; R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
cols=['load','wind','solar','hydro_total','gas','biomass_wave','other_thermal_coal','charge','battery_discharge','net_import_positive','net_export_positive']
# Values are hourly means of four 15-min source values, quantized to 0.5 MW on transfer.
rows=[]
for l in (D/'hourly_encoded.tsv').read_text().splitlines():
 date,fnv,rawfnv,s=l.split('\t'); b=base64.b64decode(s); h=2166136261
 for n in b:h=((h^n)*16777619)&0xffffffff
 assert h==int(fnv) and len(b)==528, date
 a=np.frombuffer(b,dtype='<u2').reshape(24,11)/2
 for j,x in enumerate(a):rows.append(dict(timestamp=pd.Timestamp(date)+pd.Timedelta(hours=j),**dict(zip(cols,x))))
h=pd.DataFrame(rows).set_index('timestamp').sort_index(); h['date']=h.index.normalize();h['event']=np.where(h.index.month==1,'Kristin','Bruna–Charles');h['hour']=h.index.hour
assert len(h)==288 and h.index.is_unique and (h.groupby('date').size()==24).all()
h['wind_solar']=h.wind+h.solar; h['net_import']=h.net_import_positive-h.net_export_positive;h['other']=h.biomass_wave+h.other_thermal_coal+h.battery_discharge
h['generation']=h.wind_solar+h.hydro_total+h.gas+h.other
h['residual']=h.generation+h.net_import-h.load-h.charge
h['gap_ws']=h.load-h.wind_solar
h['gap_ws_hydro_bio']=h.load-h.wind_solar-h.hydro_total-h.biomass_wave
h['domestic_supply_without_gas']=h.generation-h.gas
h.to_csv(R/'hourly_mw.csv',float_format='%.4f')
daily=h.groupby('date')[cols+['wind_solar','net_import','generation','residual','gap_ws','gap_ws_hydro_bio']].sum()/1000
daily['import_hours']=h.net_import.gt(0).groupby(h.date).sum();daily['export_hours']=h.net_import.lt(0).groupby(h.date).sum()
daily['ws_hydro_bio_gap_hours']=h.gap_ws_hydro_bio.gt(0).groupby(h.date).sum();daily['ws_hydro_bio_gap_energy']=h.gap_ws_hydro_bio.clip(lower=0).groupby(h.date).sum()/1000
ref=pd.read_csv(D/'ren_daily_e4.csv',parse_dates=['date']).set_index('date').loc[daily.index];cmp=pd.DataFrame(index=daily.index)
for target,observed in [('load','consumption'),('wind','wind'),('solar','solar'),('gas','gas'),('charge','storage_charge'),('net_import','net_import'),('generation','total_generation')]:cmp[target+'_diff_gwh']=daily[target]-ref[observed]
# Total hydro contains pumped generation; REN daily storage discharge includes batteries.
cmp['hydro_plus_battery_diff_gwh']=daily.hydro_total+daily.battery_discharge-ref.hydro-ref.storage_discharge
cmp['max_abs_hour_balance_mw']=h.residual.abs().groupby(h.date).max();cmp['hour_balance_sum_gwh']=daily.residual
cmp.to_csv(R/'audit_daily_vs_hourly.csv',float_format='%.5f');daily.to_csv(R/'daily_from_hourly.csv',float_format='%.5f')
# Reference: previous day at same clock hour. No weather adjustment or causal inference.
# For a source set S (wind + solar) take net hourly losses, rather than counting a decline in one source when the other offsets it.
# For response groups, all variables oriented in direction which would offset a decline in wind+solar:
# increases in hydro, gas, net imports, other generation; reductions in charging and served consumption.
events={'Kristin':'2026-01-28','Bruna–Charles':'2026-11-11'}
resp=['hydro_total','gas','net_import','other','charge_reduction','load_reduction']
comparisons=[];summary=[];lags=[];full=[]
for name,day in events.items():
 t=pd.Timestamp(day);a=h.loc[t:t+pd.Timedelta(hours=23)].copy();b=h.loc[t-pd.Timedelta(days=1):t-pd.Timedelta(hours=1)].copy();assert len(a)==len(b)==24
 b.index=a.index;delta=pd.DataFrame(index=a.index);delta['event']=name
 for c in ['wind','solar','wind_solar','hydro_total','gas','net_import','other']:delta[c]=a[c]-b[c]
 delta['charge_reduction']=b.charge-a.charge;delta['load_reduction']=b.load-a.load
 delta['balance_delta']=a.residual-b.residual
 # L = positive loss in joint WS; P = positive net response of selected components (not sum positive of each)
 delta['ws_loss']=(-delta.wind_solar).clip(lower=0)
 delta['response_hydro']=delta.hydro_total.clip(lower=0)
 delta['response_generation']=(delta.hydro_total+delta.gas+delta.other).clip(lower=0)
 delta['response_all']=delta[resp].sum(axis=1).clip(lower=0)
 # simultaneous compensation; separate scenarios are not additive.
 for source in ['hydro','generation','all']:
  L=delta.ws_loss;G=delta['response_'+source];B=np.minimum(L,G);delta['matched_'+source]=B
  cap=min(L.sum(),G.sum());daynetL=max(0,-delta.wind_solar.sum());
  signed=delta.hydro_total if source=='hydro' else delta.hydro_total+delta.gas+delta.other if source=='generation' else delta[resp].sum(axis=1)
  daynetG=max(0,signed.sum());
  summary.append(dict(event=name,response=source,loss_gwh=L.sum()/1000,gain_gwh=G.sum()/1000,matched_hourly_gwh=B.sum()/1000,pooled_cap_gwh=cap/1000,temporal_mismatch_gwh=(cap-B.sum())/1000,simultaneous_coverage=B.sum()/L.sum() if L.sum()>0 else np.nan,pooled_coverage=cap/L.sum() if L.sum()>0 else np.nan,net_daily_loss_gwh=daynetL/1000,net_daily_gain_gwh=daynetG/1000,net_daily_match_gwh=min(daynetL,daynetG)/1000,net_daily_coverage=min(daynetL,daynetG)/daynetL if daynetL else np.nan))
  # lagged overlap (descriptive): compare loss at hour t with positive response at t+k; truncate valid overlap, normalize by loss in overlap. This is not storage/causal substitution.
  for k in range(-6,7):
   x=L.to_numpy();y=G.to_numpy();x=x[max(0,-k):min(24,24-k)];y=y[max(0,k):min(24,24+k)];
   lags.append(dict(event=name,response=source,lag_h=k,overlap_hours=len(x),loss_gwh=x.sum()/1000,overlap_gwh=np.minimum(x,y).sum()/1000,overlap_fraction=np.minimum(x,y).sum()/x.sum() if x.sum()>0 else np.nan))
 delta['sum_components']=delta.wind_solar+delta[resp].sum(axis=1)
 assert np.allclose(delta.sum_components,delta.balance_delta)
 comparisons.append(delta)
 full.append(dict(event=name,**{c:delta[c].sum()/1000 for c in ['wind','solar','wind_solar']+resp+['balance_delta']}))
res=pd.DataFrame(summary);res.to_csv(R/'simultaneity.csv',index=False,float_format='%.6f');dl=pd.concat(comparisons);dl.to_csv(R/'event_hourly_deltas.csv',float_format='%.4f');pd.DataFrame(lags).to_csv(R/'lag_overlap.csv',index=False,float_format='%.6f');pd.DataFrame(full).to_csv(R/'event_day_decomposition.csv',index=False,float_format='%.6f')
# Historical same-window daily descriptive comparison, not controls. Relative net imports; use REN commercial imports and exports, never infer gross from net.
rd=pd.read_csv(D/'ren_daily_e4.csv',parse_dates=['date']);rd['year']=rd.date.dt.year;rd['season']=np.where(rd.date.dt.month==1,'Jan','Nov');rd['renewable_3']=rd.wind+rd.solar+rd.hydro;rd['net_storage']=rd.storage_discharge-rd.storage_charge;rd['balance_residual']=rd.total_generation+rd.net_import-rd.storage_charge-rd.consumption
hs=rd.groupby(['year','season'])[['wind','solar','hydro','gas','storage_discharge','storage_charge','net_storage','net_import','consumption','imports','exports','total_generation','renewable_3','balance_residual']].sum();hs['net_import_share']=hs.net_import/hs.consumption;hs['three_renewables_share']=hs.renewable_3/hs.consumption;hs.to_csv(R/'historical_window_balance.csv',float_format='%.6f')
# Continuous durations in observed 6-day windows (no extrapolation beyond edges).
runs=[]
for name,g in h.groupby('event',sort=False):
 for variable,x in [('net_import',g.net_import>0),('net_export',g.net_import<0),('load_above_wind_solar_totalhydro_biomass',g.gap_ws_hydro_bio>0)]:
  ids=x.ne(x.shift()).cumsum()
  for _,z in x.groupby(ids):
   if z.iloc[0]:runs.append(dict(event=name,indicator=variable,start=z.index[0],end_exclusive=z.index[-1]+pd.Timedelta(hours=1),hours=len(z),left_censored=z.index[0]==g.index[0],right_censored=z.index[-1]==g.index[-1]))
pd.DataFrame(runs).to_csv(R/'duration_runs.csv',index=False)
# Figures for paper, English labels, GWh vs GW.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.labelsize':10,'figure.dpi':140,'savefig.dpi':240})
C={'wind':'#207e78','solar':'#e6aa36','hydro_total':'#3c79b6','gas':'#7b6a93','other':'#a0a9b0','net_import':'#bc5b4b','charge':'#6583ac','load':'#202f40'}
def save(fig,name):
 fig.savefig(F/(name+'.png'),bbox_inches='tight',facecolor='white');fig.savefig(F/(name+'.svg'),bbox_inches='tight',facecolor='white');plt.close(fig)
fig,axs=plt.subplots(2,2,figsize=(13.2,7.1),sharex='col',layout='constrained',gridspec_kw={'height_ratios':[1.4,1]})
for j,(name,g) in enumerate(h.groupby('event',sort=False)):
 x=g.index;ax=axs[0,j];a=axs[1,j];z=[g[c].to_numpy()/1000 for c in ['wind','solar','hydro_total','gas','other']];ax.stackplot(x,*z,labels=['Wind','Solar','Hydro incl. pumped generation','Gas','Other incl. battery discharge'],colors=[C[c] for c in ['wind','solar','hydro_total','gas','other']],alpha=.9,step='post');ax.plot(x,g.load/1000,c=C['load'],label='Served demand',lw=1.8);ax.plot(x,(g.load+g.charge)/1000,c=C['load'],ls='--',label='Demand + storage charging',lw=1.25);ax.set_title(f'({chr(97+j)}) {name}');ax.set_ylabel('Power (GW)');ax.set_ylim(0,12.5);ax.grid(axis='y',alpha=.2);a.plot(x,g.net_import/1000,c=C['net_import'],lw=1.5,label='Net exchange (+ imports)');a.fill_between(x,0,g.net_import.to_numpy()/1000,where=g.net_import.to_numpy()>0,color=C['net_import'],alpha=.22);a.fill_between(x,0,g.net_import.to_numpy()/1000,where=g.net_import.to_numpy()<0,color=C['wind'],alpha=.22);a.plot(x,g.charge/1000,c=C['charge'],label='Storage charging',lw=1.25);a.axhline(0,c='#66727a',lw=.8);a.set_ylabel('Power (GW)');a.set_ylim(-4.2,4.8);a.grid(axis='y',alpha=.2);a.xaxis.set_major_locator(mdates.DayLocator());a.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'));a.set_xlabel('2026 (hourly means)');t=pd.Timestamp(events[name]);
 for q in (ax,a):q.axvspan(t,t+pd.Timedelta(days=1),color='#586879',alpha=.1,zorder=0)
axs[0,0].legend(loc='upper left',ncol=2,fontsize=8,frameon=False);axs[1,0].legend(loc='upper left',fontsize=8,frameon=False);fig.suptitle('Electricity dispatch and exchange during the two storm windows',fontsize=15,fontweight='bold');save(fig,'01_hourly_dispatch')
fig,axs=plt.subplots(2,2,figsize=(12.8,7.5),sharex='col',layout='constrained',gridspec_kw={'height_ratios':[1.25,1]})
for j,(name,g) in enumerate(dl.groupby('event',sort=False)):
 ax=axs[0,j];a=axs[1,j];x=np.arange(24);ax.step(x,g.ws_loss/1000,where='mid',color='#b95b49',lw=2,label='Wind + solar loss');ax.step(x,g.response_hydro/1000,where='mid',color=C['hydro_total'],lw=1.8,label='Positive hydro change');ax.fill_between(x,0,g.matched_hydro.to_numpy()/1000,step='mid',color='#68ae93',alpha=.68,label='Same-hour overlap');ax.set_title(name+' | vs previous day, same hour');ax.set_ylabel('Positive change (GW)');ax.grid(axis='y',alpha=.2);ax.set_ylim(0,max(dl.ws_loss.max(),dl.response_hydro.max())/1000*1.12)
 a.axhline(0,color='#687784',lw=.8)
 for c,k,label in [('hydro_total',C['hydro_total'],'Hydro incl. pumping'),('gas',C['gas'],'Gas'),('net_import',C['net_import'],'Net exchange'),('charge_reduction',C['charge'],'Less charging'),('load_reduction','#262f38','Less served demand')]:a.plot(x,g[c]/1000,label=label,c=k,lw=1.5)
 a.set_xticks(np.arange(0,24,3));a.set_ylabel('Signed change (GW)');a.set_xlabel('Hour of day');a.grid(axis='y',alpha=.2)
axs[0,0].legend(frameon=False,fontsize=9);axs[1,0].legend(frameon=False,fontsize=8,ncol=2);fig.suptitle('The timing of generation losses and responses matters',fontweight='bold',fontsize=15);save(fig,'02_simultaneity')
fig,axs=plt.subplots(1,2,figsize=(11.5,4.8),layout='constrained',sharey=True)
for ax,(name,g) in zip(axs,res.groupby('event',sort=False)):
 x=np.arange(len(g));ax.bar(x-.18,g.pooled_coverage*100,.36,label='Pooled positive energy upper bound',color='#b3bdc7');ax.bar(x+.18,g.simultaneous_coverage*100,.36,label='Same-hour overlap',color='#287e76');
 for i,(_,r) in enumerate(g.iterrows()):ax.text(i+.18,r.simultaneous_coverage*100+2,f'{r.simultaneous_coverage*100:.0f}%',ha='center',fontsize=9)
 ax.set_xticks(x,['Hydro only','Domestic\ngeneration','All balance\ncomponents']);ax.set_ylim(0,112);ax.set_title(name);ax.grid(axis='y',alpha=.2);ax.set_ylabel('Share of positive wind + solar loss (%)')
axs[0].legend(loc='upper left',frameon=False,fontsize=8);fig.suptitle('Aggregation can overstate simultaneous compensation',fontsize=14,fontweight='bold');save(fig,'03_temporal_aggregation')
print('AUDIT\n',cmp.round(3).to_string());print('\nEVENT DELTAS GWh\n',pd.DataFrame(full).round(3).to_string(index=False));print('\nCOMPENSATION\n',res.round(4).to_string(index=False));print('\nHISTORICAL\n',hs.round(3).to_string());print('\nDAILY\n',daily[['wind_solar','hydro_total','gas','net_import','charge','load','import_hours','export_hours','ws_hydro_bio_gap_hours','ws_hydro_bio_gap_energy']].round(3).to_string());print('\nDURATIONS\n',pd.DataFrame(runs).sort_values('hours',ascending=False).head(15).to_string(index=False))
# Cross-source comparison. Physical flow signed positive in PT import direction; not commercial gross.
phys=pd.read_csv(D/'physical_flow_hourly.csv',parse_dates=['date']);pc=[f'h{i:02}' for i in range(24)]
for i,j,expected in [(0,6,3323010492),(6,12,1851276945)]:
 b=phys.iloc[i:j][pc].to_numpy(dtype='<i4').tobytes();chk=2166136261
 for n in b:chk=((chk^n)*16777619)&0xffffffff
 assert chk==expected
assert np.max(np.abs(phys[pc].sum(axis=1)/1000-phys.physical_net_gwh))<.0121
pf=pd.Series(phys[pc].to_numpy().flatten(),index=h.index,name='physical_net_mw');assert np.all(phys.date.values==daily.index.values)
flow=pd.DataFrame({'ren_net_mw':h.net_import,'physical_net_mw':pf});flow['difference_mw']=flow.ren_net_mw-flow.physical_net_mw;flow.to_csv(R/'physical_vs_ren_hourly.csv',float_format='%.4f')
pdly=phys.set_index('date')[['physical_net_gwh','inflow_gwh','outflow_gwh']].join(daily.net_import.rename('ren_intraday_net_gwh')).join(ref[['net_import','imports','exports']].rename(columns={'net_import':'ren_daily_net_gwh','imports':'ren_daily_commercial_import_gwh','exports':'ren_daily_commercial_export_gwh'}));pdly['physical_minus_ren_intraday_gwh']=pdly.physical_net_gwh-pdly.ren_intraday_net_gwh;pdly['physical_minus_ren_daily_gwh']=pdly.physical_net_gwh-pdly.ren_daily_net_gwh;pdly.to_csv(R/'physical_vs_ren_daily.csv',float_format='%.5f')
# Sensitivity to within-window pre-event reference, all antecedent days may themselves be storm affected.
checks=[];scale=[]
for name,day in events.items():
 t=pd.Timestamp(day);a=h.loc[t:t+pd.Timedelta(hours=23)].reset_index(drop=True);before=h.loc[t-pd.Timedelta(days=3):t-pd.Timedelta(hours=1)];
 for method,b in [('previous_day',before.tail(24).reset_index(drop=True)),('previous_3day_mean',before.groupby('hour').mean(numeric_only=True)),('previous_3day_median',before.groupby('hour').median(numeric_only=True))]:
  loss=(-(a.wind_solar-b.wind_solar)).clip(lower=0);dh=a.hydro_total-b.hydro_total;dg=dh+a.gas-b.gas+a.other-b.other;G={'hydro':dh.clip(lower=0),'generation':dg.clip(lower=0)}
  for s,gain in G.items():
   L=loss.sum();B=np.minimum(loss,gain).sum();cap=min(L,gain.sum());checks.append(dict(event=name,reference=method,response=s,loss_gwh=L/1000,matched_hourly_gwh=B/1000,pooled_cap_gwh=cap/1000,overlap_fraction=B/L if L>0 else np.nan,temporal_mismatch_gwh=(cap-B)/1000))
   prev=-1
   for n in [1,2,3,4,6,8,12,24]:
    z=np.minimum(loss.to_numpy().reshape(-1,n).sum(1),gain.to_numpy().reshape(-1,n).sum(1)).sum()/1000
    assert z>=B/1000-1e-10 and z<=cap/1000+1e-10
    scale.append(dict(event=name,reference=method,response=s,block_hours=n,compensation_gwh=z,coverage=z/(L/1000)))
cs=pd.DataFrame(checks);cs.to_csv(R/'reference_sensitivity.csv',index=False,float_format='%.6f');pd.DataFrame(scale).to_csv(R/'temporal_resolution.csv',index=False,float_format='%.6f')
# Hydraulic report snapshots: page 2 daily (excluding mini-hydro), page 1 weekly incl mini-hydro; totals as printed, not rounded daily recomputation.
water=pd.read_csv(D/'hydraulic_daily_weekly_reports.csv',parse_dates=['date']);week=pd.read_csv(D/'hydraulic_weekly.csv',parse_dates=['end_date']);water=water.merge(week[['week','source']],on='week',validate='many_to_one');water['event']=np.where(water.date.dt.month<3,'Kristin','Bruna–Charles');water['relative_day']=[(d-pd.Timestamp(events[e])).days for d,e in zip(water.date,water.event)];water.to_csv(R/'hydraulic_with_source.csv',index=False)
ws=water.groupby('week').agg(inflow_excl_mini_sum_rounded=('inflow_excluding_mini_gwh','sum'),discharge_sum_rounded=('discharges_gwh','sum'),storage_end=('stored_energy_gwh','last')).join(week.set_index('week')[['discharges_reported_gwh','storage_gwh','inflow_total_gwh','inflow_mini_gwh']]);assert (ws.storage_end==ws.storage_gwh).all();ws['discharge_rounding_diff']=ws.discharge_sum_rounded-ws.discharges_reported_gwh;ws.to_csv(R/'hydraulic_audit.csv')
fig,axs=plt.subplots(2,2,figsize=(11.8,6.8),layout='constrained',sharex='col')
for j,(name,g) in enumerate(water[water.relative_day.between(-6,7)].groupby('event',sort=False)):
 ax=axs[0,j];q=axs[1,j];x=g.relative_day.to_numpy();ax.plot(x,g.stored_energy_gwh/1000,c=C['hydro_total'],marker='o',ms=4,lw=2);ax.set_ylim(0,3.35);ax.set_ylabel('Stored energy (TWh)');ax.set_title(name);ax.grid(axis='y',alpha=.2);ax.axvline(0,color='#687784',ls='--',lw=1);q.bar(x-.18,g.inflow_excluding_mini_gwh,.36,color='#3c79b6',label='Inflow excluding mini-hydro');q.bar(x+.18,g.discharges_gwh,.36,color='#c57152',label='Reported discharges');q.axvline(0,color='#687784',ls='--',lw=1);q.set_ylim(0,225);q.set_ylabel('Energy equivalent (GWh)');q.set_xticks(np.arange(-6,8,2));q.set_xlabel('Days relative to storm day');q.grid(axis='y',alpha=.2)
axs[1,0].legend(frameon=False,fontsize=8,loc='upper right');fig.suptitle('Contrasting reservoir conditions and post-event water availability',fontsize=14,fontweight='bold');save(fig,'04_reservoirs')
fig,axs=plt.subplots(2,1,figsize=(12,6.2),layout='constrained')
for ax,(name,g) in zip(axs,h.groupby('event',sort=False)):
 x=g.index;ax.plot(x,flow.loc[x,'ren_net_mw']/1000,label='REN net exchange',lw=1.6,c=C['net_import']);ax.plot(x,flow.loc[x,'physical_net_mw']/1000,label='Energy-Charts physical flow (Spain)',lw=1.2,c=C['hydro_total'],ls='--');ax.axhline(0,c='#687784',lw=.8);ax.set_ylim(-4,5);ax.set_ylabel('Net import (GW)');ax.set_title(name);ax.grid(axis='y',alpha=.2);ax.xaxis.set_major_locator(mdates.DayLocator());ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'));t=pd.Timestamp(events[name]);ax.axvspan(t,t+pd.Timedelta(days=1),color='#586879',alpha=.09)
axs[0].legend(frameon=False,loc='upper left',ncol=2,fontsize=9);fig.suptitle('Net exchange and physical flows across the Iberian border',fontsize=14,fontweight='bold');save(fig,'05_crossborder')
print('\nREFERENCE SENSITIVITY\n',cs.round(4).to_string(index=False));print('\nCROSS-SOURCE DAILY\n',pdly.round(3).to_string());print('\nPHYSICAL WINDOW\n',pdly.groupby(pdly.index.month)[['physical_net_gwh','inflow_gwh','outflow_gwh','ren_intraday_net_gwh','ren_daily_net_gwh']].sum().round(3).to_string());print('Cross-provider hourly MAE MW:',flow.difference_mw.abs().mean(),'Pearson',flow.corr().iloc[0,1]);print('\nHYDRAULIC AUDIT\n',ws.to_string());print('\nWEEKLY HYDRO\n',week.drop(columns='source').to_string(index=False))
