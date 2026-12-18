from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
P=Path(__file__).resolve().parent; D=P/'data'; R=P/'results'; F=P/'figures'; R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130,'savefig.dpi':240,'svg.fonttype':'none'})
C={'Kristin':'#a34f35','Charles':'#276b96','affected':'#a34f35','rest':'#276b96','high':'#9e483b','low':'#287c87'}
# National daily balance: previous E4 values remain immutable. No temperature-corrected consumption in E4, so not used in reference analysis.
old=pd.read_csv(D/'ren_daily_e4.csv',parse_dates=['date']); new=pd.read_csv(D/'ren_daily_extended.csv',parse_dates=['date']); assert len(new)==68 and new.date.is_unique
x=pd.concat([old[old.date.dt.year.eq(2026)],new],ignore_index=True).sort_values('date'); assert len(x)==80 and x.date.is_unique
x['balance_residual_gwh']=x.total_generation+x.net_import-x.storage_charge-x.consumption
x['trade_residual_gwh']=x.net_import-x.imports+x.exports
assert x.balance_residual_gwh.abs().max()<=1
x[x.trade_residual_gwh.abs()>1].to_csv(R/"trade_discrepancies.csv",index=False)
x['variable_renewables']=x.wind+x.solar; x['hydro_wind_solar']=x.hydro+x.wind+x.solar
windows={'Kristin':('2026-01-11','2026-01-25','2026-01-28','2026-02-19'),'Charles':('2026-10-24','2026-11-07','2026-11-11','2026-12-02')}
rows=[]; rec=[]; phase=[]
for event,(start,lead,t0,end) in windows.items():
    z=x[x.date.between(start,end)].copy(); assert len(z)==40 and z.date.diff().dropna().dt.days.eq(1).all(); z['event']=event; z['day']=(z.date-pd.Timestamp(t0)).dt.days; z['weekday']=z.date.dt.dayofweek
    pre=z[z.date<pd.Timestamp(lead)].copy(); assert len(pre)==14 and pre.groupby('weekday').size().eq(2).all()
    z['phase']=np.where(z.date<pd.Timestamp(lead),'baseline',np.where(z.day<0,'lead-in',np.where(z.day==0,'event',np.where(z.day<=7,'days 1-7',np.where(z.day<=14,'days 8-14','days 15-21')))))
    z.loc[z.day>21,'phase']='extra day 22'
    for name,b in [('two_weeks',pre),('first_week',pre.iloc[:7]),('last_week',pre.iloc[7:])]:
        ref=b.groupby('weekday').consumption.mean(); z[f'ref_{name}']=z.weekday.map(ref); z[f'dev_{name}']=100*(z.consumption/z[f'ref_{name}']-1)
        q=z[z.day.between(0,21)].copy().reset_index(drop=True); dev=q[f'dev_{name}'].to_numpy(); deficit=np.maximum(q[f'ref_{name}']-q.consumption,0).sum()
        for tol in (5,10):
            for k in (1,3,7):
                ok=np.abs(dev)<=tol; starts=[i for i in range(len(ok)-k+1) if ok[i:i+k].all()]; rec.append({'event':event,'baseline':name,'tolerance_pct':tol,'consecutive_days':k,'first_start_day':int(q.day.iloc[starts[0]]) if starts else np.nan,'confirmation_day':int(q.day.iloc[starts[0]+k-1]) if starts else np.nan,'days_in_band':int(ok.sum()),'signed_deviation_gwh':float((q.consumption-q[f'ref_{name}']).sum()),'positive_shortfall_gwh':float(deficit),'event_day_deviation_pct':dev[0]})
    for ph,g in z.groupby('phase',sort=False):
        phase.append({'event':event,'phase':ph,'days':len(g),'consumption_mean_gwh_day':g.consumption.mean(),'wind_mean':g.wind.mean(),'solar_mean':g.solar.mean(),'hydro_mean':g.hydro.mean(),'gas_mean':g.gas.mean(),'net_import_mean':g.net_import.mean(),'storage_charge_mean':g.storage_charge.mean(),'storage_discharge_mean':g.storage_discharge.mean(),'net_import_share_pct':100*g.net_import.sum()/g.consumption.sum(),'served_load_mean_dev_pct':g.dev_two_weeks.mean(),'balance_resid_max':g.balance_residual_gwh.abs().max()})
    rows.append(z)
national=pd.concat(rows); national.to_csv(R/'national_daily_recovery.csv',index=False); rec=pd.DataFrame(rec); rec.to_csv(R/'normalization_sensitivity.csv',index=False); phase=pd.DataFrame(phase);phase.to_csv(R/'phase_summary.csv',index=False)
# Municipal panel: exact same positive, fully observed municipalities throughout all 69 months, by voltage. No imputed zeros.
p=pd.read_csv(D/'municipality_month_voltage.csv',dtype={'dtmn':str}); p['month']=pd.PeriodIndex(p.data,freq='M'); p['daily_gwh']=p.energia_ativa_kwh/1e6/p.month.dt.days_in_month; assert not p.duplicated(['dtmn','month','nivel_de_tensao']).any()
geo=pd.read_csv(D/'municipal_capacity_2025.csv',dtype={'dtmn':str})[['dtmn','distrito_ilha','nuts3']]; p=p.merge(geo,on='dtmn',validate='many_to_one'); assert len(p)==38225
p['voltage']=np.where(p.nivel_de_tensao.eq('Baixa Tensão'),'LV','MV/HV/EHV'); counts=p.groupby(['voltage','dtmn']).agg(n=('month','nunique'),min_value=('daily_gwh','min')).reset_index(); eligible=counts[counts.n.eq(69)&counts.min_value.gt(0)][['voltage','dtmn']]; p=p.merge(eligible,on=['voltage','dtmn'],validate='many_to_one'); cov=p.groupby(['voltage','initial_calamity']).dtmn.nunique().reset_index(name='municipalities'); cov.to_csv(R/'balanced_panel_coverage.csv',index=False)
p['month']=p.month.astype(str); p=p.sort_values(['voltage','dtmn','month']); p['prev_daily_gwh']=p.groupby(['voltage','dtmn']).daily_gwh.shift(12); p['growth_pct']=100*(p.daily_gwh/p.prev_daily_gwh-1); p['year']=p.month.str[:4].astype(int); p['calendar_month']=p.month.str[5:].astype(int); q=p.dropna(subset=['prev_daily_gwh']).copy()
# Group growth (ratio of sums) and equally weighted median municipality; normalized by days to handle leap years.
def contrasts(d):
    agg=d.groupby(['voltage','month','initial_calamity']).agg(current=('daily_gwh','sum'),previous=('prev_daily_gwh','sum'),median_growth=('growth_pct','median'),n=('dtmn','nunique')).reset_index(); agg['growth']=100*(agg.current/agg.previous-1)
    a=agg[agg.initial_calamity].drop(columns='initial_calamity'); b=agg[~agg.initial_calamity].drop(columns='initial_calamity'); m=a.merge(b,on=['voltage','month'],suffixes=('_affected','_rest'));m['gap_pp']=m.growth_affected-m.growth_rest;m['median_gap_pp']=m.median_growth_affected-m.median_growth_rest; return m
m=contrasts(q); m['year']=m.month.str[:4].astype(int);m['calendar_month']=m.month.str[5:].astype(int)
# subtract historical month-specific group differential, computed only from pre-2026 observations.
ref=m[m.year<2026].groupby(['voltage','calendar_month']).gap_pp.agg(['median','min','max','count']).reset_index().rename(columns={'median':'hist_median_gap','min':'hist_min_gap','max':'hist_max_gap','count':'hist_n'});m=m.merge(ref,on=['voltage','calendar_month'],validate='many_to_one');m['adjusted_gap_pp']=m.gap_pp-m.hist_median_gap;m.to_csv(R/'monthly_group_contrasts.csv',index=False)
# Placebo years: same Feb metric; all months rank is descriptive, not a p-value due to dependence/selection.
rank=[]
for v,g in m.groupby('voltage'):
    t=g[g.month.eq('2026-02')].iloc[0]; h=g[g.year<2026]; feb=h[h.calendar_month.eq(2)]
    rank.append({'voltage':v,'observed_gap_pp':t.gap_pp,'historical_feb_median':feb.gap_pp.median(),'adjusted_gap_pp':t.adjusted_gap_pp,'historical_feb_n':len(feb),'feb_placebos_at_or_below':int(feb.gap_pp.le(t.gap_pp).sum()),'historical_all_months_n':len(h),'historical_all_months_at_or_below':int(h.gap_pp.le(t.gap_pp).sum()),'median_municipality_gap_pp':t.median_gap_pp})
pd.DataFrame(rank).to_csv(R/'placebo_rank.csv',index=False)
# Spatial sensitivity: leave out one district and compare all municipalities with same availability; not inferential CI.
feb=q[q.month.eq('2026-02')]; loo=[]
for d in sorted(feb.distrito_ilha.unique()):
    v=contrasts(feb[feb.distrito_ilha.ne(d)]);v['excluded_district']=d;loo.append(v[['voltage','excluded_district','gap_pp','median_gap_pp']])
loo=pd.concat(loo);loo.to_csv(R/'leave_one_district_out.csv',index=False)
# Remove four most negative affected municipalities in higher voltage, chosen after seeing the data: diagnostic only.
hi=feb[feb.voltage.eq('MV/HV/EHV')].copy();hi['absolute_change_daily_gwh']=hi.daily_gwh-hi.prev_daily_gwh; top=hi[hi.initial_calamity].nsmallest(4,'absolute_change_daily_gwh'); loo4=contrasts(hi[~hi.dtmn.isin(top.dtmn)]);loo4.to_csv(R/'exclude_top_four.csv',index=False);top.to_csv(R/'top_four_municipalities.csv',index=False)
# Per-municipality historical seasonal growth anomaly for mapping/EDA.
refq=q[q.year<2026].groupby(['voltage','dtmn','calendar_month']).growth_pct.median().rename('historical_median_growth').reset_index(); qq=q[q.year.eq(2026)].merge(refq,on=['voltage','dtmn','calendar_month'],validate='many_to_one');qq['growth_anomaly_pp']=qq.growth_pct-qq.historical_median_growth;qq.to_csv(R/'municipal_growth_anomalies_2026.csv',index=False)
# E3 meteorological cluster association, secondary and exploratory; retain profiles' original labels.
met=pd.read_csv(D/'municipal_weather_capacity.csv',dtype={'dtmn':str}); print('E3 events',met.event.unique()); met=met[met.event.astype(str).str.lower().str.contains('jan|kristin')][['dtmn','profile','gust_kmh','rain_anom_mm','solar_deficit_pct']]; assert met.dtmn.is_unique and len(met)==278
w=qq.merge(met,on='dtmn',validate='many_to_one'); w=w[w.calendar_month.eq(2)]; prof=w.groupby(['voltage','profile']).agg(n=('dtmn','size'),median_growth=('growth_pct','median'),median_growth_anomaly=('growth_anomaly_pp','median'),current=('daily_gwh','sum'),prev=('prev_daily_gwh','sum')).reset_index();prof['weighted_growth_pct']=100*(prof.current/prof.prev-1);prof.to_csv(R/'profile_historical_adjustment.csv',index=False)
# Plotting: no visual interpolation of outages; differently scoped reports marked separately.
def save(fig,name):
    fig.savefig(F/(name+'.png'),bbox_inches='tight',facecolor='white');fig.savefig(F/(name+'.svg'),bbox_inches='tight',facecolor='white');plt.close(fig)
fig,axs=plt.subplots(2,2,figsize=(11.4,6.6),sharex='col',layout='constrained')
for i,(event,z) in enumerate(national.groupby('event',sort=False)):
    z=z[z.day.between(-3,22)]; ax=axs[0,i];ax.axhspan(-5,5,color='#b5c8b7',alpha=.3,label='±5% reference band');ax.plot(z.day,z.dev_two_weeks,'o-',ms=3,color=C[event],label='Served consumption');ax.axhline(0,color='#555555',lw=.8);ax.axvline(0,color='#333333',ls='--',lw=1);ax.set_title(event+' — served electricity consumption',loc='left',fontweight='bold');ax.set_ylabel('Deviation from weekday\nreference (%)');ax.set_ylim(-25,20);ax.grid(axis='y',alpha=.2);ax.legend(loc='upper right',fontsize=8)
    a=axs[1,i];o=pd.read_csv(D/'outage_snapshots.csv');o['timestamp']=pd.to_datetime(o.timestamp,format='mixed');o=o[o.event.eq(event)&o.customers.notna()].copy();o['day']=(o.timestamp-pd.Timestamp(windows[event][2])).dt.total_seconds()/86400
    scopes=o.scope.str.contains('critical zones');a.scatter(o.loc[~scopes,'day'],o.loc[~scopes,'customers'],c=C[event],marker='o',label='Continental / reported total');
    if scopes.any(): a.scatter(o.loc[scopes,'day'],o.loc[scopes,'customers'],facecolors='none',edgecolors=C[event],marker='s',label='Critical zones / Kristin')
    a.set_yscale('log');a.set_ylim(1000,1.7e6);a.axvline(0,color='#333333',ls='--',lw=1);a.set_xlabel('Days relative to event');a.set_ylabel('Reported customers without power');a.set_xlim(-3,22.8);a.grid(axis='y',alpha=.2);a.legend(loc='upper right',fontsize=8)
    if event=='Charles':a.text(.04,.12,'Evening: a few hundred (not quantified).\nNo verified time of full restoration.',transform=a.transAxes,fontsize=8)
fig.suptitle('National consumption normalization is not grid restoration',fontsize=15,fontweight='bold');save(fig,'01_national_vs_restoration')
fig,axs=plt.subplots(2,1,figsize=(11,6.9),sharex=True,layout='constrained');months=pd.period_range('2021-11','2026-07',freq='M').astype(str)
for ax,(v,g) in zip(axs,m.groupby('voltage',sort=True)):
    t=pd.to_datetime(g.month+'-01');ax.plot(t,g.gap_pp,color=C['high' if v!='LV' else 'low'],lw=1.5,marker='o',ms=2.7,label='Affected minus remaining: year-on-year change');ax.axhline(0,color='#555',lw=.8);ax.axvline(pd.Timestamp('2026-01-01'),ls='--',color='#333',lw=1);ax.axvspan(pd.Timestamp('2026-01-01'),pd.Timestamp('2026-03-01'),alpha=.13,color='#d1a26d');f=g[g.month.eq('2026-02')].iloc[0];ax.scatter(pd.Timestamp('2026-02-01'),f.gap_pp,s=65,color='#a34f35',zorder=4);ax.annotate(f'{f.gap_pp:+.1f} pp', (pd.Timestamp('2026-02-01'),f.gap_pp),xytext=(-55,12),textcoords='offset points',fontweight='bold');ax.set_title(v,loc='left',fontweight='bold');ax.set_ylabel('Group gap (pp)');ax.grid(axis='y',alpha=.2);ax.legend(loc='upper left',fontsize=8)
axs[-1].set_xlabel('Month');fig.suptitle('Municipal consumption divergence: historical context',fontsize=15,fontweight='bold');save(fig,'02_municipal_historical_gap')
fig,axs=plt.subplots(1,2,figsize=(11,4.6),layout='constrained')
for ax,(v,g) in zip(axs,m[m.calendar_month.eq(2)].groupby('voltage',sort=True)):
    cols=['#9ca8b0' if yr!=2026 else '#a34f35' for yr in g.year];ax.bar(g.year.astype(str),g.gap_pp,color=cols);ax.axhline(0,color='#555',lw=.8);ax.set_title(v,loc='left',fontweight='bold');ax.set_ylabel('Affected − remaining (pp)');ax.grid(axis='y',alpha=.2);ax.set_ylim(-15,12);ax.set_xlabel('February year')
    for i,val in enumerate(g.gap_pp):ax.text(i,val+(.35 if val>=0 else -.35),f'{val:+.1f}',ha='center',va='bottom' if val>=0 else 'top',fontsize=9)
fig.suptitle('February historical placebos: fixed municipal groups',fontsize=14,fontweight='bold');save(fig,'03_february_placebos')
fig,axs=plt.subplots(2,2,figsize=(11.5,6.5),sharex='col',layout='constrained')
for i,(event,z) in enumerate(national.groupby('event',sort=False)):
    ax=axs[0,i];ax.plot(z.day,z.wind,label='Wind',color='#287c87');ax.plot(z.day,z.hydro,label='Natural hydro',color='#276b96');ax.plot(z.day,z.solar,label='Solar',color='#d39b34');ax.set_title(event,loc='left',fontweight='bold');ax.set_ylabel('Daily generation (GWh)');ax.legend(fontsize=8);ax.grid(axis='y',alpha=.2);ax.axvline(0,color='#555',ls='--')
    a=axs[1,i];a.plot(z.day,z.gas,label='Gas',color='#9a553b');a.plot(z.day,z.net_import,label='Net import',color='#756592');a.axhline(0,color='#555',lw=.8);a.axvline(0,color='#555',ls='--');a.set_ylabel('Daily energy (GWh)');a.set_xlabel('Days relative to event');a.grid(axis='y',alpha=.2);a.legend(fontsize=8)
fig.suptitle('Energy mix before and after the storms',fontsize=15,fontweight='bold');save(fig,'04_generation_recovery_context')
# Auditable result printout.
audit={'national_days':len(x),'new_days':len(new),'max_balance_residual_gwh':int(x.balance_residual_gwh.abs().max()),'max_trade_residual_gwh':int(x.trade_residual_gwh.abs().max()),'panel_original_rows':38225,'panel_balanced_rows':len(p),'balanced_groups':cov.to_dict('records'),'source_temperature_corrected_available_days':int(x.temperature_corrected_consumption.notna().sum()),'outage_interpolation':False,'historical_reference_is_causal':False};(R/'audit.json').write_text(json.dumps(audit,indent=2)); print(json.dumps(audit,indent=2));print('\nNATIONAL',rec.query("baseline=='two_weeks' and consecutive_days==3").to_string(index=False));print('\nSENSITIVITY',rec.query("tolerance_pct==5 and consecutive_days==3").to_string(index=False));print('\nPHASES',phase.round(3).to_string(index=False));print('\nPLACEBO',pd.DataFrame(rank).to_string(index=False));print('\n2026 monthly',m[m.year.eq(2026)][['voltage','month','growth_affected','growth_rest','gap_pp','adjusted_gap_pp','median_gap_pp']].round(3).to_string(index=False));print('\nLOO',loo.groupby('voltage').gap_pp.agg(['min','max']));print('\nEXCLUDING FOUR',loo4[['voltage','gap_pp','growth_affected','growth_rest']]);print('\nPROFILES',prof.to_string(index=False))
