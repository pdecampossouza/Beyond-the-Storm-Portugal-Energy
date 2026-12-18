"""Optional direct API re-collection. Preserves raw JSON, never overwrites frozen inputs.
Network needed. Run python collect.py --output /new/folder. Not network-tested here.
"""
from pathlib import Path
import argparse, json, time
import pandas as pd,numpy as np, requests
ROOT=Path(__file__).resolve().parent
P=argparse.ArgumentParser();P.add_argument('--output',required=True);a=P.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False);(out/'raw').mkdir()
D=ROOT/'data';w=pd.read_csv(D/'grid_weights.csv');dates=sorted(pd.read_csv(D/'ren_daily.csv').date);months=sorted(set(d[:7] for d in dates));periods=[(y+'-01-25',y+'-01-30') if s=='01' else (y+'-11-07',y+'-11-12') for y,s in (m.split('-') for m in months)]
V=['precipitation_sum','wind_gusts_10m_max','shortwave_radiation_sum','wind_speed_10m_max','wind_speed_10m_mean'];cols=['wmean','wmax','wcube','srad','precip','rad','mean','max','gust','wgust'];manifest=[]
def fetch(url,params,name):
 r=requests.get(url,params=params,timeout=60);r.raise_for_status();(out/'raw'/f'{name}.json').write_bytes(r.content);manifest.append({'name':name,'url':r.url});return r.json()
for g in range(3):
 q=w.iloc[40*g:40*(g+1)] if g<2 else w.iloc[80:];rows=[]
 for start,end in periods:
  v=fetch('https://archive-api.open-meteo.com/v1/archive',{'latitude':','.join(map(str,q.latitude)),'longitude':','.join(map(str,q.longitude)),'start_date':start,'end_date':end,'daily':','.join(V),'timezone':'GMT','models':'era5','cell_selection':'nearest'},f'era5_{g}_{start}');assert len(v)==len(q)
  b=np.zeros((6,10));ds=pd.date_range(start,end).strftime('%Y-%m-%d').tolist()
  for (_,r),o in zip(q.iterrows(),v):
   assert np.allclose([r.latitude,r.longitude],[o['latitude'],o['longitude']]);d=o['daily'];assert d['time']==ds
   p,gu,ra,mx,mn=[np.array(d[k],float) for k in V];assert all(np.isfinite(z).all() for z in [p,gu,ra,mx,mn]);assert len(p)==6
   for i,z in enumerate([r.Wind*mn,r.Wind*mx,r.Wind*mn**3,r['Solar PV']*ra,p,ra,mn,mx,gu,r.Wind*gu]):
    if i==8:b[:,i]=np.maximum(b[:,i],z)
    else:b[:,i]+=z
  rows.extend([dict(date=dt,**dict(zip(cols,z))) for dt,z in zip(ds,b)]);time.sleep(.4)
 pd.DataFrame(rows).to_csv(out/f'weather_group{g}.csv',index=False,float_format='%.5f')
base='https://servicebus.ren.pt/datahubapi/electricity/';keys=['TOTAL_GENERATION','HYDRO','WIND','SOLAR','NATURAL_GAS','GENERATION_FROM_STORAGE','CONSUMPTION_FOR_STORAGE','IMPORT_BALANCE','CONSUMPTION','IMPORTS','EXPORTS'];outcols=['total_generation','hydro','wind','solar','gas','storage_discharge','storage_charge','net_import','consumption','imports','exports'];rows=[]
for dt in dates:
 v=fetch(base+'ElectricityConsumptionSupplyDaily',{'culture':'en-US','date':dt},f'ren_{dt}');m={x['type']:x['daily_Accumulation'] for x in v};assert all(k in m and m[k] is not None for k in keys);rows.append(dict(date=dt,**dict(zip(outcols,[m[k] for k in keys]))));time.sleep(.25)
pd.DataFrame(rows).to_csv(out/'ren_daily.csv',index=False);rows=[]
for mo in months:
 v=fetch(base+'ElectricityInstalledPowerMonthly',{'culture':'en-US','year':mo[:4],'month':mo[5:]},f'capacity_{mo}');m={x['type']:x['monthly_Accumulation'] for x in v};rows.append(dict(month=mo,wind_mw=m['WIND'],solar_mw=m['SOLAR'],hydro_mw=m['HYDRO']));time.sleep(.25)
pd.DataFrame(rows).to_csv(out/'ren_capacity.csv',index=False)
(out/'manifest.json').write_text(json.dumps(manifest,indent=2));print('Retrieved',len(manifest),'responses; compare against frozen data before replacing anything.')
