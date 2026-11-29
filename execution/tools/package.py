"""Package original execution code, trained pilot weights and measured outputs."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED

root=Path(__file__).resolve().parents[2]
destination=root.parent/'output'/'report_execution'
destination.mkdir(parents=True,exist_ok=True)
archive=destination/'RL_report_execution.zip'
files=[p for p in (root/'execution').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
files += [root/'prototype'/'placement_rl.py',root/'LICENSE']
files += [p for p in (root/'reproduction').iterdir() if p.is_file() and p.suffix in ['.py','.ps1','.md']]
manifest={str(p.relative_to(root)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
with ZipFile(archive,'w',ZIP_DEFLATED) as output:
    for p in files:
        output.write(p,'rl-report-execution/'+p.relative_to(root).as_posix())
    output.writestr('rl-report-execution/PACKAGE_SHA256.json',json.dumps(manifest,indent=2)+'\n')
    output.writestr('rl-report-execution/START_HERE.txt',
                    'Open execution/results/cpu_pilot/RESULTS.md for measurements, then execution/README.md for usage.\n'
                    '123 trained synthetic-pilot checkpoints are included. Official third-party source, weights and benchmark data are not redistributed.\n'
                    'The original pipeline still requires the separately documented external environment and data.\n')
with ZipFile(archive) as check:
    assert check.testzip() is None
    assert sum(n.endswith('.pt') for n in check.namelist())==123
print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,
                  'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'included_files':len(files)},ensure_ascii=True))
