"""Fallback numeric bibliography for local preview when BibTeX is unavailable.
The original .bib is retained for standard journal/Overleaf compilation.
"""
from pathlib import Path
import re,sys
P=Path(__file__).resolve().parents[1]
stem=sys.argv[1] if len(sys.argv)>1 else 'main'
s=(P/'references.bib').read_text(); main=(P/(stem+'.tex')).read_text()
def expand(source):
    return re.sub(r'\\input\{([^}]+)\}',lambda m: expand((P/(m.group(1)+'.tex')).read_text()),source)
main=expand(main)
entries={}
for part in re.split(r'(?m)^@',s)[1:]:
    m=re.match(r'(\w+)\{([^,]+),',part);kind,key=m.groups();i=m.end();fields={}
    while True:
        m2=re.match(r'\s*,?\s*(\w+)\s*=\s*\{',part[i:])
        if not m2:break
        k=m2.group(1);start=i+m2.end();j=start;level=1
        while level and j<len(part):
            c=part[j]
            if c=='{' and (j==0 or part[j-1]!='\\'):level+=1
            elif c=='}' and (j==0 or part[j-1]!='\\'):level-=1
            j+=1
        assert level==0,(key,k)
        fields[k]=part[start:j-1];i=j
    entries[key]=(kind,fields)
keys=list(dict.fromkeys(k.strip() for group in re.findall(r'\\cite\{([^}]+)\}',main) for k in group.split(',')))
assert set(keys)<=set(entries),set(keys)-set(entries)
lines=['% Local preview generated from references.bib. Standard BibTeX can regenerate this file.','\\begin{thebibliography}{99}']
for key in keys:
    kind,f=entries[key]
    a=f['author'].replace(' and others',', et al.').replace(' and ', '; ')
    t=f['title'];year=f['year'];segments=[a+'.',t+'.']
    if kind=='article':
        j=f['journal'];v=f.get('volume','');n=f.get('number','');p=f.get('pages','');segments.append(j+' '+year+(';' + v if v else '')+('('+n+')' if n else '')+(':'+p if p else '')+'.')
    elif kind=='inproceedings':
        segments.append(f['booktitle']+' '+year+(':'+f['pages'] if f.get('pages') else '')+'.')
    else:
        segments.append(f.get('howpublished','')+(' ' if f.get('howpublished') else '')+year+'.');
        if f.get('note'):segments.append(f['note']+'.')
    if f.get('doi'):segments.append('\\url{https://doi.org/'+f['doi']+'}.')
    if f.get('url'):segments.append('\\url{'+f['url']+'}.')
    lines.extend(['\\bibitem{'+key+'}',' '.join(segments),''])
lines.append('\\end{thebibliography}')
(P/(stem+'.bbl')).write_text('\n'.join(lines)+'\n')
print('Cited entries',len(keys),'bib entries',len(entries))
