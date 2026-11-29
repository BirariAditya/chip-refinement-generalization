"""Bounded, read-only capability probes and an authentic upstream entry attempt."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import torch

ROOT=Path(__file__).resolve().parents[1]
CACHE=Path.home()/'.cache'/'chip-refinement-reproduction'
SOURCE=CACHE/'macro-regulator'
OUT=ROOT/'results'/'preflight'
OUT.mkdir(parents=True,exist_ok=True)


def probe(command,cwd=None,timeout=20):
    try:
        result=subprocess.run(command,cwd=cwd,capture_output=True,text=True,errors='replace',timeout=timeout)
        return {'command':command,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr}
    except (OSError,subprocess.TimeoutExpired) as error:
        return {'command':command,'error':str(error)}


executables={name:shutil.which(name) for name in ['docker','openroad','sta','innovus','nvidia-smi']}
command=[sys.executable,'main.py','--name=report_execution_preflight','--use_cuda=False',
         '--benchmark_train=[]','--benchmark_eval=[superblue18]',
         '--check_point_path=../policy/pretrained_model.pkl','--eval_policy=True','--seed=3']
attempt=probe(command,str(SOURCE/'src'))
(OUT/'original_entrypoint.json').write_text(json.dumps(attempt,indent=2)+'\n')
checkpoint=SOURCE/'policy'/'pretrained_model.pkl'
result={'cuda_available':torch.cuda.is_available(),'torch':torch.__version__,'python':sys.version,
        'executables_on_path':executables,'official_source':str(SOURCE),
        'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest() if checkpoint.exists() else None,
        'upstream_entrypoint':attempt,
        'diffusion_checkpoint_available':False,
        'industrial_metrics':{'WNS':None,'TNS':None,'routing_overflow':None,'routed_wirelength':None},
        'interpretation':'Absent PATH executables are not evidence no off-PATH installation exists; user reports no configured EDA host.'}
(OUT/'capabilities.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
