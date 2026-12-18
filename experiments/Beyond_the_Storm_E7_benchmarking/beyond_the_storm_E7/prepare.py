import json,base64,struct
from pathlib import Path
import pandas as pd,numpy as np
from sklearn.cluster import KMeans
P=Path(__file__).parent; D=P/'data'
def fnv(b):
 h=2166136261
 for z in b: h=((h^z)*16777619)&0xffffffff
 return h
out=[]
for l in (D/'energy_transfer.jsonl').read_text().splitlines():
 r=json.loads(l); b=base64.b64decode(r['b64']); assert fnv(b)==r['fnv']; a=np.array([int.from_bytes(b[i:i+3],'little') for i in range(0,len(b),3)]).reshape(-1,6); assert len(a)==r['days']; out.append(pd.DataFrame(a[:,[0,1,5]],columns=['wind_mwh','solar_mwh','load_mwh'],index=pd.date_range(r['start'],periods=len(a))))
for l in (D/'energy_more.jsonl').read_text().splitlines():
 r=json.loads(l); a=np.array([[int(v) for v in x.split(',')] for x in r['rows'].split(';')]); assert len(a)==r['days']; assert fnv(a.astype('<u4').tobytes())==r['fnv']; out.append(pd.DataFrame(a,columns=['wind_mwh','solar_mwh','load_mwh'],index=pd.date_range(r['start'],periods=len(a))))
x=pd.concat(out).sort_index(); assert x.index.is_unique; x.index.name='date'; x.to_csv(D/'energy_daily.csv');print('energy',x.shape,x.groupby(x.index.year).size().to_dict())
# Spatial reduction: fit each technology's eight clusters with fixed 2025 capacity weights;
# select nearest occupied grid point to weighted centroid, conserve each cluster's MW.
g=pd.read_csv(D/'grid_weights.csv'); xy=g[['latitude','longitude']].to_numpy()*np.array([111.2,111.2*np.cos(np.deg2rad(39.5))]); reps={}
for tech in ['Wind','Solar PV']:
 w=g[tech].to_numpy(); ix=np.flatnonzero(w>0); km=KMeans(n_clusters=8,random_state=42,n_init=30).fit(xy[ix],sample_weight=w[ix]); distances=[]
 for k in range(8):
  ids=ix[km.labels_==k]; j=ids[np.argmin(np.linalg.norm(xy[ids]-km.cluster_centers_[k],axis=1))]; reps.setdefault(j,{'wind_weight':0.,'solar_weight':0.})['wind_weight' if tech=='Wind' else 'solar_weight']=w[ids].sum(); distances.extend(zip(np.linalg.norm(xy[ids]-xy[j],axis=1),w[ids]))
 print(tech,'weighted distance km',np.average([z[0] for z in distances],weights=[z[1] for z in distances]))
r=pd.DataFrame([{'grid_id':g.loc[j,'grid_id'],'lat':g.loc[j,'latitude'],'lon':g.loc[j,'longitude'],**d} for j,d in sorted(reps.items())]);r.to_csv(D/'representatives.csv',index=False); print(r.to_string(index=False)); print('lat',','.join(map(str,r.lat)));print('lon',','.join(map(str,r.lon))); print('w',','.join(map(str,r.wind_weight.round(3))));print('s',','.join(map(str,r.solar_weight.round(3))))

# Decode and validate the aggregate meteorology transfer.
weather=[]
for l in (D/'weather_transfer.jsonl').read_text().splitlines():
 r=json.loads(l); b=base64.b64decode(r['b64']); assert fnv(b)==r['fnv']; a=np.frombuffer(b,dtype='<u2').reshape(-1,5)/100; assert len(a)==r['days']; a[:,4]-=50; weather.append(pd.DataFrame(a,columns=['wind_mean','wind_gust','wind_sd','solar_rad','solar_temp'],index=pd.date_range(r['start'],periods=len(a))))
w=pd.concat(weather).sort_index();w.index.name='date';assert w.index.is_unique and w.index.equals(x.index);w.to_csv(D/'weather_daily.csv')
