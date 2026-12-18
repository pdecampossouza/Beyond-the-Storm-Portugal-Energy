"""Reproducible municipal capacity overlay; requires original DGEG xlsx and CAOP zip.
Run: python analyze_capacity.py --inputs /path/to/inputs --output /path/to/output
"""
import argparse, pathlib, tempfile, zipfile, unicodedata, hashlib, json
import pandas as pd, numpy as np, geopandas as gpd, openpyxl
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

MUNICIPALITIES = '''Abrantes, Alcanena, Alcobaça, Alvaiázere, Ansião, Batalha, Bombarral, Cadaval, Caldas da Rainha, Cantanhede, Castanheira de Pera, Castelo Branco, Coimbra, Condeixa-a-Nova, Constância, Covilhã, Entroncamento, Ferreira do Zêzere, Figueira da Foz, Figueiró dos Vinhos, Fundão, Góis, Golegã, Idanha-a-Nova, Leiria, Lourinhã, Lousã, Mação, Marinha Grande, Mealhada, Mira, Miranda do Corvo, Montemor-o-Velho, Nazaré, Óbidos, Oleiros, Ourém, Pampilhosa da Serra, Pedrógão Grande, Penacova, Penamacor, Penela, Peniche, Pombal, Porto de Mós, Proença-a-Nova, Rio Maior, Santarém, Sardoal, Sertã, Soure, Tomar, Torres Novas, Torres Vedras, Vagos, Vila de Rei, Vila Nova da Barquinha, Vila Nova de Poiares e Vila Velha de Ródão'''.replace(' e Vila Velha', ', Vila Velha').split(', ')
TECH = {'Hídrica':'Hydropower','Eólica':'Wind','Fotovoltaica':'Solar PV','Térmica':'Thermal','Ondas':'Wave'}

def key(s):
 return ''.join(c for c in unicodedata.normalize('NFKD',str(s).casefold()) if c.isalnum() and not unicodedata.combining(c))
def sha(p):
 h=hashlib.sha256();
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--inputs',default='/mnt/data');p.add_argument('--output',default=str(pathlib.Path(__file__).parent));a=p.parse_args();src=pathlib.Path(a.inputs);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
 x=src/'dgeg-epc-2000-2025.xlsx';z=src/'CAOP_Continente_2025-gpkg.zip'
 with tempfile.TemporaryDirectory() as t:
  with zipfile.ZipFile(z) as f:
   name=next(n for n in f.namelist() if n.endswith('.gpkg'));f.extract(name,t)
  g=gpd.read_file(pathlib.Path(t)/name,layer='cont_municipios')
 w=openpyxl.load_workbook(x,read_only=True,data_only=True);s=w.active;s.reset_dimensions();rows=list(s.values);w.close()
 d=pd.DataFrame([list(r[:29])+[None]*max(0,29-len(r)) for r in rows[8:]],columns=['nuts2','municipio','tech']+list(range(2000,2026)))
 d=d[d.tech.isin(TECH)&d.nuts2.isin(g.nuts2.unique())].copy();d['key']=d.municipio.map(key).replace({'lagoaalgarve':'lagoa'});g['key']=g.municipio.map(key)
 assert len(g)==278 and g.key.is_unique and not d.duplicated(['key','tech']).any()
 assert set(g.key)==set(d.key), (set(g.key)-set(d.key),set(d.key)-set(g.key))
 assert d[2025].notna().all() and (d[2025]>=0).all()
 p=d.pivot(index='key',columns='tech',values=2025).reindex(columns=list(TECH));g=g.merge(p.fillna(0).rename(columns=TECH),left_on='key',right_index=True,validate='1:1');
 affected=set(map(key,MUNICIPALITIES));assert affected<=set(g.key);g['initial_calamity']=g.key.isin(affected);assert g.initial_calamity.sum()==len(affected)==len(MUNICIPALITIES)
 # DGEG lists 1.30386 MW of PV without municipality. Retain separately, never assign to a region.
 unknown=sum(float(r[28]) for r in rows[8:] if len(r)>28 and r[0]=='Continente' and r[2]=='Fotovoltaica' and isinstance(r[28],(int,float)))
 summary=[]
 for tech in TECH.values():
  total=g[tech].sum();affected_mw=g.loc[g.initial_calamity,tech].sum();u=unknown if tech=='Solar PV' else 0
  summary.append({'technology':tech,'mapped_MW':total,'unallocated_MW':u,'mainland_MW':total+u,'initial_calamity_MW':affected_mw,'share_mapped_pct':100*affected_mw/total,'share_mainland_lower_pct':100*affected_mw/(total+u),'share_mainland_upper_pct':100*(affected_mw+u)/(total+u),'municipalities_positive':int((g[tech]>0).sum())})
 summary=pd.DataFrame(summary);summary.to_csv(out/'capacity_summary.csv',index=False);g.drop(columns=['geometry','key']).to_csv(out/'municipal_capacity_2025.csv',index=False)
 print(summary.to_string(index=False));print('municipalities in initial declaration',g.initial_calamity.sum())
 print('largest sites per source',g[['municipio','Hydropower','Wind','Solar PV','initial_calamity']].sort_values('Hydropower',ascending=False).head(6).to_string(index=False))
 # Simplification only for drawing, not for area or capacity computations.
 plot=g.copy();plot.geometry=plot.geometry.simplify(120,preserve_topology=True);extent=g.total_bounds; mask=plot.loc[plot.initial_calamity]; outline=g.loc[g.initial_calamity].dissolve();outline.geometry=outline.geometry.simplify(120,preserve_topology=True)
 fig,axs=plt.subplots(1,4,figsize=(14.5,8.8),facecolor='white');fig.subplots_adjust(left=.025,right=.98,top=.80,bottom=.18,wspace=.06)
 fig.suptitle('Portugal | Geographic distribution of electricity generation capacity',fontsize=19,fontweight='bold',y=.975)
 fig.text(.5,.928,'2025 installed capacity (MW) and initial Kristin calamity designation, 30 January 2026',ha='center',fontsize=12,color='#414b55')
 plot.plot(ax=axs[0],color='#e8edf0',edgecolor='#a1aeb7',linewidth=.25);mask.plot(ax=axs[0],color='#d67d32',edgecolor='white',linewidth=.25)
 axs[0].set_title(f'(a) Initial calamity area\n{len(affected)} of 278 municipalities',fontsize=12,fontweight='bold',pad=12)
 axs[0].legend(handles=[Patch(facecolor='#d67d32',label='Listed in RCM 15-B/2026'),Patch(facecolor='#e8edf0',label='Not initially listed')],loc='lower center',bbox_to_anchor=(.5,-.13),frameon=False,fontsize=8)
 bins=[0,.000001,1,10,50,100,250,500,1000,2500,10000]
 # Explicit nonzero classes + common bins; max included.
 colors=['#f1f3f5','#dceaf2','#c6dce9','#9dc6db','#6fa9cd','#468ab9','#286ca1','#165280','#123a62','#0b2545']
 cmap=ListedColormap(colors);norm=BoundaryNorm(bins,cmap.N,clip=True)
 for i,tech in enumerate(['Hydropower','Wind','Solar PV'],1):
  ax=axs[i];plot.plot(ax=ax,column=tech,cmap=cmap,norm=norm,edgecolor='#8c9ca8',linewidth=.20);outline.boundary.plot(ax=ax,color='#d67d32',linewidth=1.05);row=summary.set_index('technology').loc[tech];ax.set_title(f'({chr(97+i)}) {tech}\n{row.share_mapped_pct:.1f}% of mapped MW\nin listed areas',fontsize=11.5,fontweight='bold',pad=12)
 for ax in axs:
  ax.set_xlim(extent[0]-5000,extent[2]+5000);ax.set_ylim(extent[1]-5000,extent[3]+5000);ax.set_aspect('equal');ax.axis('off')
 # scale on map (projected CRS in metres)
 ax=axs[0];xmin,ymin,xmax,ymax=extent; y=ymin+12000;xx=xmin+16000;ax.plot([xx,xx+50000],[y,y],color='#263238',lw=2);ax.text(xx+25000,y+6500,'50 km',ha='center',fontsize=8);ax.annotate('N',xy=(xmax-13000,ymax-9000),xytext=(xmax-13000,ymax-44000),ha='center',fontsize=9,arrowprops={'arrowstyle':'-|>','color':'#263238','lw':1.2})
 labels=['0','>0–<1','1–<10','10–<50','50–<100','100–<250','250–<500','500–<1000','1000–<2500','≥2500']
 fig.legend(handles=[Patch(facecolor=c,edgecolor='#a9b5bd',label=l) for c,l in zip(colors,labels)],loc='lower center',bbox_to_anchor=(.55,.09),ncol=5,frameon=False,title='Installed capacity (MW; identical classes across technologies)',fontsize=9,title_fontsize=10)
 fig.text(.5,.045,'Orange boundary: initial statutory calamity area, not meteorological footprint or observed plant damage.',ha='center',fontsize=10,color='#414b55')
 fig.text(.5,.02,'Sources: DGEG (updated 30 Nov 2026), DGT CAOP 2025, RCM 15-B/2026 (30 Jan). 1.304 MW unallocated PV excluded from mapped shares. EPSG:3763.',ha='center',fontsize=8.5,color='#596673')
 fig.savefig(out/'capacity_map.png',dpi=220,bbox_inches='tight');fig.savefig(out/'capacity_map.svg',bbox_inches='tight');plt.close(fig)
 # Bar chart for affected shares
 ss=summary[summary.technology.isin(['Hydropower','Wind','Solar PV'])].copy();fig,ax=plt.subplots(figsize=(8,4.4));fig.subplots_adjust(left=.19,right=.95,top=.82,bottom=.22)
 y=np.arange(len(ss));ax.barh(y,100,color='#e7edf1',height=.52);ax.barh(y,ss.share_mapped_pct,color='#d67d32',height=.52);ax.set_yticks(y,ss.technology);ax.invert_yaxis();ax.set_xlim(0,105);ax.set_xticks(np.arange(0,101,20));ax.set_xlabel('Share of geographically allocated mainland capacity (%)');ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
 for j,(_,r) in enumerate(ss.iterrows()):ax.text(r.share_mapped_pct+1.5,j,f'{r.share_mapped_pct:.1f}%  ({r.initial_calamity_MW:,.0f} MW)',va='center',fontsize=10)
 ax.set_title('Installed capacity in initially designated municipalities',loc='left',fontweight='bold',fontsize=14,pad=15);fig.text(.19,.095,'2025 capacity; initial Kristin declaration (30 January 2026).',fontsize=9);fig.text(.19,.055,'Geographic co-location is not a measurement of lost production.',fontsize=9,color='#555555');fig.savefig(out/'capacity_shares.png',dpi=220,bbox_inches='tight');fig.savefig(out/'capacity_shares.svg',bbox_inches='tight');plt.close(fig)
 audit={'municipalities':len(g),'initial_calamity_municipalities':int(g.initial_calamity.sum()),'missing_municipality_joins':0,'unallocated_pv_MW':unknown,'input_sha256':{x.name:sha(x),z.name:sha(z)},'legal_source':'https://diariodarepublica.pt/dr/detalhe/resolucao-conselho-ministros/15-b-2026-1031784677','capacity_source':'https://dgeg.gov.pt/media/tjxpplup/dgeg-epc-2000-2025.xlsx','boundary_source':'https://geo2.dgterritorio.gov.pt/caop/CAOP_Continente_2025-gpkg.zip','assumptions':['DGEG absent technology rows interpreted as no recorded capacity; all present values numeric','Lagoa (Algarve) matched to Lagoa in CAOP, mainland only','Excluded islands, subcategory rows, emergency units and batteries','PV unallocated row retained separately','initial legal designation only, not subsequent extensions or actual plant outages','Municipal whole-area overlay, not geolocated power plants','No meteorological clustering yet']}
 (out/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2));
if __name__=='__main__':main()
