#!/usr/bin/env python3
"""E3 reproducible weather profiles and capacity co-location. No network needed.
Run from package directory: python analyze.py --caop /path/CAOP_Continente_2025-gpkg.zip
The original CAOP is needed only for figures. All analysis uses frozen aggregate CSVs.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse, json, pathlib, tempfile, zipfile, hashlib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.metrics import silhouette_score, adjusted_rand_score
from scipy.stats import spearmanr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm, Normalize
from matplotlib.patches import Patch
import geopandas as gpd

ROOT=pathlib.Path(__file__).resolve().parent
FEATURES=['gust_kmh','rain_anom_mm','solar_deficit_pct']
WEATHER=['precip_mm','gust_kmh','rad_mj_m2','mean_daily_max_wind_kmh']
TECH=['Hydropower','Wind','Solar PV','Thermal']
COLORS=['#335e87','#df9c38','#27948a','#9864a1','#cb6757','#7d8c99']
NAMES={'Jan':'25–30 Jan | Kristin sequence','Nov':'7–12 Nov | Bruna–Charles'}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def get_2026(d, years=(2023,2024,2025)):
    ref=d[d.year.isin(years)].groupby(['event','id'])[WEATHER].median().add_suffix('_ref')
    z=d[d.year==2026].merge(ref,on=['event','id'],validate='one_to_one').copy()
    assert (z.rad_mj_m2_ref>0).all()
    z['rain_anom_mm']=z.precip_mm-z.precip_mm_ref
    z['gust_anom_kmh']=z.gust_kmh-z.gust_kmh_ref
    z['solar_deficit_pct']=100*(1-z.rad_mj_m2/z.rad_mj_m2_ref)
    return z

def cluster(df, seed=42, k=None, robust=False, features=FEATURES):
    sc=(RobustScaler() if robust else StandardScaler()).fit(df[features]);x=sc.transform(df[features]);
    scores=[];models={}
    for ki in ([k] if k else range(2,7)):
        m=KMeans(n_clusters=ki,n_init=50,random_state=seed).fit(x);models[ki]=m
        scores.append((ki,silhouette_score(x,m.labels_),min(np.bincount(m.labels_))))
    if k is None:k=max(scores,key=lambda a:a[1])[0]
    return models[k],sc,x,scores

def sorted_labels(df,model):
    # Label ordering by median peak gust, increasing (not a total risk ranking).
    med=df.assign(_k=model.labels_).groupby('_k').gust_kmh.median().sort_values()
    mapping={int(l):i+1 for i,l in enumerate(med.index)}
    return np.array([mapping[x] for x in model.labels_])

def boot_stability(df,k,ref_labels,n=100):
    rng=np.random.default_rng(20261214);a=[]
    for _ in range(n):
        idx=rng.choice(len(df),len(df),replace=True);sample=df.iloc[idx];sc=StandardScaler().fit(sample[FEATURES]);x=sc.transform(sample[FEATURES]);m=KMeans(n_clusters=k,random_state=int(rng.integers(2**30)),n_init=20).fit(x)
        a.append(adjusted_rand_score(ref_labels,m.predict(sc.transform(df[FEATURES]))))
    return np.array(a)

def save(fig,folder,name):
    fig.savefig(folder/f'{name}.png',dpi=220,bbox_inches='tight',facecolor='white');fig.savefig(folder/f'{name}.svg',bbox_inches='tight',facecolor='white');plt.close(fig)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--caop',type=pathlib.Path,default=None);a=ap.parse_args();out=ROOT/'results';out.mkdir(exist_ok=True);figdir=ROOT/'figures';figdir.mkdir(exist_ok=True)
    d=pd.read_csv(ROOT/'era5_window_aggregates.csv');nodes=pd.read_csv(ROOT/'grid.csv');nodes['id']=nodes.grid_id.str[1:].astype(int);mgrid=pd.read_csv(ROOT/'municipal_grid.csv',dtype={'dtmn':str});cap=pd.read_csv(ROOT/'municipal_capacity_2025.csv',dtype={'dtmn':str});cons=pd.read_csv(ROOT/'homologous_municipal_comparison.csv',dtype={'dtmn':str});
    assert len(d)==984 and not d.duplicated(['event','year','id']).any() and len(nodes)==123 and not d[WEATHER].isna().any().any()
    assert set(d.year)=={2023,2024,2025,2026} and set(d.event)=={'Jan','Nov'}
    assert (d.groupby(['event','year']).id.nunique()==123).all() and (d[WEATHER]>=0).all().all()
    assert len(mgrid)==len(cap)==278 and mgrid.dtmn.is_unique and cap.dtmn.is_unique and set(mgrid.dtmn)==set(cap.dtmn)
    z=get_2026(d).merge(nodes,on='id',validate='many_to_one');full=[];scores=[];stability=[];pooled,sc,x,ks=cluster(z);z['pooled_profile']=sorted_labels(z,pooled)
    for k,s,small in ks:scores.append({'scope':'pooled','k':k,'silhouette':s,'smallest_nodes':small})
    for event,df in z.groupby('event',sort=True):
        df=df.copy();model,sc,x,ks=cluster(df);k=model.n_clusters;df['profile']=sorted_labels(df,model);ref=df.profile
        for ki,s,small in ks:scores.append({'scope':event,'k':ki,'silhouette':s,'smallest_nodes':small})
        boot=boot_stability(df,k,ref);stability.append({'event':event,'test':'node bootstrap (100 fits), descriptive not CI','ARI_median':np.median(boot),'ARI_p10':np.quantile(boot,.1)})
        rm,_,_,_=cluster(df,k=k,robust=True);stability.append({'event':event,'test':'robust scaler, same k','ARI_median':adjusted_rand_score(ref,rm.labels_)})
        ward=AgglomerativeClustering(n_clusters=k,linkage='ward').fit_predict(x);stability.append({'event':event,'test':'Ward, same k','ARI_median':adjusted_rand_score(ref,ward)})
        alt,_,_,_=cluster(df,k=k,features=['gust_anom_kmh','rain_anom_mm','solar_deficit_pct']);stability.append({'event':event,'test':'gust anomaly instead of absolute gust, same k','ARI_median':adjusted_rand_score(ref,alt.labels_)})
        for leave in [2023,2024,2025]:
            yy=get_2026(d,tuple(y for y in [2023,2024,2025] if y!=leave));yy=yy[yy.event==event].set_index('id').loc[df.id].reset_index();mm,_,_,_=cluster(yy,k=k);stability.append({'event':event,'test':f'leave historical year {leave} out, same k','ARI_median':adjusted_rand_score(ref,mm.labels_)})
        full.append(df)
    z=pd.concat(full,ignore_index=True);z.to_csv(out/'node_profiles.csv',index=False);pd.DataFrame(scores).to_csv(out/'cluster_selection.csv',index=False);pd.DataFrame(stability).to_csv(out/'cluster_stability.csv',index=False)
    # Crosswalk capacity only after unsupervised fitting; each municipality receives its nearest node's profile.
    municipal=mgrid.merge(cap.drop(columns=['municipio']),on='dtmn',validate='one_to_one').merge(z,on='grid_id',validate='many_to_many');assert len(municipal)==556 and municipal.groupby('event').dtmn.nunique().eq(278).all()
    municipal.to_csv(out/'municipal_weather_capacity.csv',index=False)
    tab=[];co=[];pools=[]
    for (event,k),df in municipal.groupby(['event','profile']):
        w=z[(z.event==event)&(z.profile==k)];row={'event':event,'profile':k,'nodes':len(w),'municipalities':len(df),'area_share_pct':100*df.area_ha.sum()/cap.area_ha.sum(),'initial_calamity_count':int(df.initial_calamity.sum()) if event=='Jan' else np.nan}
        for v in FEATURES+['precip_mm','gust_anom_kmh','rad_mj_m2']:row[v+'_median_nodes']=w[v].median()
        for t in TECH:
            row[t+'_MW']=df[t].sum();row[t+'_share_pct']=100*df[t].sum()/cap[t].sum()
        tab.append(row)
    tab=pd.DataFrame(tab);tab.to_csv(out/'profile_summary.csv',index=False)
    for event,df in municipal.groupby('event'):
        for k,g in df.groupby('pooled_profile'):
            row={'event':event,'pooled_profile':k,'municipalities':len(g),'nodes':g.grid_id.nunique()}
            row.update({t+'_share_pct':100*g[t].sum()/cap[t].sum() for t in TECH});pools.append(row)
    pd.DataFrame(pools).to_csv(out/'pooled_summary.csv',index=False)
    # January aftermath: paired municipal-billed-consumption comparison by voltage, Feb 2025 vs Feb 2026.
    jj=municipal[municipal.event=='Jan'][['dtmn','profile','grid_id','initial_calamity','gust_kmh','rain_anom_mm','solar_deficit_pct']];feb=cons[cons.month==2].merge(jj.drop(columns='initial_calamity'),on='dtmn',validate='many_to_one');feb.to_csv(out/'february_profile_consumption.csv',index=False)
    for (k,v),df in feb.groupby(['profile','voltage']):
        # use matched source rows only, retain genuine zeros and negative adjustments.
        base=df.baseline_GWh.sum();obs=df.event_GWh.sum();co.append({'profile':k,'voltage':v,'matched_municipalities':len(df),'baseline_GWh':base,'event_GWh':obs,'delta_GWh':obs-base,'yoy_pct':100*(obs/base-1) if base>0 else np.nan})
    co=pd.DataFrame(co);co.to_csv(out/'february_consumption_summary.csv',index=False)
    # Continuous node-level exploratory associations; no p-values (spatially autocorrelated).
    assoc=[]
    for v,df in feb.groupby('voltage'):
        nn=df.groupby('grid_id').agg(base=('baseline_GWh','sum'),obs=('event_GWh','sum'),**{f:(f,'first') for f in FEATURES}).reset_index();nn=nn[nn.base>0].copy();nn['yoy']=100*(nn.obs/nn.base-1)
        for f in FEATURES:assoc.append({'voltage':v,'feature':f,'nodes':len(nn),'spearman_rho_descriptive':spearmanr(nn[f],nn.yoy).statistic})
    pd.DataFrame(assoc).to_csv(out/'exploratory_spearman.csv',index=False)
    # Year comparison: distributions over unique nodes, not 278 duplicated points.
    hist=d.groupby(['event','year'])[WEATHER].agg(['min','median','max']);hist.to_csv(out/'historical_summary.csv')
    # Station benchmarks: IPMA Jan bulletin fig 20 and Nov report Annex II. Municipal grid representative comparison, not collocated station evaluation.
    stations=[('Jan','Ansiao','Ansiao',172.4),('Jan','Leiria / Aerodromo','Leiria',156.2),('Jan','Castelo Branco','Castelo Branco',136.8),('Jan','Tomar / Vale Donas','Tomar',132.8),('Nov','Foia','Monchique',123.5),('Nov','Cabo da Roca','Sintra',114.5),('Nov','Loule / Cavalos do Caldeirao','Loule',108.4),('Nov','Pampilhosa da Serra','Pampilhosa da Serra',98.3)]
    import unicodedata
    def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
    municipal['_name']=municipal.municipio.map(norm);st=[]
    for e,station,city,gust in stations:
        r=municipal[(municipal.event==e)&(municipal['_name']==norm(city))];assert len(r)==1;r=r.iloc[0];st.append({'event':e,'station':station,'municipality':r.municipio,'observed_IPMA_kmh':gust,'municipal_assigned_grid_max_kmh':r.gust_kmh,'grid_minus_station_kmh':r.gust_kmh-gust,'grid_id':r.grid_id})
    st=pd.DataFrame(st);st.to_csv(out/'station_context.csv',index=False)
    # Figures: actual plotted data only. Do not mask no-data areas or represent the grid as direct municipal observations.
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold'})
    if a.caop:
        with tempfile.TemporaryDirectory() as t:
            with zipfile.ZipFile(a.caop) as f:n=next(n for n in f.namelist() if n.endswith('.gpkg'));f.extract(n,t)
            geo=gpd.read_file(pathlib.Path(t)/n,layer='cont_municipios').to_crs(3763)
        geo['dtmn']=geo.dtmn.astype(str).str.zfill(4);geo.geometry=geo.geometry.simplify(120,preserve_topology=True);extent=geo.total_bounds;outline=geo[geo.dtmn.isin(cap.loc[cap.initial_calamity,'dtmn'])].dissolve();
        fig,axs=plt.subplots(2,4,figsize=(15,13),facecolor='white');fig.subplots_adjust(left=.055,right=.97,top=.88,bottom=.12,wspace=.10,hspace=.22)
        fig.suptitle('Portugal | Meteorological exposure and regional profiles',fontsize=20,fontweight='bold',y=.975);fig.text(.5,.943,'Two six-day events in 2026 compared with matched 2023–2025 calendar windows',ha='center',color='#43515d',fontsize=12)
        metrics=[('gust_kmh','Peak gust (km/h)','YlOrRd',50,130),('rain_anom_mm','Excess precipitation (mm)','Blues',0,220),('solar_deficit_pct','Solar radiation deficit (%)','PuBu',0,65)]
        for i,event in enumerate(['Jan','Nov']):
            gg=geo.merge(municipal[municipal.event==event],on='dtmn',validate='one_to_one');k=int(gg.profile.max());
            for j,(col,title,cmap,lo,hi) in enumerate(metrics):
                ax=axs[i,j];gg.plot(ax=ax,column=col,cmap=cmap,norm=Normalize(lo,hi),edgecolor='#aab4ba',linewidth=.15);ax.set_title(title,fontsize=11,pad=7);sm=plt.cm.ScalarMappable(norm=Normalize(lo,hi),cmap=cmap);cb=fig.colorbar(sm,ax=ax,orientation='horizontal',fraction=.045,pad=.02,shrink=.83);cb.ax.tick_params(labelsize=8);cb.outline.set_visible(False)
            ax=axs[i,3];gg.plot(ax=ax,column='profile',cmap=ListedColormap(COLORS[:k]),norm=BoundaryNorm(np.arange(.5,k+1.5),k),edgecolor='#aab4ba',linewidth=.15);ax.set_title(f'Within-event profiles (k = {k})',fontsize=11,pad=7);ax.legend(handles=[Patch(color=COLORS[j-1],label=f'P{j}') for j in range(1,k+1)],loc='lower center',bbox_to_anchor=(.5,-.085),ncol=k,frameon=False,fontsize=8)
            for j,ax in enumerate(axs[i]):
                if event=='Jan':outline.boundary.plot(ax=ax,color='#3b4145',linewidth=.6,linestyle='--')
                ax.set_xlim(extent[0]-4000,extent[2]+4000);ax.set_ylim(extent[1]-4000,extent[3]+4000);ax.axis('off');ax.set_aspect('equal')
            axs[i,0].text(-.10,.5,NAMES[event],transform=axs[i,0].transAxes,rotation=90,ha='center',va='center',fontsize=11,fontweight='bold')
        fig.text(.5,.064,'Each municipality inherits the nearest mainland ERA5 node (0.25°); values are modelled grid estimates, not direct observations.',ha='center',fontsize=10,color='#43515d');fig.text(.5,.042,'Dashed outline: initial Kristin calamity designation. Profile colours are ordered by median gust within each event; not equivalent across rows.',ha='center',fontsize=9.5,color='#43515d');fig.text(.5,.022,'Sources: Open-Meteo ERA5 archive (retrieved 14 Dec 2026); DGT CAOP 2025. Reference: median of three matched six-day windows.',ha='center',fontsize=8.5,color='#5d6871');save(fig,figdir,'01_weather_profiles')
    # profile shares by technology
    fig,axs=plt.subplots(1,2,figsize=(12,5.3),sharey=True);fig.subplots_adjust(left=.13,right=.975,top=.77,bottom=.28,wspace=.12);fig.suptitle('Installed renewable capacity by meteorological profile',fontsize=17,fontweight='bold',y=.98);fig.text(.5,.90,'Share of geographically allocated mainland MW in 2025; no measurement of unavailable generation',ha='center',fontsize=10,color='#43515d')
    for ax,event in zip(axs,['Jan','Nov']):
        tt=tab[tab.event==event];yy=np.arange(3);left=np.zeros(3);ax.set_title(NAMES[event],fontsize=12);k=len(tt)
        for _,r in tt.iterrows():
            pp=int(r.profile);v=np.array([r[t+'_share_pct'] for t in TECH[:3]]);ax.barh(yy,v,left=left,color=COLORS[pp-1],height=.62,label=f'P{pp}');
            for j,xv in enumerate(v):
                if xv>7:ax.text(left[j]+xv/2,j,f'{xv:.1f}%',ha='center',va='center',fontsize=9,fontweight='bold',color='white' if pp in [1,3,4] else '#1e2933')
            left+=v
        ax.set_yticks(yy,TECH[:3]);ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xlabel('Share of installed capacity (%)');ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True);ax.legend(loc='lower center',bbox_to_anchor=(.5,-.32),ncol=k,frameon=False,fontsize=9)
    fig.text(.5,.025,'Source: DGEG municipal capacity (2025) × ERA5 profiles. Separate event fits; profile labels are not cross-event equivalents.',ha='center',fontsize=8.8,color='#54616b');save(fig,figdir,'02_capacity_by_profile')
    # distribution historical six-day windows
    fig,axs=plt.subplots(2,3,figsize=(12,7.2));fig.subplots_adjust(top=.83,bottom=.11,hspace=.46,wspace=.30);fig.suptitle('Event-window meteorology | 2023–2026',fontsize=18,fontweight='bold',y=.975);fig.text(.5,.93,'Distributions across 123 distinct ERA5 nodes (same dates and grid each year)',ha='center',fontsize=11,color='#43515d')
    for i,e in enumerate(['Jan','Nov']):
        for j,(f,label) in enumerate([('precip_mm','Precipitation (mm)'),('gust_kmh','Peak gust (km/h)'),('rad_mj_m2','Solar radiation (MJ/m²)')]):
            ax=axs[i,j];groups=[d.loc[(d.event==e)&(d.year==y),f] for y in [2023,2024,2025,2026]];bp=ax.boxplot(groups,patch_artist=True,showfliers=False,medianprops={'color':'#172b39','linewidth':1.5});
            for q,patch in enumerate(bp['boxes']):patch.set_facecolor('#d4e4ef' if q<3 else '#df9c38');patch.set_edgecolor('#546c7e')
            ax.set_xticks(range(1,5),[2023,2024,2025,2026]);ax.set_title(label,fontsize=11);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
            if j==0:ax.set_ylabel('Jan 25–30' if e=='Jan' else 'Nov 7–12',fontweight='bold')
    fig.text(.5,.025,'Spatial distributions are descriptive; neighbouring grid points are dependent. Boxes: IQR; whiskers: 1.5 IQR (outliers omitted from plot only).',ha='center',fontsize=9,color='#54616b');save(fig,figdir,'03_historical_windows')
    # Consumption: grouped share and exact matched municipal coverage
    fig,ax=plt.subplots(figsize=(8,4.8));fig.subplots_adjust(left=.19,right=.96,top=.76,bottom=.21);fig.suptitle('February electricity consumption after Kristin',fontsize=16,fontweight='bold',y=.98);fig.text(.5,.90,'Year-on-year change within January meteorological profiles',ha='center',fontsize=10,color='#43515d');
    for j,(v,gg) in enumerate(co.groupby('voltage',sort=True)):
        yy=np.arange(len(gg))+(j-.5)*.28;ax.barh(yy,gg.yoy_pct,height=.25,color=['#4b85ac','#d28b37'][j],label=['Low voltage','Medium / high / very high voltage'][j]);
        for y,pct in zip(yy,gg.yoy_pct):ax.text(pct+(.4 if pct>=0 else -.4),y,f'{pct:+.1f}%',ha='left' if pct>=0 else 'right',va='center',fontsize=10)
    ax.axvline(0,color='#53616a',lw=.8);ax.set_yticks(np.arange(len(co.profile.unique())),[f'P{p}' for p in sorted(co.profile.unique())]);ax.set_xlabel('February 2026 vs February 2025 (%)');ax.set_xlim(min(-18,co.yoy_pct.min()-4),max(18,co.yoy_pct.max()+4));ax.legend(loc='upper center',bbox_to_anchor=(.5,-.17),frameon=False,ncol=2,fontsize=9);ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True);fig.text(.5,.035,'E-REDES billed consumption, matched municipal rows. Voltage levels are not economic sectors; no causal attribution.',ha='center',fontsize=8.5,color='#54616b');save(fig,figdir,'04_february_consumption')
    audit={'observed_rows':int(len(d)),'unique_nodes':len(nodes),'municipalities':len(cap),'node_days_queried':int(len(d)*6),'max_grid_distance_km':float(mgrid.distance_km.max()),'mean_grid_distance_km':float(mgrid.distance_km.mean()),'selected_k':{event:int(g.profile.max()) for event,g in z.groupby('event')},'pooled_k':int(z.pooled_profile.max()),'source_hashes':{f:sha(ROOT/f) for f in ['grid.csv','municipal_grid.csv','era5_window_aggregates.csv','municipal_capacity_2025.csv','homologous_municipal_comparison.csv']},'important_limits':['ERA5 reanalysis, not direct municipal observations; station comparison is approximate, not co-located','3 matched historical years only, not a climatological normal','6-day windows: combined storm sequences; no event causal attribution','2025 installed capacity, not actual 2026 plant availability or damage','Repeated grid assignments and spatial dependence; no independent-municipality p-values','E-REDES consumption through July 2026, cannot analyse Nov consumption yet','No hourly wind at hub height or measured outages']}
    (out/'audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False))
    print('HISTORICAL MEDIANS\n',d.groupby(['event','year'])[WEATHER].median().round(2).to_string());print('\nPROFILES\n',tab[['event','profile','nodes','municipalities','initial_calamity_count']+[v+'_median_nodes' for v in FEATURES]+[t+'_share_pct' for t in TECH[:3]]].round(2).to_string(index=False));print('\nSTABILITY\n',pd.DataFrame(stability).round(3).to_string(index=False));print('\nCONSUMPTION\n',co.round(3).to_string(index=False));print('\nSTATIONS\n',st.to_string(index=False));print('\nPOOLED\n',pd.DataFrame(pools).round(2).to_string(index=False));print('\nASSOCIATIONS\n',pd.DataFrame(assoc).round(3).to_string(index=False))
if __name__=='__main__':main()
