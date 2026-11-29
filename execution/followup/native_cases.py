import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DESIGNS = ('superblue7', 'superblue10', 'superblue16', 'superblue18')
INPUTS = ('def', 'iccad2015', 'lef', 'v')


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description='Run the official checkpoint component comparison on held-out Superblue cases.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--benchmark-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--designs', nargs='+', choices=DESIGNS, default=DESIGNS)
    args = parser.parse_args()
    environment = dict(os.environ, PYTHONHASHSEED='3', PYTHONIOENCODING='utf-8')
    component = ROOT / 'reproduction' / 'real_circuit_component.py'
    manifest = {'archive_sha256': file_hash(args.archive), 'component_sha256': file_hash(component), 'designs': {}}
    args.output.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.archive) as archive:
        for design in args.designs:
            output = args.output / design
            output.mkdir(exist_ok=True)
            if (output / 'real_circuit_component.json').exists():
                raise RuntimeError(f'Use a fresh output directory for {design}.')
            hashes = {}
            for extension in INPUTS:
                member = f'{design}/{design}.{extension}'
                path = Path(archive.extract(member, args.benchmark_root))
                hashes[member] = file_hash(path)
            command = [sys.executable, str(component), '--source', str(args.source), '--benchmark', design,
                       '--benchmark-root', str(args.benchmark_root), '--output-dir', str(output)]
            with (output / 'console.txt').open('wb') as log:
                result = subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
            manifest['designs'][design] = {'input_sha256': hashes, 'returncode': result.returncode}
            print(f'{design} exited {result.returncode}', flush=True)
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    if any(design['returncode'] != 0 for design in manifest['designs'].values()):
        sys.exit(1)


if __name__ == '__main__':
    main()
