"""Rebuild the execution note and figure solely from saved measurements."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
sys.stdout.reconfigure(encoding='utf-8')

parser=argparse.ArgumentParser()
parser.add_argument('--input',type=Path,default=Path(__file__).resolve().parents[1]/'results'/'cpu_pilot')
args=parser.parse_args()
folder=args.input.resolve()
root=Path(__file__).resolve().parents[1]
summary=json.loads((folder/'summary.json').read_text())
protocol=json.loads((folder/'protocol.json').read_text())
training=json.loads((folder/'training.json').read_text())
runs=json.loads((folder/'runs.json').read_text())
sets=json.loads((folder/'sets.json').read_text())
assert len(training)==summary['trained_models']
assert len(runs)==summary['evaluated_episodes']
assert all(r['legal'] for r in runs)
assert all(s['candidates']==35 for s in sets)
assert all(t['parameter_l1_change']>0 for t in training)
assert set(protocol['training_designs']).isdisjoint(protocol['held_out_designs'])
assert all(np.isfinite(r['objectives']).all() for r in runs)

methods=['identity','greedy','specialists','conditioned','chebyshev']
labels=['Start','Greedy sweep','35 specialists','Conditioned PPO','Chebyshev PPO']
colors=['#9ca3af','#0f766e','#94a3b8','#2563eb','#7c3aed']
fig,axes=plt.subplots(1,2,figsize=(13,5.3),gridspec_kw={'width_ratios':[1,1.1]})
means=[summary[m]['mean_hypervolume'] for m in methods]
errors=[summary[m]['std_across_four_design_means'] for m in methods]
axes[0].barh(labels,means,color=colors,xerr=errors,capsize=3)
axes[0].invert_yaxis()
axes[0].set_xlabel('Four-objective hypervolume (higher is better)')
axes[0].set_title('35 preferences, three training seeds')
axes[0].grid(axis='x',alpha=.2)
ab=summary['ablations_normalized_to_start']
names=list(ab)
matrix=np.array([list(ab[n].values()) for n in names])
im=axes[1].imshow(matrix,cmap='RdYlGn_r',norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=max(1.5,matrix.max())),aspect='auto')
axes[1].set_xticks(range(4));axes[1].set_xticklabels(['HPWL','Regularity','Timing\nproxy','Overflow\nproxy'])
axes[1].set_yticks(range(4));axes[1].set_yticklabels(['Base PPO','+ path timing','+ critical nets','+ congestion'])
axes[1].set_title('Ablation means / starting cost (lower is better)')
for i in range(4):
    for j in range(4):
        axes[1].text(j,i,'%.2f'%matrix[i,j],ha='center',va='center',fontsize=12)
fig.colorbar(im,ax=axes[1],shrink=.7)
fig.suptitle('CPU implementation pilot: six macros on synthetic netlists',fontsize=16,fontweight='bold')
fig.text(.02,.025,'Four held-out netlists, two starts each. Error bars: SD of four design means. Timing and overflow are uncalibrated proxies.',fontsize=9)
fig.tight_layout(rect=[0,.07,1,.93])
fig.savefig(folder/'results_overview.png',dpi=160)
plt.close(fig)

rows=['| Method | Mean hypervolume | SD across design means | Mean nondominated count |',
      '|---|---:|---:|---:|']
for m,label in zip(methods,labels):
    s=summary[m]
    rows.append('| %s | %.4f | %.4f | %.2f |'%(label,s['mean_hypervolume'],s['std_across_four_design_means'],s['mean_nondominated']))
abrows=['| Ablation | HPWL / start | Regularity / start | Timing proxy / start | Overflow proxy / start |',
        '|---|---:|---:|---:|---:|']
for name in names:
    abrows.append('| '+name+' | '+' | '.join('%.4f'%v for v in ab[name].values())+' |')
rawrows=['| Ablation | Mean raw HPWL | Mean raw regularity | Mean raw timing cost | Mean raw overflow |',
         '|---|---:|---:|---:|---:|']
for name in names:
    raw=np.mean([r['objectives'] for r in runs if r['model']==name],axis=0)
    rawrows.append('| '+name+' | '+' | '.join('%.4f'%v for v in raw)+' |')

official_path=root/'results'/'official_superblue18_seed3'/'real_circuit_component.json'
official=[]
if official_path.exists():
    result=json.loads(official_path.read_text())
    official=['## Refreshed original-checkpoint component experiment','',
              'Superblue18, 512 selected modules, 322 selected nets, native 194-square canvas, hash seed 3. '
              'The start comes from nearest-reference grid repair. DREAMPlace, standard-cell placement, routing and STA did not run.','',
              '| Placement | Independent selected-net HPWL | Pass seconds |',
              '|---|---:|---:|']
    for key in ['legal_start','official_pretrained','matched_mask_greedy']:
        value=result[key]
        seconds='%.2f'%value['pass_seconds'] if 'pass_seconds' in value else 'n/a'
        official.append('| %s | %.6f | %s |'%(key,value['independent_macro_hpwl'],seconds))
    official += ['', 'All three have zero rectangle bounds/overlap violations. The checkpoint changes independent HPWL by '
                 '%.2f%% (positive means improvement), while the matched greedy pass changes it by %.2f%%.'%
                 (result['official_pretrained']['macro_hpwl_gain_percent_vs_legal_start'],result['matched_mask_greedy']['macro_hpwl_gain_percent_vs_legal_start']),
                 'These are selected macro/port-net measurements, not global HPWL or published PPA reproduction. '
                 'The separate hash-seed-unset diagnostic is retained in `results/official_superblue18/` and excluded from this comparison.','']

status={
    'E1':{'industrial_status':'blocked','completed':'Official checkpoint and same-start greedy component pass on superblue18',
          'remaining':'Compiled DREAMPlace, official starts and global HPWL/regularity on sb1/3/4/5; within-5% comparison'},
    'E2':{'industrial_status':'blocked','completed':'Path-delay and critical-net variants implemented and trained on synthetic netlists',
          'remaining':'STA path extraction/refresh, technology-calibrated delay, routed WNS/TNS/NVP'},
    'E3':{'industrial_status':'blocked','completed':'Full RUDY demand plus macro-blocked capacity mask/reward and synthetic PPO ablation',
          'remaining':'Integration with full native regulator, real routing capacity and overflow comparison'},
    'E4':{'industrial_status':'blocked','completed':'Four-objective synthetic weights sweep and per-objective results',
          'remaining':'Physical timing/congestion trade-offs under routed evaluation'},
    'E5':{'industrial_status':'blocked','completed':'35 specialists, FiLM-conditioned PPO and terminal Chebyshev PPO; matched aggregate training transitions; exact 4D hypervolume',
          'remaining':'Converged industrial-scale training with native ResNet and routing metrics'},
    'E6':{'industrial_status':'not_executed','completed':'Verified official diffusion code/checkpoint documentation',
          'remaining':'Obtain checkpoint, compatible runtime, circuit identity/coordinate adapter and legalization; compare real DREAMPlace/diffusion/random starts'},
    'E7':{'industrial_status':'blocked','completed':'Frozen synthetic policies evaluated on four held-out netlists; released policy component rerun on sb18',
          'remaining':'Train extensions on sb1/3/4/5 and evaluate all sb7/10/16/18 through the full flow'}
}
source=Path.home()/'Downloads'/'RL_midsem_report.pdf'
record={'report':str(source),'report_sha256':hashlib.sha256(source.read_bytes()).hexdigest() if source.exists() else None,
        'industrial_experiments_complete':False,'experiments':status,
        'user_environment':'User confirmed no separate Linux/NVIDIA or configured EDA environment',
        'validation':'8 unit tests passed; saved-run count, finite metrics, disjoint split, 35 candidates/set and parameter-update checks passed'}
(root/'execution_status.json').write_text(json.dumps(record,indent=2)+'\n')
status_rows=['| Report experiment | Executed locally | Remaining |','|---|---|---|']
for key,item in status.items():
    status_rows.append('| '+key+' | '+item['completed']+' | '+item['remaining']+' |')
text=['# Report execution results','',
      'Executed on 18 October 2026. The local implementation and pilot are complete. The report\'s industrial E1-E7 evaluation is incomplete because this PC has no working DREAMPlace/routing/STA flow and no configured alternative host.','',
      '## Measured CPU pilot','',
      '**%d trained models, %d training episodes, %d evaluated episodes; all evaluated placements pass rectangle legality.**'%
      (summary['trained_models'],summary['total_training_episodes'],summary['evaluated_episodes']),
      'Training seeds: 17, 29, 43. Eight training netlists, four disjoint test netlists and two starts per test netlist. '
      'Each model is saved at a predeclared final training budget without test-based selection.','',
      'Each specialist received %d episodes; the union of 35 specialists and each conditioned variant received %d episodes per seed. '
      'The four ablation variants each received %d episodes per seed. Total measured training time: %.1f seconds.'%
      (protocol['specialist_episodes_each'],protocol['conditioned_episodes'],protocol['ablation_episodes'],summary['total_training_seconds']),
      '',*rows,'',
      'At this budget, conditioned PPO scores above the short-trained specialist union, but the greedy sweep scores substantially higher. '
      'The timing ablation fails to improve the common timing proxy over the base model. These results demonstrate execution, not validation of the proposed research advantage.','',
      'Hypervolume uses fixed start-normalization and reference [2,2,2,2], frozen before evaluation. Points outside the reference box contribute zero volume. '
      'Duplicate objective vectors are removed from nondominated counts. The reported count describes the sampled set, not the true Pareto frontier. '
      'The reference box and toy objective scaling affect numerical values. No confidence or industrial generalization claim is made.','',
      *abrows,'',
      'Near-zero starting timing costs can amplify normalized ratios despite the fixed 0.1 denominator floor. '
      'For transparency, raw averages in the declared synthetic units are also shown:','',*rawrows,'',
      'These short runs are implementation pilots. The 16-episode specialists are particularly undertrained. '
      'Equal total transitions do not establish equal runtime, equal tuning effort, or converged specialist performance. '
      'Greedy has direct access to the same candidate cost masks and is a demanding control; any learned-policy shortfall remains visible.','',
      '![Measured pilot results](results_overview.png)','',*official,
      '## Status against the report','',*status_rows,'',
      '## Reproducibility and evidence','',
      '- `protocol.json`: frozen splits, budgets, preference weights, reference point, environment versions and source hashes.',
      '- `training.json` and `seed_*/`: all training logs and 123 checkpoints.',
      '- `runs.json`: every final placement, preference, objective vector, initial cost, legality, candidate count and measured decision time.',
      '- `sets.json`, `sets.csv`, `summary.json`: exact set metrics and summaries.',
      '- `../preflight/`: current upstream failure (`No module named DREAMPlace`) and executable probes.',
      '- `../../README.md`: equations, assumptions, known limitations and rerun command.','']
(folder/'RESULTS.md').write_text('\n'.join(text),encoding='utf-8')
print('Validated %d runs and wrote %s'%(len(runs),folder/'RESULTS.md'))
