#!/usr/bin/env python3
"""Optional independent acquisition; internet required. Never overwrite frozen inputs."""
import argparse, json, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests

API = 'https://archive-api.open-meteo.com/v1/archive'
VARS = ['precipitation_sum','wind_gusts_10m_max','shortwave_radiation_sum','wind_speed_10m_max']
UNITS = ['mm','km/h','MJ/m²','km/h']
ROOT = Path(__file__).resolve().parent

def summarize(response, start, end):
    daily = response['daily']
    if list(daily['time']) != list(pd.date_range(start,end).strftime('%Y-%m-%d')):
        raise ValueError('Unexpected dates')
    for key, unit in zip(VARS,UNITS):
        if response['daily_units'][key] != unit: raise ValueError('Unexpected units for '+key)
    arr = np.array([daily[v] for v in VARS],dtype=float)
    if arr.shape != (4,6) or not np.isfinite(arr).all(): raise ValueError('Incomplete series')
    return [arr[0].sum(),arr[1].max(),arr[2].sum(),arr[3].mean()]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--batch-size',type=int,default=10);a=ap.parse_args()
    if a.batch_size < 1 or a.batch_size > 20: ap.error('batch size must be 1..20')
    a.output.mkdir(parents=True,exist_ok=False)
    grid=pd.read_csv(ROOT/'grid.csv');rows=[];registry=[]
    for year in range(2023,2027):
        for event, start, end in [('Jan',f'{year}-01-25',f'{year}-01-30'),('Nov',f'{year}-11-07',f'{year}-11-12')]:
            for i in range(0,len(grid),a.batch_size):
                g=grid.iloc[i:i+a.batch_size];params=dict(latitude=','.join(g.latitude.astype(str)),longitude=','.join(g.longitude.astype(str)),start_date=start,end_date=end,daily=','.join(VARS),models='era5',timezone='GMT',cell_selection='nearest',wind_speed_unit='kmh')
                for attempt in range(3):
                    res=requests.get(API,params=params,timeout=90)
                    if res.status_code!=429 and res.status_code<500:break
                    time.sleep(20*(attempt+1))
                res.raise_for_status();data=res.json();data=data if isinstance(data,list) else [data]
                filename=f'{year}_{event}_{i:03}.json';(a.output/filename).write_bytes(res.content)
                registry.append(dict(file=filename,url=res.url));(a.output/'requests.json').write_text(json.dumps(registry,indent=2))
                if len(data)!=len(g): raise ValueError('Coordinate count mismatch')
                for (_,p),v in zip(g.iterrows(),data):
                    if abs(v['latitude']-p.latitude)>0.001 or abs(v['longitude']-p.longitude)>0.001: raise ValueError('Coordinate mismatch')
                    rows.append(dict(zip(['precip_mm','gust_kmh','rad_mj_m2','mean_daily_max_wind_kmh'],summarize(v,start,end)),id=int(p.grid_id[1:]),year=year,event=event))
                time.sleep(1)
    new=pd.DataFrame(rows);new.to_csv(a.output/'aggregates.csv',index=False)
    old=pd.read_csv(ROOT/'era5_window_aggregates.csv');keys=['id','year','event'];comp=new.merge(old,on=keys,suffixes=('_new','_frozen'),validate='one_to_one');assert len(comp)==len(new)==len(old)==984
    for col in ['precip_mm','gust_kmh','rad_mj_m2','mean_daily_max_wind_kmh']:
        print(col,'maximum absolute difference:',abs(comp[col+'_new']-comp[col+'_frozen']).max())
if __name__=='__main__':main()
