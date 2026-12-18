"""Assemble result tables and figures from archived numeric snapshots. No new fits.
Usage: python scripts/results_assembly.py --archive-root /path/to/extracted/archives
The distributed data/results_source directory is sufficient for the new figures and tables.
"""
from pathlib import Path
import shutil, argparse, json, hashlib
import pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parents[1]; D=P/'data'/'results_source'; F=P/'figures'; T=P/'tables'; S=P/'results_figures'
for q in (D,F,T,S):q.mkdir(parents=True,exist_ok=True)
arg=argparse.ArgumentParser();arg.add_argument('--archive-root',type=Path);args=arg.parse_args()
if args.archive_root:
    import cairosvg
    src=args.archive_root
    roots={i:next(p for p in src.glob(f'Beyond_the_Storm_E{i}*') if p.is_dir()) for i in range(1,9)}
    roots={i:next((p for p in d.iterdir() if p.is_dir() and p.name==f'beyond_the_storm_E{i}'),d) for i,d in roots.items()}
    specs={1:['monthly_audit','q1_summary','net_import_decomposition'],3:['historical_summary','profile_summary','cluster_selection','cluster_stability','february_profile_consumption','exploratory_spearman'],4:['event_summary','model_sensitivity'],5:['event_day_decomposition','simultaneity','reference_sensitivity','temporal_resolution','lag_overlap','duration_runs','physical_vs_ren_daily','physical_vs_ren_hourly','daily_from_hourly','audit_daily_vs_hourly','hydraulic_with_source'],6:['normalization_sensitivity','phase_summary','monthly_group_contrasts','placebo_rank','leave_one_district_out','exclude_top_four','profile_historical_adjustment','top_four_municipalities','trade_discrepancies','balanced_panel_coverage'],7:['validation_scores','holdout_scores','validation_by_year','validation_predictions','holdout_predictions','event_scores_all_models','selected_phase_summary','primary_holdout','historical_event_context','historical_event_context_all_models','historical_rolling6','feature_group_ablation','feature_group_ablation_by_year','weather_reduction_audit','cross_provider_audit','extrapolation_audit','empirical_error_band','selected_models'],8:['block_sensitivity','pre_bias_sensitivity']}
    registry=[]
    for i,ns in specs.items():
        for n in ns:
            p=roots[i]/'results'/f'{n}.csv'; assert p.exists(),p
            dst=D/f'E{i}_{n}.csv';shutil.copy2(p,dst);registry.append((dst.name,str(p.relative_to(src)),hashlib.sha256(p.read_bytes()).hexdigest()))
    p=roots[2]/'capacity_summary.csv';dst=D/'E2_capacity_summary.csv';shutil.copy2(p,dst);registry.append((dst.name,str(p.relative_to(src)),hashlib.sha256(p.read_bytes()).hexdigest()))
    for i,n in [(5,'hydraulic_weekly'),(6,'outage_snapshots')]:
        p=roots[i]/'data'/f'{n}.csv';dst=D/f'E{i}_{n}.csv';shutil.copy2(p,dst);registry.append((dst.name,str(p.relative_to(src)),hashlib.sha256(p.read_bytes()).hexdigest()))
    # Keep vector originals and PNGs; selected figures are converted to PDF without rerendering their data.
    reuse={3:[('01_weather_profiles','fig08_weather_profiles'),('02_capacity_by_profile','extra_capacity_profiles')],4:[('04_generation_decomposition','extra_initial_decomposition')],5:[('01_hourly_dispatch','extra_hourly_dispatch'),('02_simultaneity','fig12_temporal_overlap'),('03_temporal_aggregation','extra_temporal_aggregation'),('04_reservoirs','fig13_hydraulic_context'),('05_crossborder','extra_crossborder')],6:[('01_national_vs_restoration','fig14_national_restoration'),('02_municipal_historical_gap','extra_municipal_history'),('03_february_placebos','extra_february_placebos'),('04_generation_recovery_context','extra_generation_context'),('05_municipal_recovery_maps','fig15_municipal_recovery')],7:[('02_observed_expected_extended','fig11_generation_reference'),('04_residual_context','extra_residual_context'),('05_resource_response','extra_resource_response'),('03_feature_relevance','extra_feature_relevance')],8:[('error_sensitivity','extra_block_sensitivity')]}
    for i,pairs in reuse.items():
        for stem,name in pairs:
            dest=F if name.startswith('fig') else S
            for ext in ['png','svg']:
                p=roots[i]/'figures'/f'{stem}.{ext}';assert p.exists(),p;shutil.copy2(p,dest/f'{name}.{ext}')
            cairosvg.svg2pdf(url=str(dest/f'{name}.svg'),write_to=str(dest/f'{name}.pdf'))
    pd.DataFrame(registry,columns=['snapshot','archive_relative_path','sha256']).to_csv(D/'source_registry.csv',index=False)

# Install the preserved resource-response illustration in the manuscript figure directory.
for ext in ['png','svg','pdf']:
    p=S/f'extra_resource_response.{ext}'
    if p.exists(): shutil.copy2(p,F/f'fig10b_resource_response.{ext}')

def read(i,n):return pd.read_csv(D/f'E{i}_{n}.csv')
models=['Seasonal mean','Resource linear','Ridge','Resource shape','Additive spline','Random forest','XGBoost','CatBoost','MLP ensemble']
short=['Seasonal mean','Linear resource','Ridge','Isotonic resource','Additive spline','Random forest','XGBoost','CatBoost','MLP ensemble']
families=['Calendar','Linear','Linear','Shape/additive','Shape/additive','Bagging','Boosting','Boosting','Neural']
colors={'Calendar':'#969696','Linear':'#4a79a4','Shape/additive':'#207e78','Bagging':'#b48144','Boosting':'#ad5d50','Neural':'#8174a8'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titlesize':12,'axes.labelsize':10,'legend.fontsize':9,'pdf.fonttype':42,'svg.fonttype':'none'})
def save(fig,stem):
 for ext in ['pdf','svg','png']:fig.savefig(F/f'{stem}.{ext}',dpi=250,bbox_inches='tight',facecolor='white')
 plt.close(fig)
val=read(7,'validation_scores'); test=read(7,'holdout_scores'); y=read(7,'validation_by_year'); vp=read(7,'validation_predictions'); hp=read(7,'holdout_predictions'); sel=dict(zip(read(7,'selected_models').tech,read(7,'selected_models').model)); es=read(7,'event_scores_all_models')
# Recompute the published metrics and event totals from individual predictions; fail on mismatch.
for frame,summary in [(vp,val),(hp[~hp.capacity_provisional],test)]:
 for (tech,model),g in frame.groupby(['tech','model']):
  ref=summary[(summary.tech==tech)&(summary.model==model)].iloc[0];err=g.pred_hours-g.true_hours
  assert len(g)==ref.n and np.allclose([abs(err).mean(),np.sqrt(np.mean(err**2)),err.mean()],[ref.mae_hours,ref.rmse_hours,ref.bias_hours],rtol=0,atol=1e-10)
for (tech,model,event),g in hp[(~hp.capacity_provisional)&(hp.phase=='event')].groupby(['tech','model','event']):
 ref=es[(es.tech==tech)&(es.model==model)&(es.event==event)].iloc[0]
 assert np.isclose(((g.true_hours-g.pred_hours)*g.capacity_mw/1000).sum(),ref.sum_residual_gwh,atol=1e-9)
# Fig09: family colours, chronological fold points, plus out-of-training-year evaluation; no average-of-best selection.
fig,axs=plt.subplots(1,2,figsize=(11.4,5.3),layout='constrained')
for ax,tech in zip(axs,['wind','solar']):
 pos=np.arange(len(models)); a=val[val.tech==tech].set_index('model').loc[models];b=test[test.tech==tech].set_index('model').loc[models]
 for j,(m,f) in enumerate(zip(models,families)):
  ax.barh(j,a.loc[m,'mae_hours'],height=.58,color=colors[f],alpha=.88)
  r=y[(y.tech==tech)&(y.model==m)].sort_values('fold');ax.scatter(r.mae_hours,[j-.17,j+.17],s=28,c=['#f7f7f7','#1c252d'],edgecolor='#1c252d',linewidth=.65,zorder=3)
  ax.scatter(b.loc[m,'mae_hours'],j,marker='D',s=30,facecolor='white',edgecolor='#1c252d',zorder=4)
  if m==sel[tech]:ax.text(a.loc[m,'mae_hours']+.025*max(a.mae_hours),j-.27,'selected',fontsize=8,fontweight='bold',color='#166459')
 ax.set_yticks(pos,short);ax.invert_yaxis();ax.set_xlabel('MAE (equivalent full-load h/day)');ax.set_title('(a) Wind' if tech=='wind' else '(b) Solar PV',loc='left',fontweight='bold');ax.grid(axis='x',alpha=.16)
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
legend=[Patch(facecolor='#748a9e',label='Bar: pooled 2024–25'),Line2D([],[],marker='o',color='none',markerfacecolor='white',markeredgecolor='#1c252d',label='2024'),Line2D([],[],marker='o',color='none',markerfacecolor='#1c252d',markeredgecolor='#1c252d',label='2025'),Line2D([],[],marker='D',color='none',markerfacecolor='white',markeredgecolor='#1c252d',label='2026 evaluation')]
axs[1].legend(handles=legend,loc='lower right',frameon=True,fontsize=8)
save(fig,'fig09_family_benchmark')
# Fig10: conditional resource curves based on the archived fitted predictions from the existing SVG
# Instead of new fits, present paired daily error distributions and group ablation results.
abl=read(7,'feature_group_ablation');fig,axs=plt.subplots(2,2,figsize=(11.4,6.6),layout='constrained')
for j,tech in enumerate(['wind','solar']):
 ax=axs[0,j];g=vp[vp.tech==tech].copy();g['ae']=abs(g.true_hours-g.pred_hours);a=[g[g.model==m].ae for m in models]
 bp=ax.boxplot(a,vert=False,patch_artist=True,showfliers=False,medianprops={'color':'#25313c'},whis=(5,95));
 for patch,f in zip(bp['boxes'],families):patch.set_facecolor(colors[f]);patch.set_alpha(.65)
 ax.set_yticks(range(1,10),short);ax.invert_yaxis();ax.set_xlabel('Absolute daily error (h/day)');ax.set_title(('(a) Wind' if j==0 else '(b) Solar PV')+' — historical error distributions',loc='left',fontsize=11,fontweight='bold');ax.grid(axis='x',alpha=.15)
 ax=axs[1,j];groups=['Wind mean','Gust + spatial dispersion','Calendar'] if tech=='wind' else ['Solar radiation','Temperature','Calendar']; xx=np.arange(3)
 for k,m in enumerate(['Ridge','Additive spline']):
  q=abl[(abl.tech==tech)&(abl.model==m)].set_index('group').loc[groups];ax.barh(xx+(k-.5)*.30,q.delta_mae,height=.27,color=[colors['Linear'],colors['Shape/additive']][k],label=m)
 ax.set_yticks(xx,groups);ax.invert_yaxis();ax.axvline(0,color='#444444',lw=.8);ax.set_xlabel('MAE increase after removal (h/day)');ax.set_title(('(c) Wind' if j==0 else '(d) Solar PV')+' — feature-group ablation',loc='left',fontsize=11,fontweight='bold');ax.grid(axis='x',alpha=.15);ax.legend(loc='lower right')
save(fig,'fig10_error_relevance')
# Fig16: event residuals for all weather-conditioned families and selected-model 6-day block sensitivity.
bs=read(8,'block_sensitivity'); fig,axs=plt.subplots(2,2,figsize=(11.4,6.8),layout='constrained')
for j,tech in enumerate(['wind','solar']):
 ax=axs[0,j];ms=models[1:]; names=short[1:];pos=np.arange(len(ms));
 for k,event in enumerate(['Kristin','Bruna-Charles']):
  q=es[(es.tech==tech)&(es.event==event)].set_index('model').loc[ms];ax.barh(pos+(k-.5)*.32,q.sum_residual_gwh,height=.29,color=['#b85c41','#4f83ad'][k],label=event)
 ax.set_yticks(pos,names);ax.invert_yaxis();ax.axvline(0,color='#454545',lw=.8);ax.set_xlabel('Six-day observed minus expected (GWh)');ax.set_title(('(a) Wind' if j==0 else '(b) Solar PV')+' — model sensitivity',loc='left',fontsize=11,fontweight='bold');ax.grid(axis='x',alpha=.15);ax.legend(fontsize=8,loc='lower right')
 ax=axs[1,j];q=bs[(bs.tech==tech)&(bs.event=='Kristin')].sort_values('block_days');p=np.arange(4);ax.hlines(p,q.reference_error_q025_gwh,q.reference_error_q975_gwh,color='#628aab',lw=5,label='Central 95% historical range');ax.axvline(q.observed_residual_gwh.iloc[0],color='#b85c41',lw=1.8,label='Observed residual');ax.axvline(q.pre_bias_adjusted_gwh.iloc[0],color='#b85c41',ls='--',lw=1.5,label='All-pre-days adjustment');ax.axvline(0,color='#777777',lw=.7);ax.set_yticks(p,[f'{n} d' for n in q.block_days]);ax.invert_yaxis();ax.set_xlabel('Six-day residual (GWh)');ax.set_title(('(c) Wind' if j==0 else '(d) Solar PV')+' — January error context',loc='left',fontsize=11,fontweight='bold');ax.grid(axis='x',alpha=.15);ax.legend(fontsize=8,loc='lower right')
save(fig,'fig16_robustness')
# LaTeX table rows generated deterministically, avoiding manual transcription.
def table(name,rows): (T/f'{name}.tex').write_text('\n'.join(' & '.join(str(x) for x in r)+r' \\' for r in rows)+'\n')
rows=[]
for m,lab,f in zip(models,short,families):
 vals=[]
 for tech in ['wind','solar']:
  a=val[(val.tech==tech)&(val.model==m)].iloc[0];b=test[(test.tech==tech)&(test.model==m)].iloc[0]
  ss=f'{a.mae_hours:.3f}';ss=r'\textbf{'+ss+'}' if sel[tech]==m else ss
  vals += [ss,f'{a.rmse_hours:.3f}',f'{b.mae_hours:.3f}',f'{b.bias_hours:+.3f}']
 rows.append([f,lab]+vals)
table('benchmark_rows',rows)
rows=[]
for tech in ['wind','solar']:
 for ev in ['Kristin','Bruna-Charles']:
  a=es[(es.tech==tech)&(es.event==ev)&(es.model==sel[tech])].iloc[0]; b=es[(es.tech==tech)&(es.event==ev)&(es.model=='Seasonal mean')].iloc[0];q=es[(es.tech==tech)&(es.event==ev)&(es.model!='Seasonal mean')]
  rows.append(['Wind' if tech=='wind' else 'PV',ev.replace('Bruna-Charles','Bruna--Charles'),f'{b.sum_expected_gwh:.1f}',f'{a.sum_expected_gwh:.1f}',f'{a.sum_observed_gwh:.1f}',f'{a.sum_expected_gwh-b.sum_expected_gwh:+.1f}',f'{a.sum_residual_gwh:+.1f}',f'{a.relative_residual_pct:+.1f}',f'[{q.sum_residual_gwh.min():.1f}, {q.sum_residual_gwh.max():.1f}]'])
table('event_rows',rows)
# All-model/fold numerical comparison retained in supplemental tables.
rows=[]
for tech in ['wind','solar']:
 for m,lab in zip(models,short):
  a=y[(y.tech==tech)&(y.model==m)].sort_values('fold');b=test[(test.tech==tech)&(test.model==m)].iloc[0];q=es[(es.tech==tech)&(es.model==m)].set_index('event');rows.append([tech,lab,*[f'{z:.3f}' for z in a.mae_hours],f'{b.rmse_hours:.3f}',f'{b.mae_gwh:.3f}',f'{q.loc["Kristin","sum_residual_gwh"]:+.1f}',f'{q.loc["Bruna-Charles","sum_residual_gwh"]:+.1f}'])
table('supplement_rows',rows)
print('Verified all archived E7 validation/holdout scores and event residuals against individual predictions. New figures and tables generated without model refit.')
