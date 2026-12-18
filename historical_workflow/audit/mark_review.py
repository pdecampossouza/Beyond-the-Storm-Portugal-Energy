from pathlib import Path
import re,csv
P=Path('/mnt/data/Beyond_the_Storm_peer_review')
def replace(file,old,new):
 p=P/file;s=p.read_text();assert s.count(old)==1,(file,old[:120],s.count(old));p.write_text(s.replace(old,new,1))
def note(file,anchor,id,text):
 p=P/file;s=p.read_text();assert s.count(anchor)==1,(file,anchor[:80]);s=s.replace(anchor,anchor+'\n\\ReviewNote{'+id+'}{'+text+'}\n',1);p.write_text(s)
replace('main.tex',r'\usepackage{microtype}',r'''\usepackage{microtype}
\usepackage{xcolor}
\DeclareRobustCommand{\ReviewFix}[1]{\textcolor{red}{#1}}
\newcommand{\ReviewNote}[2]{\par\smallskip\noindent{\small\color{red}\textbf{Review #1.} #2}\par\smallskip}''')
replace('main.tex','Complete working draft for author review; editorial and reproducibility audits pending; not submitted.','Pre-submission audit copy: red text indicates verified corrections or reviewer notes requiring author decisions; not submitted.')
note('main.tex',r'\end{frontmatter}','D-26','Consider whether the title should say ``storm episodes centred on Kristin and Charles'' or explicitly include Bruna. Keep the energy contribution central. Red notes are internal review annotations, not submission text.')
replace('methods.tex','nine families (Table~',r'\ReviewFix{nine model configurations grouped into six families} (Table~')
replace('methods.tex','only the selected winter-season months are included in each year',r'\ReviewFix{only the selected January--February and November--December months are included in each year}')
note('methods.tex','The fixed 2025 spatial weights applied retrospectively are a limitation, especially given changing PV geography.','D-23','Historical model fits use a common spatial inventory from 2025. Chronological assessment excludes future generation targets, but the spatial preprocessing is retrospective. Confirm a historical-capacity-weight sensitivity, or explicitly retain this conditional retrospective scope; do not describe the exercise as prospective forecasting.')
note('methods.tex','Therefore the protocol controls fit/evaluation chronology without establishing an independently preregistered confirmatory study.','D-25','The eight weather references are correlated; two historical assessment years and overlapping windows do not give independent event replications. Preserve descriptive error ranges and avoid significance, calibrated p-values or universal model-superiority claims.')
note('methods.tex',r'\subsection{Data harmonisation and energy-accounting constraints}\label{sec:balance}','D-22/D-27','Supply a raw-source manifest with retrieval times, endpoint parameters, source versions, checksums and licensing. A replay of archived processed inputs is not an end-to-end reacquisition. Document and approve the research use of AI (tool, model/version where known, purpose, code and validation); distinguish AI-assisted plotting code from image generation. Author verification remains pending.')
replace('methods.tex','not a reconstruction of asset-level failures or a causal estimate of storm damage.}\\label{fig:framework}',r'not a reconstruction of asset-level failures or a causal estimate of storm damage. \ReviewFix{Conceptual diagram produced with AI-assisted plotting code; author verification pending.}}\label{fig:framework}')
replace('methods.tex','not plant-level loss or storage dispatch estimates.}\\label{fig:diagnosticexample}',r'not plant-level loss or storage dispatch estimates. \ReviewFix{Synthetic illustration produced with AI-assisted plotting code; author verification pending.}}\label{fig:diagnosticexample}')
replace('shap_methods.tex','r^G_{s,t},\\\n G_{s,t}-',r'r^G_{s,t},\\'+'\n G_{s,t}-')
note('shap_methods.tex',r'\end{align}','V-24','Corrected the missing alignment row terminator in Equation~\\eqref{eq:shapbridge}; the algebra and calculated values are unchanged.')
replace('results.tex','That ratio is not a tracing-based measure of renewable electricity delivered to customers.',r'That ratio is not a tracing-based measure of renewable electricity delivered to customers. \ReviewFix{In contrast, REN reported that renewables supplied 80\% of consumption in its first-quarter announcement \cite{renq12026}. The archived generation-to-consumption ratio and the operator-reported supply share should not be equated.}')
replace('results.tex','recorded 172.4 km/h, while',r'recorded 172.4 km/h \ReviewFix{(later January climatological bulletin, \cite{ipmajan2026})}, while')
replace('results.tex','the two episodes did not begin with equivalent storage conditions.',r'\ReviewFix{reported focal-day storage differed between episodes; these observations are not measurements at episode onset.}')
replace('results.tex','lower initial hydraulic storage',r'\ReviewFix{lower reported focal-day hydraulic storage}')
replace('results.tex','on 19 February and near-completion of restoration on 26 February \\cite{eredesrestore2026}',r'on 19 February \ReviewFix{\cite{eredesfeb19}} and near-completion of restoration on 26 February \cite{eredesrestore2026}')
note('results.tex','Additional February storms also complicate attribution of the reported restoration trajectories.','D-24','The service-restoration counts and municipal data are asymmetric. Keep the 19 February count restricted to the critical zone; do not infer national peak ratios, customer-hours, policy effectiveness, or November territorial recovery from these observations.')
note('results.tex','Some of these adjusted magnitudes are within the most conservative historical error range.','D-25','The 7- and 14-day bias-adjusted wind residuals are within the six-day empirical error range. Report the range of corrections prominently; sign robustness is stronger than evidence for exceptional magnitude.')
replace('discussion.tex','different aggregate initial energy states.',r'\ReviewFix{different reported aggregate stored-energy states on the focal dates, not directly measured pre-event conditions.}')
note('discussion.tex','The already negative pre-January PV bias warrants particular caution.','D-21','Major scientific concern: daily aggregate 10-m winds and monotonic/saturating response functions cannot resolve high-wind shutdown and restart. Test a bounded sensitivity using hourly rotor-height proxies, historical calibration and plausible cut-out scenarios (illustrative, not fleet specifications). Keep both event windows fixed. Alternatively, explicitly limit the headline to model-relative departures. No new run has been authorised in this audit.')
note('discussion.tex','November municipal data are unavailable, precluding a symmetric territorial recovery comparison.','D-24','Consider whether a compact comparison table identifying the common evidence and the January-only evidence would prevent misleading symmetry. National load is a weekday-reference diagnostic, not weather-adjusted unmet demand.')
note('discussion.tex',r'\subsection{Transferability, limitations and evidential scope}','D-26','Condense overlapping narrative and transfer secondary sensitivity/configuration detail to supplementary material. Preserve the two storm-specific results and the diagnostic distinctions. Do not claim validated transfer to another national system or priority over all prior studies.')
note('declarations_draft.tex','This is a draft disclosure; completed human review is not asserted.','D-27/D-28','Confirm current Applied Energy instructions, all author declarations, final human verification and data release permissions. Energy-Charts API states CC BY 4.0 unless otherwise specified; credit Energy-Charts.info and separately verify each underlying source and any restrictions. Price data are not included. Do not submit the red-marked copy.')
replace('references.bib','journal={Renewable and Sustainable Energy Reviews}, year={2023}, pages={113494}', 'journal={Renewable and Sustainable Energy Reviews}, year={2023}, volume={183}, pages={113494}')
p=P/'references.bib';s=p.read_text();p.write_text(s+r'''
@misc{ipmajan2026,
 author={{Instituto Portugu{\^e}s do Mar e da Atmosfera (IPMA)}}, title={Boletim climatol{\'o}gico mensal, janeiro 2026, Portugal continental}, year={2026}, note={Figure 20, p. 23; later report}, url={https://www.ipma.pt/resources.www/docs/im.publicacoes/edicoes.online/20260313/FvTHXCNlkkXzTHuuxaHk/cli_20260101_20260131_pcl_mm_co_pt.pdf}}
@misc{eredesfeb19,
 author={{E-REDES}}, title={E-REDES mant{\'e}m opera{\c c}{\~a}o no terreno tr{\^e}s semanas ap{\'o}s a Depress{\~a}o Kristin}, year={2026}, note={19 February 2026; count refers to the critical zone}, url={https://www.e-redes.pt/pt-pt/noticias/2026/02/19/e-redes-mantem-operacao-no-terreno-tres-semanas-apos-depressao-kristin}}
''')
# Preserve metadata provenance with bibliographic keys.
rows=[]
for m in re.finditer(r'(?ms)^@\w+\{([^,]+),(.*?)(?=^@|\Z)',s):
 key,body=m.groups();doi=re.search(r'doi=\{([^}]+)\}',body)
 if doi:rows.append([key,doi.group(1),'Crossref resolved; main metadata compared','Volume 183 added' if key=='bras2023' else 'No material mismatch identified'])
assert len(rows)==31,len(rows)
with (P/'audit/doi_metadata.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['key','doi','status','correction']);w.writerows(rows)
print('Marked copy edited, DOI count:',len(rows))
