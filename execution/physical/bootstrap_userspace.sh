#!/usr/bin/env bash
# User-space toolchain for hosts without sudo or Docker (tested target: Ubuntu 24.04).
# Creates two micromamba environments under ~/mamba and fetches pinned sources and data:
#   dp  Python 3.8, torch 1.7.1 (CPU wheel), MaskRegulate pins, DREAMPlace build deps, gcc 9
#   or23  OpenROAD bfd0102d7 (litex-hub conda build, July 2023) for global routing and STA.
#         The default litex-hub build (f12e2f474, 2022) segfaults in VerilogReader on Superblue.
# Everything goes to $WORK (default ~/work); progress is appended to $WORK/bootstrap.log.
set -euo pipefail
WORK=${WORK:-$HOME/work}
MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/mamba}
MICROMAMBA_VERSION=2.0.5-0
export MAMBA_ROOT_PREFIX
mkdir -p "$WORK/downloads" "$HOME/.local/bin"
exec > >(tee -a "$WORK/bootstrap.log") 2>&1
echo "== bootstrap start $(date -Is)"

MM=$HOME/.local/bin/micromamba
if [ ! -x "$MM" ]; then
  curl -fsSL -o "$MM" \
    "https://github.com/mamba-org/micromamba-releases/releases/download/$MICROMAMBA_VERSION/micromamba-linux-64"
  chmod +x "$MM"
fi
"$MM" --version

if [ ! -d "$MAMBA_ROOT_PREFIX/envs/dp" ]; then
  "$MM" create -y -n dp -c conda-forge --override-channels \
    python=3.8 cmake=3.27 make ninja boost-cpp=1.78 bison flex zlib cairo pkg-config \
    gcc_linux-64=9 gxx_linux-64=9 sysroot_linux-64=2.17 time unzip git
  "$MM" run -n dp python -m pip install --no-cache-dir \
    -f https://download.pytorch.org/whl/torch_stable.html \
    torch==1.7.1+cpu torchvision==0.8.2+cpu \
    numpy==1.21.2 pyyaml==5.3.1 gym==0.22.0 Shapely==2.0.4 matplotlib==3.4.3 \
    cairocffi==1.7.0 tqdm==4.61.2 tensorboard==2.14.0 scikit_learn==1.3.2 \
    pyunpack patool pkgconfig "scipy<1.11"
fi
"$MM" run -n dp python -c "import torch, numpy, sys; print('dp', sys.version.split()[0], torch.__version__, numpy.__version__)"

if [ ! -d "$MAMBA_ROOT_PREFIX/envs/or23" ]; then
  # libboost 1.73 comes from pkgs/main, the build links libfmt.so.8 and libGL, and
  # python must be CPython (the solver otherwise picks GraalPy, which lacks libpython3.10).
  "$MM" create -y -n or23 -c litex-hub -c conda-forge -c https://repo.anaconda.com/pkgs/main \
    "python=3.10.*=*cpython" libgl "fmt=8" "openroad=2.0_9990_gbfd0102d7"
fi
"$MM" list -n or23 openroad | tail -1
"$MM" run -n or23 openroad -version

cd "$WORK"
[ -d macro-regulator ] || git clone -q https://github.com/lamda-bbo/macro-regulator.git
git -C macro-regulator checkout -q fe475473c86121bd09e031b6329f18e2d8b9d5ce
[ -d chipdiffusion ] || git clone -q https://github.com/vint-1/chipdiffusion.git
git -C chipdiffusion checkout -q 6973e90ee1afc345b56da486bbf7dc9772ada1a4
if [ ! -s downloads/iccad2015.ot.zip ]; then
  "$MM" run -n dp python -m pip install -q gdown==5.2.0
  "$MM" run -n dp gdown 'https://drive.google.com/uc?id=1JEC17FmL2cM8BEAewENvRyG6aWxH53mX' \
    -O downloads/iccad2015.ot.zip
fi
sha256sum downloads/iccad2015.ot.zip
echo "== bootstrap done $(date -Is)"
