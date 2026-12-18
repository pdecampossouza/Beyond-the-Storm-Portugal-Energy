"""Optional independent acquisition. Saves raw API responses and original PDFs.
Not network-tested here. Never modifies frozen E5 inputs. Respect rate limits/terms.
"""
from pathlib import Path
import argparse, time, hashlib, json
import pandas as pd
import requests
p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
root=Path(__file__).resolve().parent;manifest=[]
def fetch(url,params,name):
 r=requests.get(url,params=params,timeout=60);r.raise_for_status();dst=out/name;dst.write_bytes(r.content);manifest.append({'file':name,'url':r.url,'sha256':hashlib.sha256(r.content).hexdigest(),'bytes':len(r.content)});(out/'manifest.json').write_text(json.dumps(manifest,indent=2));time.sleep(.7)
base='https://servicebus.ren.pt/datahubapi/electricity/'
for start,end in [('2026-01-25','2026-01-30'),('2026-11-07','2026-11-12')]:
 for d in pd.date_range(start,end).strftime('%Y-%m-%d'):
  for endpoint,tag in [('ElectricityProductionBreakdownDaily','intraday'),('ElectricityConsumptionSupplyDaily','daily')]:fetch(base+endpoint,{'culture':'en-US','date':d},f'ren_{tag}_{d}.json')
 fetch('https://api.energy-charts.info/cbpf',{'country':'pt','start':start,'end':end},f'physical_{start}.json')
for _,r in pd.read_csv(root/'data/hydraulic_weekly.csv').iterrows():fetch(r.source,None,f'ren_week_{r.week}.pdf')
print('Retrieved',len(manifest),'responses. Compare against frozen data before replacing any input.')
