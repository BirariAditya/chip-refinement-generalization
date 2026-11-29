#!/usr/bin/env bash
# Official MaskRegulate evaluation (released checkpoint) on one design, CPU.
set -euo pipefail
D=${1:?design}; NAME=e7_${D}
export MAMBA_ROOT_PREFIX=~/mamba
cd ~/work/macro-regulator/src
~/mamba/envs/dp/bin/time -v ~/.local/bin/micromamba run -n dp python main.py --name=$NAME \
  "--benchmark_train=[]" "--benchmark_eval=[$D]" \
  --check_point_path=../policy/pretrained_model.pkl --eval_policy=True \
  --n_dmp_eval=3 --seed=3 --use_cuda=False \
  > ~/work/runs/e7/$D.log 2> ~/work/runs/e7/$D.time
