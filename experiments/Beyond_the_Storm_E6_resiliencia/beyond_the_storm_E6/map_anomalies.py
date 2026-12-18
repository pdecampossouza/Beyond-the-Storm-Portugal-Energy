"""Draw maps using the supplied official CAOP 2025 continental GPKG ZIP.
Usage: python map_anomalies.py /path/to/CAOP_Continente_2025-gpkg.zip
"""
from pathlib import Path
import sys, tempfile, zipfile
import pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Patch
P=Path(__file__).resolve().parent
caop=Path(sys.argv[1]) if len(sys.argv)>1 else P.parent/'CAOP_Continente_2025-gpkg.zip'
with tempfile.TemporaryDirectory() as t:
    with zipfile.ZipFile(caop) as z:
        name=next(n for n in z.namelist() if n.endswith('.gpkg'));z.extract(name,t)
    g=gpd.read_file(Path(t)/name,layer='cont_municipios')
g['dtmn']=g.dtmn.astype(str).str.zfill(4); assert len(g)==278 and g.dtmn.is_unique
cap=pd.read_csv(P/'data/municipal_capacity_2025.csv',dtype={'dtmn':str})[['dtmn','initial_calamity']]
g=g.merge(cap,on='dtmn',validate='one_to_one');assert len(g)==278
q=pd.read_csv(P/'results/municipal_growth_anomalies_2026.csv',dtype={'dtmn':str}); q=q[q.voltage.eq('MV/HV/EHV')]
fig,axs=plt.subplots(1,3,figsize=(11.6,7.8));fig.subplots_adjust(left=.03,right=.96,top=.82,bottom=.235,wspace=.02)
fig.suptitle('Regional consumption anomalies after Kristin',fontsize=18,fontweight='bold',y=.965)
fig.text(.5,.91,'Medium, high and extra-high voltage | 2026 year-on-year change minus local historical median',ha='center',fontsize=11)
fig.text(.5,.875,'Monthly electricity consumption per day; no inference of physical outage or industrial sector',ha='center',fontsize=9.5,color='#555')
extent=g.total_bounds;g.geometry=g.geometry.simplify(120,preserve_topology=True);outline=g[g.initial_calamity].dissolve();norm=TwoSlopeNorm(vmin=-30,vcenter=0,vmax=30);cmap='RdBu';
for ax,month,name in zip(axs,['2026-02','2026-03','2026-07'],['February','March','July']):
    p=g.merge(q[q.month.eq(month)][['dtmn','growth_anomaly_pp']],on='dtmn',how='left',validate='one_to_one');p.plot(ax=ax,column='growth_anomaly_pp',cmap=cmap,norm=norm,linewidth=.2,edgecolor='#a0a0a0',missing_kwds={'color':'#d7d7d7','hatch':'///'});outline.boundary.plot(ax=ax,color='#b56e28',lw=1.1);ax.set_title(name,fontsize=12,fontweight='bold');ax.set_xlim(extent[0]-4000,extent[2]+4000);ax.set_ylim(extent[1]-4000,extent[3]+4000);ax.set_aspect('equal');ax.axis('off')
ax=axs[0];xx=extent[0]+13000;y=extent[1]+9000;ax.plot([xx,xx+50000],[y,y],color='#263238',lw=2);ax.text(xx+25000,y+7000,'50 km',ha='center',fontsize=8);ax.annotate('N',xy=(extent[2]-11000,extent[3]-9000),xytext=(extent[2]-11000,extent[3]-41000),ha='center',fontsize=9,arrowprops={'arrowstyle':'-|>','color':'#263238','lw':1.2})
cax=fig.add_axes([.25,.16,.50,.022]);cb=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),cax=cax,orientation='horizontal',extend='both');cb.set_label('Growth anomaly (percentage points); scale capped at ±30 pp',fontsize=10)
fig.legend(handles=[Patch(facecolor='none',edgecolor='#b56e28',label='Initial calamity designation'),Patch(facecolor='#d7d7d7',hatch='///',label='Excluded / incomplete history')],loc='lower center',bbox_to_anchor=(.5,.065),ncol=2,frameon=False,fontsize=9)
fig.text(.5,.025,'Sources: E-REDES monthly snapshot (2020–Jul 2026), DGT CAOP 2025; historical median 2022–2025.',ha='center',fontsize=8.5,color='#555')
fig.savefig(P/'figures/05_municipal_recovery_maps.png',dpi=220,bbox_inches='tight',facecolor='white');fig.savefig(P/'figures/05_municipal_recovery_maps.svg',bbox_inches='tight',facecolor='white')
