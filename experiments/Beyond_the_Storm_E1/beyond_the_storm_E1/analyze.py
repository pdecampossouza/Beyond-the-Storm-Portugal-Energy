from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

ROOT=Path(__file__).resolve().parent
FIG=ROOT/'figures'; OUT=ROOT/'results'
FIG.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
d=pd.read_csv(ROOT/'data/ren_monthly.csv')
assert d.period.is_unique
assert len(d)==18
assert d.drop(columns=['period','source_date']).notna().all().all()
d['year']=d.period.str[:4].astype(int)
d['month']=d.period.str[5:].astype(int)
d['days']=pd.to_datetime(d.period+'-01').dt.days_in_month
d['source_url']=d.source_date.map(lambda s: 'https://datahub.ren.pt/pt/eletricidade/balanco-mensal/?date='+s if s!='2026-11-30' else 'https://datahub.ren.pt/eletricidade/balanco-mensal/')
d['balance_residual']=d.total_generation+d.net_import-d.storage_charge-d.consumption
d['generation_residual']=d.total_generation-d.renewable-d.nonrenewable-d.storage_discharge
d['renewable_residual']=d.renewable-d.hydro_natural-d.wind-d.solar-d.biomass
# Signed net exchange, not gross import dependence or adequacy.
d['net_import_share_pct']=100*d.net_import/d.consumption
assert d.balance_residual.abs().max()<=2, 'Check published rounding or transcription'
assert d.generation_residual.abs().max()<=2, 'Check generation hierarchy'
assert d.renewable_residual.abs().max()<=2, 'Check renewable hierarchy'
d.sort_values('period').to_csv(OUT/'monthly_audit.csv',index=False)
q=d[d.month.isin([1,2,3])].copy()
assert q.groupby('year').month.nunique().eq(3).all()
cols=['total_generation','renewable','hydro_natural','wind','solar','biomass','nonrenewable','gas','storage_discharge','storage_charge','net_import','consumption','balance_residual']
s=q.groupby('year')[cols].sum()
s['net_import_share_pct']=100*s.net_import/s.consumption
s['gas_share_pct']=100*s.gas/s.consumption
s['renewable_share_pct']=100*s.renewable/s.consumption
s.to_csv(OUT/'q1_summary.csv')
# Decomposition of signed net imports. Retain the reporting residual explicitly.
a=d[d.year==2025].set_index('month'); b=d[d.year==2026].set_index('month')
common=a.index.intersection(b.index)
a=a.loc[common]; b=b.loc[common]
res=pd.DataFrame({'delta_demand':b.consumption-a.consumption,'minus_delta_generation':a.total_generation-b.total_generation,'delta_storage_charge':b.storage_charge-a.storage_charge,'delta_reporting_residual':b.balance_residual-a.balance_residual,'observed_delta_net_import':b.net_import-a.net_import})
res['reconstructed_delta_net_import']=res.iloc[:,:4].sum(axis=1)
assert (res.reconstructed_delta_net_import==res.observed_delta_net_import).all()
res.to_csv(OUT/'net_import_decomposition.csv')
# Descriptive comparison against 2023-25 monthly means, no causal claims.
base=q[q.year<2026].groupby('month')[cols].mean()
ref=q[q.year==2026].set_index('month')[cols]
(ref-base).to_csv(OUT/'q1_2026_minus_historical_mean.csv')
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','figure.dpi':150,'savefig.dpi':300})

def save(fig, name):
    fig.tight_layout(rect=(0,.06,1,1))
    fig.text(.01,.015,'Source: REN DataHub monthly balances; retrieved 14 Dec 2026. Rounded published values.',fontsize=8,color='#555555')
    for fmt in ['png','svg']:
        fig.savefig(FIG/f'{name}.{fmt}',bbox_inches='tight',pad_inches=.18)
    plt.close(fig)

fig,ax=plt.subplots(figsize=(8,4.7))
years=s.index.to_numpy(); x=np.arange(len(years)); w=.34
ax.bar(x-w/2,s.gas,width=w,label='Gas-fired generation',color='#B56B42')
ax.bar(x+w/2,s.net_import,width=w,label='Net electricity imports',color='#426E9A')
ax.axhline(0,color='#666666',lw=.8); ax.set_xticks(x,years); ax.set_ylabel('Energy (GWh)'); ax.set_title('First-quarter gas generation and net electricity exchange')
for c in ax.containers: ax.bar_label(c,fmt='%.0f',padding=3,fontsize=9)
ax.set_ylim(-450,2950); ax.legend(frameon=False,loc='upper right'); ax.grid(axis='y',alpha=.16)
save(fig,'01_q1_gas_and_net_imports')

fig,ax=plt.subplots(figsize=(8,4.7))
for y,g in d[d.year.isin([2025,2026]) & d.month.isin([1,2,3,4])].groupby('year'):
    g=g.sort_values('month'); ax.plot(g.month,g.net_import,marker='o',lw=2.3,label=str(y))
    for r in g.itertuples(): ax.annotate(f'{r.net_import:+.0f}',(r.month,r.net_import),xytext=(0,8 if y==2026 else -14),textcoords='offset points',ha='center',fontsize=9)
ax.axhline(0,color='#666666',lw=.8); ax.set_xticks([1,2,3,4],['Jan','Feb','Mar','Apr']); ax.set_ylabel('Net import (GWh)'); ax.set_title('Net electricity exchange: from winter to spring'); ax.legend(frameon=False); ax.grid(axis='y',alpha=.16); ax.set_ylim(-420,1220)
save(fig,'02_net_imports_jan_apr')

fig,ax=plt.subplots(figsize=(9,4.9))
r=res.loc[4]; v=r.iloc[:4].to_numpy(dtype=float); starts=np.r_[0,np.cumsum(v)[:-1]]
labels=['Consumption','Lower domestic\ngeneration','Storage\ncharging','Reporting\nresidual','Net import\nchange']
for i,(st,val) in enumerate(zip(starts,v)):
    ax.bar(i,abs(val),bottom=min(st,st+val),width=.62,color='#B56B42' if val>0 else '#426E9A')
    ax.text(i,max(st,st+val)+23,f'{val:+.0f}',ha='center',fontsize=10)
    ax.plot([i+.31,i+1-.31],[st+val,st+val],ls='--',color='#777777',lw=.8)
ax.bar(4,r.observed_delta_net_import,width=.62,color='#277D78'); ax.text(4,r.observed_delta_net_import+23,f'{r.observed_delta_net_import:+.0f}',ha='center',fontsize=10)
ax.set_xticks(range(5),labels); ax.set_ylabel('Change (GWh)'); ax.set_ylim(0,1150); ax.set_title('Accounting decomposition of net imports: April 2026 vs April 2025'); ax.grid(axis='y',alpha=.14)
save(fig,'03_april_net_import_decomposition')

fig,ax=plt.subplots(figsize=(8.5,4.7))
for y,g in q.groupby('year'):
    g=g.sort_values('month'); ax.plot(g.month,g.gas,marker='o',lw=2.6 if y==2026 else 1.6,label=str(y))
ax.set_xticks([1,2,3],['Jan','Feb','Mar']); ax.set_ylabel('Gas-fired generation (GWh)'); ax.set_title('Historical context of gas-fired generation'); ax.legend(frameon=False,ncol=4,loc='upper left'); ax.grid(axis='y',alpha=.16); ax.set_ylim(0,1500)
save(fig,'04_gas_historical')
print('Observations:',len(d),'max balance residual:',d.balance_residual.abs().max(),'max generation residual:',d.generation_residual.abs().max(),'max renewable residual:',d.renewable_residual.abs().max())
print(s[['gas','net_import','consumption','renewable_share_pct','net_import_share_pct']].round(2).to_string())
print(res.to_string())
