"""Independently recompute saved placements' scalar metrics and geometry."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from objectives import ProxyDesign, initial_layout, Environment, hypervolume

parser=argparse.ArgumentParser()
parser.add_argument('--input',type=Path,default=Path(__file__).resolve().parents[1]/'results'/'cpu_pilot')
args=parser.parse_args()
runs=json.loads((args.input/'runs.json').read_text())
sets=json.loads((args.input/'sets.json').read_text())
protocol=json.loads((args.input/'protocol.json').read_text())
designs={s:ProxyDesign.synthetic(s) for s in protocol['held_out_designs']}
for row in runs:
    design=designs[row['design_seed']]
    start=initial_layout(design.circuit,row['start_seed'],'uniform')
    placement=np.asarray(row['positions'])
    geometry=Environment(design.circuit,start)
    assert geometry.is_legal(placement)
    np.testing.assert_allclose(row['objectives'],design.costs(placement)[0],atol=1e-10)
    np.testing.assert_allclose(row['initial'],design.costs(start)[0],atol=1e-10)
    # HPWL is also checked through the original scalar Circuit implementation.
    np.testing.assert_allclose(row['objectives'][0],design.circuit.hpwl(placement),atol=1e-10)
for row in sets:
    subset=[r for r in runs if r['seed']==row['seed'] and r['design_seed']==row['design_seed'] and r['start_seed']==row['start_seed']
            and (r['model'].startswith('specialist_') if row['model']=='specialists' else r['model']==row['model'])]
    assert len(subset)==35
    np.testing.assert_allclose(hypervolume([r['normalized'] for r in subset],protocol['hypervolume_reference']),row['hypervolume'])
root=Path(__file__).resolve().parents[1]
for name,sha in protocol['source_sha256'].items():
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==sha, name
result={'saved_placements_recomputed':len(runs),'sets_recomputed':len(sets),
        'geometry_passed':True,'scalar_hpwl_matches':True,'all_four_objectives_match':True,
        'source_hashes_match_training':True}
(args.input/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
