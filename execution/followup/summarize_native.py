import argparse
import csv
import json
import sys
from pathlib import Path

from native_cases import DESIGNS, ROOT, file_hash

sys.path.insert(0, str(ROOT / 'reproduction'))
from real_circuit_component import geometry, source_provenance


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description='Verify saved native component passes and summarize per-design results.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--archived-superblue18', type=Path)
    args = parser.parse_args()
    commit, changes = source_provenance(args.source)
    checkpoint = file_hash(args.source / 'policy' / 'pretrained_model.pkl')
    if commit != 'fe475473c86121bd09e031b6329f18e2d8b9d5ce' or changes:
        raise RuntimeError(f'Unexpected upstream source: {commit} {changes}')
    if checkpoint != '417db848622828487d81521bf6ef0b60b096f46511714e6ab0ca069620c9c9cc':
        raise RuntimeError('Unexpected official checkpoint hash')
    rows = []
    for design in DESIGNS:
        directory = args.archived_superblue18 if design == 'superblue18' and args.archived_superblue18 else args.results / design
        initial = read(directory / 'initial_metrics.json')
        grid, start = initial['place_grid'], initial['legal_start']
        assert start['legal_rectangle_geometry']
        row = {'design': design, 'canvas': grid, 'start_hpwl': start['independent_macro_hpwl'],
               'start_regularity': start['upstream_regularity']}
        for method, artifact in [('ppo', 'official_pretrained'), ('greedy', 'matched_mask_greedy')]:
            result = read(directory / f'{artifact}_result.json')
            positions = read(directory / f'{artifact}_positions.json')
            trace = read(directory / f'{artifact}_actions.json')
            assert result['complete_pass'] and len(trace) == len(positions) == result['steps'] == 512
            assert all(step['legal_penalty'] == 0 for step in trace) and result['illegal_action_penalties'] == 0
            assert geometry(positions, grid)['legal_rectangle_geometry'] and result['legal_rectangle_geometry']
            row[f'{method}_hpwl'] = result['independent_macro_hpwl']
            row[f'{method}_regularity'] = result['upstream_regularity']
            row[f'{method}_hpwl_gain_pct'] = 100 * (1 - row[f'{method}_hpwl'] / row['start_hpwl'])
            row[f'{method}_pass_seconds'] = result['pass_seconds']
        rows.append(row)
    with (args.results / 'summary.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    evidence = {'upstream_commit': commit, 'upstream_tracked_src_utils_config_match_git': True,
                'checkpoint_sha256': checkpoint, 'verified_complete_passes': 2 * len(rows),
                'verified_actions': 2 * len(rows) * 512, 'archived_superblue18': bool(args.archived_superblue18),
                'scope': 'selected-net pin HPWL and rectangle geometry'}
    (args.results / 'verification.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
