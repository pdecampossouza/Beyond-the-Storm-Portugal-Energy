"""Optional network replay. Does not overwrite archived inputs or silently accept revised ERA5 values."""
from pathlib import Path
import json, hashlib, datetime, argparse, struct
import pandas as pd, requests
P=Path(__file__).resolve().parent; D=P/'data'
p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
def fnv(b):
 h=2166136261
 for z in b:h=((h^z)*16777619)&0xffffffff
 return h
r=pd.read_csv(D/'representatives.csv'); r=r[r.wind_weight>0][['lat','lon','wind_weight']].to_numpy(); f=pd.read_csv(D/'grid_weights.csv'); f=f[f.Wind>0][['latitude','longitude','Wind']].to_numpy()
records=[]
for line in (D/'wind100_transfer.jsonl').read_text().splitlines():
 a=json.loads(line);records.append((a['start'],(pd.Timestamp(a['start'])+pd.Timedelta(days=a['days']-1)).strftime('%Y-%m-%d'),r,'representatives',a['raw_wind_fnv']))
for line in (D/'wind100_full_grid.jsonl').read_text().splitlines():
 a=json.loads(line);g=a['group'];records.append((a['start'],(pd.Timestamp(a['start'])+pd.Timedelta(days=5)).strftime('%Y-%m-%d'),f[g*25:(g+1)*25],f'full_{g}',a['raw_wind_fnv']))
manifest=[]
for start,end,nodes,group,expected in records:
 params=dict(latitude=','.join(str(z[0]) for z in nodes),longitude=','.join(str(z[1]) for z in nodes),start_date=start,end_date=end,hourly='wind_speed_100m',wind_speed_unit='ms',timezone='GMT',models='era5',cell_selection='nearest')
 resp=requests.get('https://archive-api.open-meteo.com/v1/archive',params=params,timeout=120);resp.raise_for_status();name=f'{start}_{group}.json';(out/name).write_bytes(resp.content);v=resp.json();assert len(v)==len(nodes)
 times=pd.date_range(start,pd.Timestamp(end)+pd.Timedelta(hours=23),freq='h').strftime('%Y-%m-%dT%H:%M').tolist();q=[]
 for o,node in zip(v,nodes):
  assert (o['latitude'],o['longitude'])==tuple(node[:2]) and o['hourly_units']['wind_speed_100m']=='m/s' and o['hourly']['time']==times
  values=o['hourly']['wind_speed_100m'];assert len(values)==len(times);q.extend(round(z*100) for z in values)
 actual=fnv(struct.pack('<'+'H'*len(q),*q));manifest.append(dict(file=name,url=resp.url,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=hashlib.sha256(resp.content).hexdigest(),raw_wind_fnv=actual,expected_fnv=expected,matches=actual==expected));(out/'manifest.json').write_text(json.dumps(manifest,indent=2));print(name,actual==expected)
print('All fingerprints match:',all(m['matches'] for m in manifest))
