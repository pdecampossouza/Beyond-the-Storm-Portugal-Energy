#!/usr/bin/env python3
"""Private source reacquisition, not a reconstruction of historical response bytes.
Requires requests and internet. Dry run by default; never overwrites frozen inputs.
Check terms, rate limits and authorization before executing; do not redistribute output.
"""
import argparse,csv,datetime,hashlib,json,time,struct
from pathlib import Path
from urllib.parse import urlparse
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--provider',action='append',help='Filter by provider substring, repeatable');p.add_argument('--execute',action='store_true');p.add_argument('--delay',type=float,default=3);a=p.parse_args()
rows=list(csv.DictReader((P/'reacquisition_requests.csv').open())); rows=[r for r in rows if not a.provider or any(s.lower() in r['provider'].lower() for s in a.provider)]
if not a.execute:
 print(f'Dry run: {len(rows)} requests. Inspect the CSV and confirm source terms before --execute.');raise SystemExit(0)
if a.delay<1: p.error('Delay must be at least one second; provider limits may require longer.')
import requests
a.output.mkdir(parents=True,exist_ok=False)
manifest=[]
allowed={'archive-api.open-meteo.com','api.energy-charts.info','servicebus.ren.pt','datahub.ren.pt','www.ren.pt','ren.pt'}
for r in rows:
 rec=dict(r);rec['retrieved_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();rec['status']='failed'
 try:
  if urlparse(r['url']).hostname not in allowed:raise ValueError('Non-API/allowlisted source: inspect manually')
  response=requests.get(r['url'],timeout=120);rec['http_status']=response.status_code;response.raise_for_status();rec['final_url']=response.url;content=response.content
  if r['format']=='json': value=response.json()
  elif r['format']=='pdf' and not content.startswith(b'%PDF'):raise ValueError('Not a PDF')
  elif r['format']=='html' and 'html' not in response.headers.get('Content-Type','').lower():raise ValueError('Unexpected HTML content type')
  name=r['request_id']+'.'+r['format'];(a.output/name).write_bytes(content);rec.update(file=name,bytes=len(content),sha256=hashlib.sha256(content).hexdigest(),content_type=response.headers.get('Content-Type'),status='retrieved_not_compared')
  if r['expected_fingerprint'].startswith('E9 numerical FNV '):
   # E9 transfer used uint24 little-endian for representatives and uint16 for full-grid batches.
   vals=[round(z*100) for node in value for z in node['hourly']['wind_speed_100m']]
   def fnv(b):
    h=2166136261
    for z in b:h=((h^z)*16777619)&0xffffffff
    return h
   actual16=fnv(struct.pack('<'+'H'*len(vals),*vals));actual24=fnv(bytes(b for z in vals for b in (z&255,(z>>8)&255,(z>>16)&255)));expected=int(r['expected_fingerprint'].split()[-1]);layout='uint24_le' if r['scope'].startswith('representatives ') else 'uint16_le';actual=actual24 if layout=='uint24_le' else actual16;rec.update(fnv16=actual16,fnv24=actual24,expected_layout=layout,numerical_fingerprint_matches=expected==actual);rec['status']='retrieved_fingerprint_matches' if rec['numerical_fingerprint_matches'] else 'retrieved_fingerprint_mismatch'
 except Exception as exc:rec['error']=str(exc)
 manifest.append(rec);(a.output/'recovery_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print(r['request_id'],rec['status'],flush=True)
 if rec.get('http_status')==429:print('Rate limit reached; stopping, do not bypass.');break
 time.sleep(a.delay)
print('Finished. Reacquired files require comparison to frozen processed inputs before any scientific reuse.')
