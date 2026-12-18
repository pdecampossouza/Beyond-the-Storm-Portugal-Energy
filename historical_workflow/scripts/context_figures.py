from pathlib import Path
import argparse, tempfile, zipfile
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import ListedColormap, BoundaryNorm, Normalize
from matplotlib.patches import Patch
from matplotlib.cm import ScalarMappable

P=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('caop_zip',type=Path);args=parser.parse_args()
F=P/'figures';F.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
with tempfile.TemporaryDirectory() as t:
    with zipfile.ZipFile(args.caop_zip) as z:
        name=next(n for n in z.namelist() if n.endswith('.gpkg'));z.extract(name,t)
    geo=gpd.read_file(Path(t)/name,layer='cont_municipios').to_crs(3763)
geo['dtmn']=geo.dtmn.astype(str).str.zfill(4)
assert len(geo)==278 and geo.dtmn.is_unique
cap=pd.read_csv(P/'data/municipal_capacity_2025.csv',dtype={'dtmn':str})
assert cap.dtmn.is_unique and set(geo.dtmn)==set(cap.dtmn)
geo=geo[['dtmn','geometry']].merge(cap,on='dtmn',validate='1:1')
geo.geometry=geo.geometry.simplify(120,preserve_topology=True)
x0,y0,x1,y1=geo.total_bounds

def map_axes(ax):
    ax.set_xlim(x0-12000,x1+12000);ax.set_ylim(y0-8000,y1+8000);ax.set_aspect('equal');ax.axis('off')

def save(fig,stem):
    for ext in ['png','pdf','svg']:
        fig.savefig(F/f'{stem}.{ext}',dpi=300,bbox_inches='tight',pad_inches=.05)
    plt.close(fig)

# Figure 1: purely contextual capacity inventory, no outcome layer.
tech=['Hydropower','Wind','Solar PV','Thermal']
bounds=[0,1e-8,1,10,50,100,250,500,1000,2500,10000]
labels=['0','>0 to <1','1 to <10','10 to <50','50 to <100','100 to <250','250 to <500','500 to <1,000','1,000 to <2,500','>=2,500']
colors=['#f1f3f5','#dceaf2','#c6dce9','#9dc6db','#6fa9cd','#468ab9','#286ca1','#165280','#123a62','#0b2545']
cmap=ListedColormap(colors);norm=BoundaryNorm(bounds,cmap.N,clip=True)
fig,axs=plt.subplots(1,4,figsize=(11.5,6.1));fig.subplots_adjust(left=.01,right=.99,top=.88,bottom=.18,wspace=.02)
for i,(ax,k) in enumerate(zip(axs,tech)):
    geo.plot(ax=ax,column=k,cmap=cmap,norm=norm,edgecolor='#84929d',linewidth=.24);map_axes(ax)
    ax.set_title(f'({chr(97+i)}) {k}\n{geo[k].sum()/1000:.2f} GW',fontsize=12,fontweight='semibold',pad=6)
axs[0].annotate('N',xy=(x1-10000,y1-11000),xytext=(x1-10000,y1-44000),ha='center',arrowprops={'arrowstyle':'-|>','color':'#263238','lw':1.2})
xx=x0+15000;yy=y0+15000;axs[0].plot([xx,xx+50000],[yy,yy],color='#263238',lw=2);axs[0].text(xx+25000,yy+10000,'50 km',ha='center',fontsize=9)
fig.legend(handles=[Patch(facecolor=c,edgecolor='#a7b3bd',label=l) for c,l in zip(colors,labels)],loc='lower center',bbox_to_anchor=(.5,.025),ncol=5,frameon=False,title='Municipal installed capacity (MW; common classes)',fontsize=9,title_fontsize=10)
save(fig,'fig01_capacity_geography')

# Figure 2: selected historical load (not an uninterrupted national series) and municipal monthly billed energy.
d=pd.read_csv(P/'data/energy_daily.csv',parse_dates=['date']);assert len(d)==452 and d.date.is_unique
m=pd.read_csv(P/'data/municipality_month_voltage.csv',dtype={'dtmn':str});m['month']=pd.to_datetime(m.data+'-01');m['voltage']=m.nivel_de_tensao.map({'Baixa Tensão':'Low voltage','Muito Alta, Alta e Média Tensões':'MV/HV/EHV'})
assert m.voltage.notna().all();months=sorted(m.month.unique());assert len(months)==69
# Fixed positive complete panel, in agreement with E6.
counts=m.loc[m.energia_ativa_kwh>0].groupby(['voltage','dtmn']).month.nunique();valid=counts[counts==len(months)].reset_index()[['voltage','dtmn']]
m=m.merge(valid,on=['voltage','dtmn'],validate='m:1');agg=m.groupby(['month','voltage']).energia_ativa_kwh.sum().unstack()/1e9
assert len(agg)==69
print('panel municipalities',valid.groupby('voltage').dtmn.nunique().to_dict(), 'total rows',len(m))
agg.to_csv(P/'data/context_monthly_voltage_twh.csv')
fig=plt.figure(figsize=(10.5,7.5),layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[1,1.08]);ax=fig.add_subplot(gs[0,:]);a=fig.add_subplot(gs[1,0]);b=fig.add_subplot(gs[1,1])
for col,c in [('Low voltage','#2c7fb8'),('MV/HV/EHV','#bc6c3e')]:ax.plot(agg.index,agg[col],label=col,color=c,lw=1.8)
ax.set_title('(a) Monthly billed electricity in the fixed municipal panel',loc='left',fontweight='semibold');ax.set_ylabel('Energy (TWh/month)');ax.xaxis.set_major_locator(mdates.YearLocator());ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'));ax.grid(axis='y',alpha=.2);ax.legend(loc='upper left',ncol=2,frameon=False);ax.set_xlim(agg.index[0],agg.index[-1]);ax.axvline(pd.Timestamp('2026-01-28'),ls='--',color='#6b7280',lw=1);ax.text(pd.Timestamp('2026-01-28'),ax.get_ylim()[0]+.03,'Kristin',rotation=90,va='bottom',ha='right',fontsize=9,color='#4b5563')
for ax,mos,title,win,xt in [(a,[1,2],'(b) January–February',('2000-01-25','2000-01-30'),['Jan 1','Jan 15','Feb 1','Feb 15','Feb 29']),(b,[11,12],'(c) November–December',('2000-11-07','2000-11-12'),['Nov 1','Nov 15','Dec 1','Dec 15','Dec 31'])]:
    sub=d[d.date.dt.month.isin(mos)].copy();sub['cal']=sub.date.map(lambda x:x.replace(year=2000))
    for year,c in [(2023,'#9aa4ab'),(2024,'#758791'),(2025,'#4e6778'),(2026,'#b85c36')]:
        q=sub[sub.date.dt.year==year];ax.plot(q.cal,q.load_mwh/1000,lw=2 if year==2026 else 1.1,color=c,alpha=1 if year==2026 else .8,label=str(year))
    ax.axvspan(pd.Timestamp(win[0]),pd.Timestamp(win[1])+pd.Timedelta(days=1),color='#e4b996',alpha=.28);ax.set_title(title,loc='left',fontweight='semibold');ax.set_ylabel('Daily load (GWh)');ax.set_ylim(100,205);ax.grid(axis='y',alpha=.2);ax.set_xticks(pd.to_datetime([f'2000-{x}' for x in (['01-01','01-15','02-01','02-15','02-29'] if mos[0]==1 else ['11-01','11-15','12-01','12-15','12-31'])]),xt,fontsize=9);ax.set_xlim(pd.Timestamp(f'2000-{mos[0]:02d}-01'),pd.Timestamp(f'2000-{mos[1]:02d}-'+('29' if mos[1]==2 else '31')))
b.legend(ncol=2,frameon=False,loc='lower right',fontsize=9)
save(fig,'fig02_historical_consumption')

# Figure 3: event meteorological context, fixed common physical scales, not an outcome or storm-specific loss map.
w=pd.read_csv(P/'data/municipal_weather_capacity.csv',dtype={'dtmn':str});assert set(w.event)=={'Jan','Nov'}
assert w.groupby('event').dtmn.nunique().eq(278).all()
fig,axs=plt.subplots(1,4,figsize=(11.5,6));fig.subplots_adjust(left=.01,right=.99,top=.88,bottom=.17,wspace=.04)
features=[('gust_kmh','Maximum gust (km/h)','Oranges'),('precip_mm','Accumulated rain (mm)','Blues')]
for j,(feat,label,col) in enumerate(features):
    vmax=np.ceil(w[feat].max()/25)*25;norm=Normalize(0,vmax)
    for i,ev in enumerate(['Jan','Nov']):
        ax=axs[2*j+i];z=geo[['dtmn','geometry','initial_calamity']].merge(w.loc[w.event==ev,['dtmn',feat]],on='dtmn',validate='1:1');z.plot(ax=ax,column=feat,cmap=col,norm=norm,edgecolor='#85929a',linewidth=.20);map_axes(ax)
        if ev=='Jan':z.loc[z.initial_calamity].dissolve().boundary.plot(ax=ax,color='#273343',linewidth=.75)
        ax.set_title(f'({chr(97+2*j+i)}) '+('25–30 Jan' if ev=='Jan' else '7–12 Nov')+'\n'+('Wind gust' if j==0 else 'Rainfall'),fontsize=11,fontweight='semibold')
    cax=fig.add_axes([.055+j*.5,.09,.39,.025]);cb=fig.colorbar(ScalarMappable(norm=norm,cmap=col),cax=cax,orientation='horizontal');cb.set_label(label,fontsize=10)
save(fig,'fig03_event_context')
print('maps generated, totals',geo[tech].sum().round(3).to_dict())
