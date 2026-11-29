import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description='Plot measured synthetic ablation and preference results.')
    parser.add_argument('--ablation', type=Path, required=True)
    parser.add_argument('--preferences', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    ablation = json.loads(args.ablation.read_text(encoding='utf-8'))['mean_raw_costs']
    preferences = json.loads(args.preferences.read_text(encoding='utf-8'))
    metrics = ('hpwl', 'regularity', 'timing_proxy', 'overflow_proxy')
    variants = {'timing': 'Path timing', 'critical_net': 'Critical nets', 'congestion': 'Congestion',
                'timing_congestion': 'Timing + congestion'}
    methods = {'identity': 'Start', 'specialists': '35 specialists', 'conditioned': 'Conditioned PPO',
               'chebyshev': 'Chebyshev PPO', 'greedy': 'Greedy sweep', 'annealing': 'Simulated annealing'}
    colors = ('#0072B2', '#CC79A7', '#009E73', '#D55E00')

    fig, (left, right) = plt.subplots(1, 2, figsize=(12.5, 4.9), gridspec_kw={'width_ratios': [1.13, 1]})
    x = np.arange(len(metrics))
    for i, ((variant, label), color) in enumerate(zip(variants.items(), colors)):
        changes = [100 * (ablation[variant][metric] / ablation['wire_regularity'][metric] - 1) for metric in metrics]
        left.bar(x + (i - 1.5) * 0.19, changes, width=0.17, label=label, color=color)
    left.set_xticks(x)
    left.set_xticklabels(['HPWL', 'Regularity\npenalty', 'Timing\nproxy', 'Overflow\nproxy'])
    left.set_ylabel('Change vs. baseline (%)')
    left.set_title('Adding timing or congestion feedback', loc='left', fontweight='bold')
    left.axhline(0, linewidth=0.75, color='#374151')
    left.legend(ncol=2, frameon=False, fontsize=8, loc='lower left')
    left.set_ylim(-110, 35)

    for i, method in enumerate(methods):
        per_design = [row[method]['hypervolume'] for row in preferences['per_design'].values()]
        right.scatter(per_design, np.full(len(per_design), i), color='#8CA8BB', s=19, zorder=2)
        right.scatter(preferences['means'][method]['hypervolume'], i, color='#163F59', s=39, marker='D', zorder=3)
    right.set_yticks(np.arange(len(methods)))
    right.set_yticklabels(list(methods.values()))
    right.invert_yaxis()
    right.set_xlim(left=0)
    right.set_xlabel('Four-objective hypervolume (higher is better)')
    right.set_title('Quality of the returned layout sets', loc='left', fontweight='bold')
    right.grid(axis='x', color='#E2E8F0', linewidth=0.7)
    right.set_axisbelow(True)
    for axes in (left, right):
        axes.spines['top'].set_visible(False)
        axes.spines['right'].set_visible(False)
    fig.suptitle('Macro regulation on eight fresh synthetic netlists', x=0.07, ha='left', fontsize=16, fontweight='bold')
    fig.text(0.07, 0.035, 'Left: lower costs are better. Right: circles show design means and diamonds show the overall mean.',
             fontsize=9, color='#374151')
    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.20, wspace=0.52)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == '__main__':
    main()
