import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
import torch

from run import DESIGN_SEEDS, EXECUTION, NAMES, START_SEEDS, ProxyDesign, initial_layout, rollout, sha256, verify_outputs, write_json
from ppo import train


TRAINING_SEEDS = (17, 29, 43)
EPISODES = 128
VARIANTS = {
    'wire_regularity': ([0.7, 0.3, 0, 0], 'path'),
    'timing': ([0.7, 0.3, 0.3, 0], 'path'),
    'critical_net': ([0.7, 0.3, 0.3, 0], 'critical_net'),
    'congestion': ([0.7, 0.3, 0, 0.3], 'path'),
    'timing_congestion': ([0.7, 0.3, 0.3, 0.3], 'path'),
}


def main():
    parser = argparse.ArgumentParser(description='Matched timing and congestion reward-and-mask ablation.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / 'ablation_protocol.json').exists():
        raise RuntimeError('Use a new output directory for a new ablation.')
    torch.set_num_threads(1)
    cases = [(ds, ss, ProxyDesign.synthetic(ds)) for ds in DESIGN_SEEDS for ss in START_SEEDS]
    write_json(args.output / 'ablation_protocol.json', {
        'scope': 'synthetic CPU, matched mask-and-reward bundles with joint arm',
        'training_seeds': TRAINING_SEEDS, 'training_design_seeds': list(range(101, 109)),
        'episodes_per_policy': EPISODES, 'evaluation_design_seeds': DESIGN_SEEDS, 'start_seeds': START_SEEDS,
        'unnormalized_weights_and_training_timing_metric': VARIANTS,
        'evaluated_objectives': NAMES, 'evaluation_timing_metric': 'path',
        'checkpoint_rule': 'last fixed-budget model', 'torch': torch.__version__, 'numpy': np.__version__,
        'source_sha256': {path.name: sha256(path) for path in
                          (Path(__file__), Path(__file__).with_name('run.py'), EXECUTION / 'objectives.py',
                           EXECUTION / 'ppo.py', EXECUTION.parent / 'prototype' / 'placement_rl.py')},
    })
    rows = []
    training = []
    with (args.output / 'ablation_placements.jsonl').open('w', encoding='utf-8') as stream:
        for seed in TRAINING_SEEDS:
            for variant, (raw_weight, timing_mode) in VARIANTS.items():
                weight = np.asarray(raw_weight) / sum(raw_weight)
                model, train_metrics = train(seed, EPISODES, fixed=weight, timing_mode=timing_mode)
                model.eval()
                training.append(dict(train_metrics, variant=variant))
                for design_seed, start_seed, design in cases:
                    start = initial_layout(design.circuit, start_seed, 'uniform')
                    _, record = rollout(model, design, start, weight, timing_mode=timing_mode)
                    verify_outputs(design, start, [record])
                    ids = dict(variant=variant, training_seed=seed, design_seed=design_seed, start_seed=start_seed)
                    row = dict(ids, **dict(zip(NAMES, record['objectives'])))
                    row.update({f'initial_{name}': value for name, value in zip(NAMES, record['initial'])})
                    rows.append(row)
                    stream.write(json.dumps(dict(ids, **record), separators=(',', ':')) + '\n')
                stream.flush()
                print(f'{variant}, seed {seed}: {train_metrics["seconds"]:.1f}s training', flush=True)
    with (args.output / 'ablation_runs.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    mean = {variant: {key: float(np.mean([row[key] for row in rows if row['variant'] == variant]))
                      for key in NAMES} for variant in VARIANTS}
    write_json(args.output / 'ablation_summary.json', {
        'verified_placements': len(rows), 'trained_models': len(training), 'mean_raw_costs': mean,
        'paired_mean_raw_difference_from_wire_regularity': {
            variant: {key: result[key] - mean['wire_regularity'][key] for key in NAMES}
            for variant, result in mean.items()
        },
        'training': training,
    })


if __name__ == '__main__':
    main()
