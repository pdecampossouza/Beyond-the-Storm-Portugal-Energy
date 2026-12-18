"""Rebuild methodology figures from archived processed data; conceptual examples explicitly synthetic."""
from pathlib import Path
import argparse, tempfile, zipfile
import pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Patch
import matplotlib.dates as mdates
import geopandas as gpd
P=Path(__file__).resolve().parents[1]; F=P/'figures'; D=P/'data'
p=argparse.ArgumentParser(); p.add_argument('caop_zip',type=Path); args=p.parse_args()
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white','axes.spines.top':False,'axes.spines.right':False})
blue='#376e9d'; teal='#248578'; gold='#b98638'; red='#b45c40'; ink='#233746'; light='#edf2f5'; gray='#71808a'
def save(fig,stem):
 for ext in ['pdf','svg','png']: fig.savefig(F/f'{stem}.{ext}',dpi=300,bbox_inches='tight',pad_inches=.08)
 plt.close(fig)
# Figure 4: conceptual flow diagram, actual data and output labels.
fig,ax=plt.subplots(figsize=(11.4,6.1)); ax.set_xlim(0,12); ax.set_ylim(0,7); ax.axis('off')
def box(x,y,w,h,title,body,color):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.035,rounding_size=0.10',fc='white',ec=color,lw=1.35))
 ax.add_patch(FancyBboxPatch((x,y+h-.40),w,.40,boxstyle='round,pad=0.035,rounding_size=0.10',fc=color,ec=color,lw=0))
 ax.text(x+w/2,y+h-.20,title,ha='center',va='center',color='white',fontsize=10.4,fontweight='semibold')
 ax.text(x+w/2,y+(h-.40)/2,body,ha='center',va='center',color=ink,fontsize=9.4,linespacing=1.45)
def arrow(x,y,x2,y2,c=gray): ax.add_patch(FancyArrowPatch((x,y),(x2,y2),arrowstyle='-|>',mutation_scale=12,lw=1.25,color=c))
box(.16,5.55,3.55,1.12,'Meteorology & geography','ERA5 / IPMA; CAOP; DGEG\nWeather fields and installed capacity',blue)
box(4.23,5.55,3.55,1.12,'System operation','REN / Energy-Charts\nGeneration, demand, storage, exchange',teal)
box(8.30,5.55,3.55,1.12,'Electricity service','E-REDES / operator reports\nBilled energy and restoration snapshots',red)
ax.text(6,5.05,'HARMONISATION  |  Date / municipality  •  Units and scope  •  Accounting audits',ha='center',va='center',fontsize=10,fontweight='semibold',color=ink,bbox=dict(fc=light,ec='none',boxstyle='round,pad=.5'))
for x in [1.935,6,10.075]: arrow(x,5.51,x,5.29)
items=[(.15,blue,'1  Spatial exposure','Weather-only profiles\nCapacity shares by technology'),(3.13,teal,'2  Generation','Capacity-weighted references\nWeather-conditioned residuals'),(6.11,gold,'3  Flexibility','Hourly overlap and lags\nHydraulic state / exchange'),(9.09,red,'4  Recovery','National normalisation\nMunicipal growth / service')]
for x,c,t,b in items:
 box(x,2.95,2.76,1.42,t,b,c);arrow(x+1.38,4.76,x+1.38,4.42)
 ax.text(x+1.38,2.65,'Diagnostic, not causal',ha='center',va='center',fontsize=8.3,color=gray)
 arrow(x+1.38,2.44,x+1.38,2.14)
ax.add_patch(FancyBboxPatch((.15,1.27),11.7,.76,boxstyle='round,pad=.04,rounding_size=.09',fc=light,ec=gray,lw=1.0));ax.text(6,1.65,'ROBUSTNESS  |  Historical folds  •  Alternative baselines  •  Spatial sensitivity  •  Block resampling',ha='center',va='center',fontsize=10,fontweight='semibold',color=ink)
arrow(6,1.24,6,.94)
ax.add_patch(FancyBboxPatch((2.3,.16),7.4,.70,boxstyle='round,pad=.04,rounding_size=.09',fc=ink,ec=ink));ax.text(6,.51,'Integrated evidence for resilience and engineering questions',ha='center',va='center',color='white',fontweight='semibold',fontsize=11)
fig.subplots_adjust(left=.01,right=.99,top=.98,bottom=.02);save(fig,'fig04_methodological_framework')
# Figure 5: exact geographic support of the two analyses.
with tempfile.TemporaryDirectory() as t:
 with zipfile.ZipFile(args.caop_zip) as z:
  name=next(n for n in z.namelist() if n.endswith('.gpkg'));z.extract(name,t)
 geo=gpd.read_file(Path(t)/name,layer='cont_municipios').to_crs(3763)
geo.geometry=geo.geometry.simplify(120,preserve_topology=True); bounds=geo.total_bounds
nodes=pd.read_csv(D/'grid_weights.csv'); reps=pd.read_csv(D/'representatives.csv'); assert len(nodes)==123 and len(reps)==16
nodes=gpd.GeoDataFrame(nodes,geometry=gpd.points_from_xy(nodes.longitude,nodes.latitude),crs=4326).to_crs(3763)
reps=gpd.GeoDataFrame(reps,geometry=gpd.points_from_xy(reps.lon,reps.lat),crs=4326).to_crs(3763)
fig,axs=plt.subplots(1,3,figsize=(10.8,6.7));fig.subplots_adjust(left=.01,right=.99,top=.88,bottom=.17,wspace=.04)
for i,(ax,title) in enumerate(zip(axs,['(a) Full ERA5 support\n123 distinct nodes','(b) Wind representatives\n8 capacity-weighted nodes','(c) PV representatives\n8 capacity-weighted nodes'])):
 geo.plot(ax=ax,color='#f2f4f4',edgecolor='#aab4bb',linewidth=.24);nodes.plot(ax=ax,color='#9aabb7',markersize=7,alpha=.72)
 if i:
  col=['','wind_weight','solar_weight'][i];q=reps[reps[col]>0];color=[None,teal,gold][i]
  ax.scatter(q.geometry.x,q.geometry.y,s=q[col]*.18,c=color,alpha=.83,edgecolors='white',linewidth=.65,zorder=3)
 ax.set_title(title,fontsize=11,fontweight='semibold',pad=8);ax.set_xlim(bounds[0]-20000,bounds[2]+20000);ax.set_ylim(bounds[1]-12000,bounds[3]+25000);ax.set_aspect('equal');ax.axis('off')
x0,y0,x1,y1=bounds;axs[0].annotate('N',xy=(x1-5000,y1+8000),xytext=(x1-5000,y1-35000),ha='center',arrowprops=dict(arrowstyle='-|>',color=ink));axs[0].plot([x0+15000,x0+65000],[y0+16000,y0+16000],c=ink,lw=2);axs[0].text(x0+40000,y0+26000,'50 km',ha='center',fontsize=8)
handles=[axs[0].scatter([],[],s=15,c='#9aabb7',label='ERA5 node')]+[axs[1].scatter([],[],s=v*.18,c='#b7c0c6',edgecolors='#6d7e88',linewidth=.5,label=f'{v:,} MW') for v in [250,750,1500]]
fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.05),ncol=4,frameon=False,title='Grid support and assigned capacity per representative (common area scale)',fontsize=9,title_fontsize=10)
save(fig,'fig05_weather_support')
# Figure 6: date splits and historical, archived illustration (not storm results).
fig,(a,b)=plt.subplots(2,1,figsize=(10.8,5.8),gridspec_kw={'height_ratios':[1,1.25]},layout='constrained');a.set_xlim(0,4);a.set_ylim(-.6,2.65)
for i,(train,test) in enumerate([([0],1),([0,1],2),([0,1,2],3)]):
 y=2-i
 for j in train: a.barh(y,.9,left=j+.05,height=.58,color=blue);a.text(j+.5,y,'Train',color='white',ha='center',va='center',fontsize=10,fontweight='semibold')
 a.barh(y,.9,left=test+.05,height=.58,color=gold if i<2 else red);a.text(test+.5,y,'Validate' if i<2 else 'Evaluate',color='white',ha='center',va='center',fontsize=10,fontweight='semibold')
a.set_xticks(np.arange(4)+.5,['2023\n120 days','2024\n121 days','2025\n120 days','2026\n91 days*']);a.set_yticks([2,1,0],['Fold 1','Fold 2','Final fit']);a.tick_params(axis='both',length=0);a.spines[['left','bottom']].set_visible(False);a.set_title('(a) Chronological model fitting and evaluation',loc='left',fontweight='semibold');a.text(4,-.54,'*89 dates in primary scores',ha='right',fontsize=8,color=gray)
v=pd.read_csv(D/'validation_predictions.csv',parse_dates=['date']);q=v[(v.tech=='wind')&(v.model=='Resource shape')&v.date.between('2024-01-01','2024-01-31')].sort_values('date');assert len(q)==31
b.plot(q.date,q.true_hours,color=ink,label='Observed',lw=1.8);b.plot(q.date,q.pred_hours,color=teal,label='Weather-conditioned reference',lw=1.7);b.fill_between(q.date,q.true_hours,q.pred_hours,where=q.true_hours<q.pred_hours,interpolate=True,color=red,alpha=.18,label='Negative residual');b.set_ylim(0,24);b.set_ylabel('Full-load hours per day');b.set_xlim(pd.Timestamp('2024-01-01'),pd.Timestamp('2024-01-31'));b.set_xticks(pd.date_range('2024-01-01','2024-01-31',freq='5D'));b.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'));b.grid(axis='y',alpha=.16);b.legend(frameon=False,ncol=3,loc='upper right',fontsize=9);b.set_title('(b) Archived historical example: wind generation, January 2024',loc='left',fontweight='semibold')
save(fig,'fig06_validation_protocol')
# Figure 7: synthetic explanatory example, based on previously illustrated formulas, no new data.
fig,(a,b)=plt.subplots(1,2,figsize=(11.4,4.7),layout='constrained',gridspec_kw={'width_ratios':[1,1.1]})
a.bar(0,40,width=.66,color=gray);a.bar(1,30,bottom=40,width=.66,color=teal);a.bar(2,15,bottom=55,width=.66,color=red);a.bar(3,55,width=.66,color=blue)
for x,y,t,c in [(0,40,'40',ink),(1,70,'+30',teal),(2,70,'−15',red),(3,55,'55',blue)]:a.text(x,y+2,t,ha='center',fontweight='semibold',color=c)
for x,y in [(0,40),(1,70),(2,55)]:a.plot([x+.33,x+.67],[y,y],ls='--',c=gray,lw=.8)
a.set_xticks(range(4),['Calendar\nreference','Resource-\nassociated','Unexplained\nresidual','Observed']);a.set_ylabel('Illustrative generation (GWh)');a.set_ylim(0,82);a.grid(axis='y',alpha=.14);a.set_axisbelow(True);a.set_title('(a) Reference decomposition',loc='left',fontweight='semibold')
t=np.arange(1,11);loss=np.where((t>=3)&(t<=6),4,0);gain=np.where((t>=5)&(t<=8),4,0);matched=np.minimum(loss,gain)
b.bar(t-.19,loss,width=.37,color=red,alpha=.73,label='Reduction');b.bar(t+.19,gain,width=.37,color=blue,alpha=.73,label='Increase');b.bar(t,matched,width=.34,color=teal,alpha=.92,label='Coincidence');b.set_xticks(t);b.set_ylim(0,5.8);b.set_xlabel('Illustrative hour');b.set_ylabel('Energy per interval (MWh)');b.grid(axis='y',alpha=.15);b.legend(loc='upper left',frameon=False,fontsize=8.5,ncol=3);b.text(5.5,4.62,'Pooled: 16 MWh   |   Simultaneous: 8 MWh',ha='center',fontsize=9.3,color=ink,fontweight='semibold');b.set_title('(b) Timing matters: equal totals, partial overlap',loc='left',fontweight='semibold')
fig.suptitle('SYNTHETIC ILLUSTRATION  •  not storm-event results',fontsize=10,color=gray,fontweight='semibold');save(fig,'fig07_diagnostic_principles')
print('Created four methodology figures in PDF, SVG and PNG.')
