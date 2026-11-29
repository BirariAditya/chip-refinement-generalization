import argparse
import csv
from pathlib import Path

import numpy as np
import torch

from run import (DESIGN_SEEDS, NAMES, START_SEEDS, ProxyDesign, initial_layout,
                 load_policy, rollout, sha256, verify_outputs, write_json)


def main():
    parser = argparse.ArgumentParser(description='Synthetic initializer sensitivity under a common preference.')
    parser.add_argument('--pilot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / 'initializer_summary.json').exists():
        raise RuntimeError('Use a new output directory for a new run.')
    torch.set_num_threads(1)
    checkpoints = [args.pilot / f'seed_{seed}' / 'conditioned.pt' for seed in (17, 29, 43)]
    policies = {int(path.parent.name.split('_')[1]): load_policy(path) for path in checkpoints}
    weight = np.full(4, 0.25)
    rows = []
    for design_seed in DESIGN_SEEDS:
        design = ProxyDesign.synthetic(design_seed)
        for start_seed in START_SEEDS:
            uniform = initial_layout(design.circuit, start_seed, 'uniform')
            _, warm_start = rollout(None, design, uniform, np.array([1, 0, 0, 0]), control='greedy')
            starts = {
                'uniform': (uniform, 0),
                'edge_biased': (initial_layout(design.circuit, start_seed, 'edge_biased'), 0),
                'hpwl_warm_start': (np.asarray(warm_start['positions']), warm_start['objective_candidates'] + 2),
            }
            for initializer, (start, start_calls) in starts.items():
                for seed, policy in [(None, None), *policies.items()]:
                    _, record = rollout(policy, design, start, weight, control='greedy' if seed is None else None)
                    verify_outputs(design, start, [record])
                    rows.append(dict(record, design_seed=design_seed, start_seed=start_seed, initializer=initializer,
                                     method='greedy' if seed is None else 'conditioned', model_seed=seed,
                                     initializer_objective_calls=start_calls))
    with (args.output / 'initializer_runs.csv').open('w', newline='', encoding='utf-8') as stream:
        fields = ['design_seed', 'start_seed', 'initializer', 'method', 'model_seed', 'initializer_objective_calls']
        writer = csv.writer(stream)
        writer.writerow(fields + [f'{phase}_{name}' for phase in ('initial', 'final') for name in NAMES])
        writer.writerows([[row[k] for k in fields] + row['initial'] + row['objectives'] for row in rows])
    means = {}
    for method in ('greedy', 'conditioned'):
        means[method] = {}
        for initializer in starts:
            subset = [row for row in rows if row['method'] == method and row['initializer'] == initializer]
            means[method][initializer] = {phase: dict(zip(NAMES, np.mean([r[phase] for r in subset], axis=0)))
                                          for phase in ('initial', 'objectives')}
    write_json(args.output / 'initializer_summary.json', {
        'scope': 'synthetic initializer sensitivity; HPWL warm start uses an extra greedy macro pass',
        'design_seeds': DESIGN_SEEDS, 'start_seeds': START_SEEDS, 'preference': weight.tolist(),
        'source_sha256': sha256(Path(__file__)),
        'checkpoint_sha256': {str(seed): sha256(path) for seed, path in zip(policies, checkpoints)},
        'checked_placements': len(rows), 'mean_raw_costs': means,
    })
    write_json(args.output / 'initializer_placements.json', rows)


if __name__ == '__main__':
    main()
