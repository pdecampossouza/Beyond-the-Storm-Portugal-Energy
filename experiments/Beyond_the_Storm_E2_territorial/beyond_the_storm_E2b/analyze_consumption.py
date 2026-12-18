"""E2b: audit and compare municipal billed electricity by voltage.
Inputs: original E-REDES ZIP, E2a municipal_capacity_2025.csv, original CAOP ZIP.
No imputation; retain signed corrections; no causal claims.
"""
import argparse, pathlib, zipfile, hashlib, json, tempfile
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Patch

LOW='Baixa Tensão'; HIGH='Muito Alta, Alta e Média Tensões'
LABEL={LOW:'Low voltage',HIGH:'Medium / high / very high voltage'}
COLORS={True:'#c05e32',False:'#276a9d'}

def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--inputs',default='/mnt/data');p.add_argument('--capacity',default='/mnt/data/beyond_the_storm_E2/municipal_capacity_2025.csv');p.add_argument('--output',default=str(pathlib.Path(__file__).parent));a=p.parse_args();root=pathlib.Path(a.inputs);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
 zp=root/'E_REDES_Coleta_e_Diagnostico_v1 1.zip';caop=root/'CAOP_Continente_2025-gpkg.zip';cp=pathlib.Path(a.capacity)
 m=pd.read_csv(cp,dtype={'dtmn':str});m.dtmn=m.dtmn.str.zfill(4);assert m.dtmn.is_unique and len(m)==278 and m.initial_calamity.sum()==59
 with zipfile.ZipFile(zp) as z:
  member=next(n for n in z.namelist() if '/3-consumos-faturados-por-municipio-ultimos-10-anos/dados.csv' in n)
  df=pd.read_csv(z.open(member),sep=';',dtype={'coddistritoconcelho':str,'coddistritoconcelhofreguesia':str,'coddistrito':str});meta=z.read(member.replace('dados.csv','metadados_antes.json'));(out/'source_metadata.json').write_bytes(meta)
 assert df.energia_ativa_kwh.notna().all() and not df.duplicated(['data','coddistritoconcelhofreguesia','nivel_de_tensao']).any()
 assert set(df.nivel_de_tensao)=={LOW,HIGH};valid=df.coddistritoconcelho.isin(m.dtmn);assert set(df.loc[~valid,'coddistritoconcelho'])=={f'{i:02}--' for i in range(1,19)}
 d=df.loc[valid].merge(m[['dtmn','municipio','initial_calamity']],left_on='coddistritoconcelho',right_on='dtmn',validate='m:1');assert set(d.dtmn)==set(m.dtmn)
 d['positive_kwh']=d.energia_ativa_kwh.clip(lower=0)
 panel=d.groupby(['data','dtmn','municipio','initial_calamity','nivel_de_tensao'],as_index=False)[['energia_ativa_kwh','positive_kwh']].sum()
 panel.to_csv(out/'municipality_month_voltage.csv',index=False)
 coverage=panel.groupby(['data','initial_calamity','nivel_de_tensao']).dtmn.nunique().rename('municipalities_with_records').reset_index();coverage.to_csv(out/'coverage.csv',index=False)
 # Main: all recorded, allocated values. Sensitivity: matched municipality pairs and positive-only raw values.
 res=[]; detail=[]
 for mo in range(1,8):
  pre=f'2025-{mo:02}';post=f'2026-{mo:02}'
  for v in [LOW,HIGH]:
   for group in [True,False]:
    p=panel[(panel.initial_calamity==group)&(panel.nivel_de_tensao==v)]
    h=p[p.data.isin([pre,post])].pivot(index='dtmn',columns='data',values='energia_ativa_kwh').reindex(columns=[pre,post]);balanced=h.dropna()
    pp=p.groupby('data').positive_kwh.sum();old=h[pre].sum();new=h[post].sum()
    res.append(dict(month=mo,initial_calamity=group,voltage=v,baseline_GWh=old/1e6,event_GWh=new/1e6,change_GWh=(new-old)/1e6,yoy_pct=100*(new/old-1),matched_municipalities=len(balanced),matched_yoy_pct=100*(balanced[post].sum()/balanced[pre].sum()-1),positive_only_yoy_pct=100*(pp[post]/pp[pre]-1),pre_municipalities=h[pre].count(),post_municipalities=h[post].count()))
    for code,r in h.iterrows():
     detail.append(dict(month=mo,dtmn=code,voltage=v,initial_calamity=group,baseline_GWh=r[pre]/1e6,event_GWh=r[post]/1e6,yoy_pct=100*(r[post]/r[pre]-1) if r[pre]>0 and pd.notna(r[post]) else np.nan))
 res=pd.DataFrame(res);det=pd.DataFrame(detail);res.to_csv(out/'homologous_group_comparison.csv',index=False);det.to_csv(out/'homologous_municipal_comparison.csv',index=False)
 # Descriptive historical check: February year-on-year change in daily-average billed GWh.
 # No inference, and the 2026 legal footprint is projected backwards for all years.
 hist=panel[panel.data.str.endswith('-02')].groupby(['data','initial_calamity','nivel_de_tensao'],as_index=False).energia_ativa_kwh.sum();hist['days']=pd.to_datetime(hist.data+'-01').dt.days_in_month;hist['GWh_per_day']=hist.energia_ativa_kwh/1e6/hist.days;hist=hist.sort_values('data');hist['yoy_daily_pct']=hist.groupby(['initial_calamity','nivel_de_tensao']).GWh_per_day.pct_change()*100;hist.to_csv(out/'february_historical_check.csv',index=False)
 # Chart two separate voltage categories; color encodes legal designation, not causal exposure.
 for v,stem in [(HIGH,'higher_voltage_yoy'),(LOW,'low_voltage_yoy')]:
  fig,ax=plt.subplots(figsize=(8.6,4.7));fig.subplots_adjust(left=.11,right=.96,bottom=.22,top=.81)
  for group,label in [(True,'Initial calamity municipalities (59)'),(False,'Other municipalities (219)')]:
   r=res[(res.voltage==v)&(res.initial_calamity==group)];ax.plot(r.month,r.yoy_pct,color=COLORS[group],label=label,marker='o',lw=2.2);r2=r[r.month==2].iloc[0];ax.annotate(f'{r2.yoy_pct:+.1f}%',(2,r2.yoy_pct),xytext=(-8,10 if group else -17),textcoords='offset points',color=COLORS[group],fontsize=10)
  ax.margins(y=.17);ax.axhline(0,color='#68727b',lw=1);ax.set_xticks(range(1,8),['Jan','Feb','Mar','Apr','May','Jun','Jul']);ax.set_ylabel('Year-on-year change (%)');ax.grid(axis='y',alpha=.2);ax.spines[['top','right']].set_visible(False);ax.legend(loc='upper center',bbox_to_anchor=(.5,1.20),ncol=2,frameon=False,fontsize=9);fig.suptitle(LABEL[v]+' | billed electricity',fontsize=15,fontweight='bold',y=.975);fig.text(.11,.105,'2026 vs same month in 2025; municipal sums, signed corrections retained.',fontsize=9);fig.text(.11,.065,'Other municipalities are not an unaffected control group. Monthly data cannot resolve outage timing.',fontsize=9,color='#555555');fig.savefig(out/(stem+'.png'),dpi=240,bbox_inches='tight');fig.savefig(out/(stem+'.svg'),bbox_inches='tight');plt.close(fig)
 # Map absolute and relative change: relative only where >=1 GWh baseline (transparent threshold, sensitivity in CSV).
 with tempfile.TemporaryDirectory() as t:
  with zipfile.ZipFile(caop) as z:
   name=next(n for n in z.namelist() if n.endswith('.gpkg'));z.extract(name,t)
  g=gpd.read_file(pathlib.Path(t)/name,layer='cont_municipios')
 g.dtmn=g.dtmn.astype(str).str.zfill(4);g=g.merge(m[['dtmn','initial_calamity']],on='dtmn',validate='1:1');outline=g[g.initial_calamity].dissolve();outline.geometry=outline.geometry.simplify(120,preserve_topology=True);g.geometry=g.geometry.simplify(120,preserve_topology=True);feb=det[(det.month==2)&(det.voltage==HIGH)].copy();g=g.merge(feb[['dtmn','baseline_GWh','event_GWh','yoy_pct']],on='dtmn',how='left',validate='1:1');g['delta_GWh']=g.event_GWh-g.baseline_GWh;g['pct_plot']=g.yoy_pct.where(g.baseline_GWh>=1)
 fig,axs=plt.subplots(1,2,figsize=(8.6,8.7));fig.subplots_adjust(left=.07,right=.95,top=.84,bottom=.20,wspace=.10);fig.suptitle('February 2026 | Municipal consumption changes',fontsize=16,fontweight='bold',y=.975);fig.text(.5,.935,'Medium, high and very high voltage; February 2025 reference',ha='center',fontsize=10)
 for ax,col,lab,limit in zip(axs,['delta_GWh','pct_plot'],['(a) Absolute change (GWh)','(b) Relative change (%)'],[max(abs(g.delta_GWh.min()),abs(g.delta_GWh.max())),40]):
  norm=TwoSlopeNorm(vmin=-limit,vcenter=0,vmax=limit);g.plot(ax=ax,column=col,cmap='RdBu',norm=norm,edgecolor='#89949b',linewidth=.18,missing_kwds={'color':'#e0e0e0'});outline.boundary.plot(ax=ax,color='#cf742d',linewidth=1.1);ax.set_aspect('equal');ax.axis('off');ax.set_title(lab,fontsize=11,fontweight='bold');sm=plt.cm.ScalarMappable(norm=norm,cmap='RdBu');cb=fig.colorbar(sm,ax=ax,orientation='horizontal',fraction=.05,pad=.025,shrink=.82,extend='both' if col=='pct_plot' else 'neither');cb.ax.tick_params(labelsize=8)
 fig.legend(handles=[Patch(facecolor='#e0e0e0',label='Not plotted: missing or baseline <1 GWh (relative map)'),Patch(facecolor='none',edgecolor='#cf742d',label='Initial calamity boundary')],loc='lower center',bbox_to_anchor=(.5,.115),frameon=False,fontsize=9);fig.text(.5,.073,'Red: decrease; blue: increase. Relative colors clipped at ±40%; full values in CSV.',ha='center',fontsize=9);fig.text(.5,.043,'Source: E-REDES Open Data snapshot 14 Nov 2026; DGT CAOP 2025; RCM 15-B/2026.',ha='center',fontsize=8.5);fig.savefig(out/'february_municipal_change.png',dpi=220,bbox_inches='tight');fig.savefig(out/'february_municipal_change.svg',bbox_inches='tight');plt.close(fig)
 other=df.loc[~valid];audit=dict(rows=len(df),month_min=df.data.min(),month_max=df.data.max(),months=int(df.data.nunique()),mapped_codes=int(d.dtmn.nunique()),mapped_municipality_months=int(panel.drop_duplicates(['data','dtmn']).shape[0]),observed_voltage_cells=len(panel),missing_voltage_cells=278*69*2-len(panel),excluded_district_rows=int((~valid).sum()),excluded_district_GWh=float(other.energia_ativa_kwh.sum()/1e6),excluded_share_pct=float(100*other.energia_ativa_kwh.sum()/df.energia_ativa_kwh.sum()),negative_rows=int((df.energia_ativa_kwh<0).sum()),negative_GWh=float(df.loc[df.energia_ativa_kwh<0,'energia_ativa_kwh'].sum()/1e6),max_matched_sensitivity_pp=float(abs(res.yoy_pct-res.matched_yoy_pct).max()),max_positive_only_sensitivity_pp=float(abs(res.yoy_pct-res.positive_only_yoy_pct).max()),feb_high_pct_map_valid=int(g.pct_plot.notna().sum()),feb_high_abs_map_valid=int(g.delta_GWh.notna().sum()),sources={zp.name:sha(zp),caop.name:sha(caop),cp.name:sha(cp)},dataset_member=member)
 (out/'audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2));print(res.to_string(index=False));print('largest changes February high voltage',g[['municipio','initial_calamity','baseline_GWh','event_GWh','delta_GWh','yoy_pct']].sort_values('delta_GWh').head(12).to_string(index=False))
if __name__=='__main__':main()
