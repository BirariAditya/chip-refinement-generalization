import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import torch

EXECUTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXECUTION))
from objectives import NAMES, Environment, ProxyDesign, hypervolume, initial_layout, nondominated, preferences
from ppo import Policy, rollout


DESIGN_SEEDS = tuple(range(401, 409))
START_SEEDS = (9101, 9102)
REFERENCE = [2, 2, 2, 2]
FLOORS = [1, 1, 0.1, 0.1]
QUERY_CAP = 603
ANNEAL_STEPS = QUERY_CAP - 1
TEMPERATURES = (0.10, 0.001)
METHODS = ('identity', 'greedy', 'annealing', 'specialists', 'conditioned', 'chebyshev')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def load_policy(path):
    policy = Policy()
    policy.load_state_dict(torch.load(str(path), map_location='cpu'))
    return policy.eval()


def anneal(design, start, weights, design_seed, start_seed):
    geometry = Environment(design.circuit, start)
    rng = np.random.default_rng([20261125, design_seed, start_seed])
    positions = np.repeat(start[None], len(weights), axis=0)
    initial = design.costs(positions)
    scale = np.maximum(initial, FLOORS)
    score = np.sum(initial / scale * weights, axis=1)
    best_score, best_positions, best_costs = score.copy(), positions.copy(), initial.copy()
    steps = rng.integers(len(start), size=(ANNEAL_STEPS, len(weights)))
    for macros, temperature in zip(steps, np.geomspace(*TEMPERATURES, num=ANNEAL_STEPS)):
        candidates = positions.copy()
        for i, macro in enumerate(macros):
            valid = np.flatnonzero(geometry.legal_mask(macro, positions[i]))
            candidates[i, macro] = geometry.grid[rng.choice(valid)]
        costs = design.costs(candidates)
        new_score = np.sum(costs / scale * weights, axis=1)
        delta = new_score - score
        accept = rng.random(len(weights)) < np.exp(-np.maximum(delta, 0) / temperature)
        positions[accept], score[accept] = candidates[accept], new_score[accept]
        improved = new_score < best_score
        best_positions[improved] = candidates[improved]
        best_costs[improved], best_score[improved] = costs[improved], new_score[improved]
    return [{
        'positions': best_positions[i].tolist(), 'initial': initial[i].tolist(),
        'objectives': best_costs[i].tolist(), 'normalized': (best_costs[i] / scale[i]).tolist(),
        'objective_calls': ANNEAL_STEPS + 1, 'seconds': None,
    } for i in range(len(weights))]


def run_set(method, design, design_seed, start, start_seed, weights, policies, model_seed):
    begin = time.perf_counter()
    records = []
    annealed = anneal(design, start, weights, design_seed, start_seed) if method == 'annealing' else None
    initial_cost = design.costs(start)[0] if method == 'identity' else None
    identity_seconds = time.perf_counter() - begin if method == 'identity' else 0
    for query, weight in enumerate(weights):
        if method == 'annealing':
            record = annealed[query]
        elif method == 'identity':
            record = {
                'positions': start.tolist(), 'initial': initial_cost.tolist(),
                'objectives': initial_cost.tolist(),
                'normalized': (initial_cost / np.maximum(initial_cost, FLOORS)).tolist(),
                'objective_calls': int(query == 0), 'seconds': identity_seconds if query == 0 else 0,
            }
        else:
            policy = policies[query] if method == 'specialists' else policies
            _, record = rollout(policy, design, start, weight, chebyshev=method == 'chebyshev',
                                control='greedy' if method == 'greedy' else None)
            # Rollout reports search calls separately from its two final reporting evaluations.
            record['objective_calls'] = record.pop('objective_candidates') + 2
        record.update(method=method, design_seed=design_seed, start_seed=start_seed,
                      model_seed=model_seed, preference_index=query)
        records.append(record)

    values = np.array([r['normalized'] for r in records])
    request_costs = values @ weights.T
    calls = sum(r['objective_calls'] for r in records)
    if calls > QUERY_CAP * len(weights):
        raise RuntimeError(f'{method} exceeded the common call cap: {calls}')
    metrics = {
        'method': method, 'design_seed': design_seed, 'start_seed': start_seed,
        'model_seed': model_seed, 'candidates': len(records),
        'hypervolume': hypervolume(values, REFERENCE), 'nondominated': len(nondominated(values)),
        'outside_reference': int(np.any(values >= REFERENCE, axis=1).sum()),
        'mean_direct_cost': float(np.diag(request_costs).mean()),
        'mean_best_set_cost': float(request_costs.min(axis=0).mean()),
        'objective_calls': calls, 'set_seconds': time.perf_counter() - begin,
    }
    return records, metrics


def verify_outputs(design, start, records):
    geometry = Environment(design.circuit, start)
    placements = np.array([r['positions'] for r in records])
    if not all(geometry.is_legal(placement) for placement in placements):
        raise RuntimeError('A reported placement fails rectangle legality')
    costs = design.costs(placements)
    independent_hpwl = [design.circuit.hpwl(placement) for placement in placements]
    np.testing.assert_allclose(costs[:, 0], independent_hpwl, rtol=0, atol=1e-10)
    np.testing.assert_allclose([r['objectives'] for r in records], costs, rtol=0, atol=1e-10)
    initial = design.costs(start)[0]
    np.testing.assert_allclose([r['initial'] for r in records],
                               np.broadcast_to(initial, costs.shape), rtol=0, atol=1e-10)
    np.testing.assert_allclose([r['normalized'] for r in records],
                               costs / np.maximum(initial, FLOORS), rtol=0, atol=1e-10)


def replay_pilot_case(pilot_dir, pilot, learned, weights):
    design_seed, start_seed = pilot['held_out_designs'][0], pilot['test_start_seeds'][0]
    design = ProxyDesign.synthetic(design_seed)
    start = initial_layout(design.circuit, start_seed, pilot['test_initializers'][0])
    previous = json.loads((pilot_dir / 'runs.json').read_text(encoding='utf-8'))
    case = {(r['seed'], r['model'], tuple(r['preference'])): r for r in previous
            if r['design_seed'] == design_seed and r['start_seed'] == start_seed}
    checked = 0
    for seed, models in learned.items():
        for method, policies in models.items():
            records, _ = run_set(method, design, design_seed, start, start_seed, weights, policies, seed)
            for i, record in enumerate(records):
                model = f'specialist_{i:02d}' if method == 'specialists' else method
                expected = case[seed, model, tuple(weights[i])]
                np.testing.assert_array_equal(record['positions'], expected['positions'])
                np.testing.assert_allclose(record['objectives'], expected['objectives'], rtol=0, atol=1e-10)
                checked += 1
    return {'design_seed': design_seed, 'start_seed': start_seed, 'exact_placement_matches': checked}


def main():
    parser = argparse.ArgumentParser(description='Frozen-policy and search comparison on fresh synthetic designs.')
    parser.add_argument('--pilot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    pilot = json.loads((args.pilot / 'protocol.json').read_text(encoding='utf-8'))
    pilot_source = {name: sha256(EXECUTION / name) for name in pilot['source_sha256']}
    differing_source = [name for name, actual in pilot_source.items() if actual != pilot['source_sha256'][name]]
    if set(DESIGN_SEEDS) & (set(pilot['training_designs']) | set(pilot['held_out_designs'])):
        raise RuntimeError('Follow-up designs must be disjoint from the pilot')
    weights = preferences()
    np.testing.assert_allclose(weights, pilot['preferences'])
    np.testing.assert_allclose(REFERENCE, pilot['hypervolume_reference'])
    np.testing.assert_allclose(FLOORS, pilot['normalization_floor'])
    torch.set_num_threads(1)
    seeds = pilot['seeds']
    checkpoints = {seed: args.pilot / f'seed_{seed}' for seed in seeds}
    checkpoint_hashes = {}
    for directory in checkpoints.values():
        for name in ['conditioned', 'chebyshev'] + [f'specialist_{i:02d}' for i in range(len(weights))]:
            path = directory / f'{name}.pt'
            checkpoint_hashes[path.relative_to(args.pilot).as_posix()] = sha256(path)
    protocol = {
        'scope': 'synthetic CPU follow-up with frozen checkpoints and same-start controls',
        'pilot_protocol_sha256': sha256(args.pilot / 'protocol.json'),
        'pilot_runs_sha256': sha256(args.pilot / 'runs.json'),
        'current_pilot_source_sha256': pilot_source,
        'files_differing_from_archived_pilot_hash': differing_source,
        'source_sha256': {p.name: sha256(p) for p in (Path(__file__), EXECUTION.parent / 'prototype' / 'placement_rl.py')},
        'checkpoint_sha256': checkpoint_hashes,
        'design_seeds': DESIGN_SEEDS, 'start_seeds': START_SEEDS, 'model_seeds': seeds,
        'initializer': 'uniform', 'objectives': NAMES, 'preferences': weights.tolist(),
        'reference': REFERENCE, 'normalization_floor': FLOORS,
        'max_queries_per_set': len(weights), 'max_objective_calls_per_set': QUERY_CAP * len(weights),
        'annealing_proposals_per_query': ANNEAL_STEPS, 'annealing_temperature_range': TEMPERATURES,
        'annealing_seed_prefix': 20261125, 'annealing_selection': 'best weighted sum encountered',
        'timing_scope': 'set generation and scoring, excludes input/checkpoint loading and independent validation',
        'python': platform.python_version(), 'torch': torch.__version__, 'numpy': np.__version__, 'torch_threads': 1,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    protocol_file = args.output / 'protocol.json'
    if protocol_file.exists():
        raise RuntimeError('Use a new output directory for a new run.')
    write_json(protocol_file, protocol)

    learned = {
        seed: {
            'conditioned': load_policy(directory / 'conditioned.pt'),
            'chebyshev': load_policy(directory / 'chebyshev.pt'),
            'specialists': [load_policy(directory / f'specialist_{i:02d}.pt') for i in range(len(weights))],
        }
        for seed, directory in checkpoints.items()
    }
    replay = replay_pilot_case(args.pilot, pilot, learned, weights)
    write_json(args.output / 'pilot_replay.json', replay)
    print(f"Verified {replay['exact_placement_matches']} original placements exactly", flush=True)
    all_sets = []
    validated = 0
    with (args.output / 'placements.jsonl').open('w', encoding='utf-8') as stream:
        for design_seed in DESIGN_SEEDS:
            design = ProxyDesign.synthetic(design_seed)
            for start_seed in START_SEEDS:
                start = initial_layout(design.circuit, start_seed, 'uniform')
                for method in METHODS:
                    for seed in seeds if method in learned[seeds[0]] else [None]:
                        policy = learned[seed][method] if seed is not None else None
                        records, metrics = run_set(method, design, design_seed, start, start_seed, weights, policy, seed)
                        verify_outputs(design, start, records)
                        for record in records:
                            stream.write(json.dumps(record, separators=(',', ':')) + '\n')
                        validated += len(records)
                        all_sets.append(metrics)
                stream.flush()
                print(f'Completed design {design_seed}, start {start_seed}: {validated} checked placements', flush=True)

    with (args.output / 'sets.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(all_sets[0]))
        writer.writeheader()
        writer.writerows(all_sets)
    fields = ('hypervolume', 'nondominated', 'mean_direct_cost', 'mean_best_set_cost', 'objective_calls', 'set_seconds')
    per_design = {
        str(design): {
            method: {field: float(np.mean([r[field] for r in all_sets
                                          if r['design_seed'] == design and r['method'] == method])) for field in fields}
            for method in METHODS
        }
        for design in DESIGN_SEEDS
    }
    aggregate = {method: {field: float(np.mean([row[method][field] for row in per_design.values()]))
                          for field in fields} for method in METHODS}
    write_json(args.output / 'summary.json', {
        'sets': len(all_sets), 'verified_placements': validated, 'per_design': per_design, 'means': aggregate,
    })
    print(json.dumps(aggregate, indent=2), flush=True)


if __name__ == '__main__':
    main()
