"""Create macro-regulator-ext: the pinned MaskRegulate checkout plus inference-time timing
and congestion masks (regulator_guidance.py). The pinned checkout is left untouched; the
ext tree copies src/, utils/ and config/ and symlinks DREAMPlace, the benchmarks and the
released policy. With timing_coeff = congestion_coeff = 0 (the defaults) the ext code
takes exactly the upstream path.

Usage: python3 make_regulator_ext.py <macro-regulator> <ext-dir>
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def patch(path, anchor, new, before=True):
    text = path.read_text()
    assert text.count(anchor) == 1, f"{path}: anchor found {text.count(anchor)} times: {anchor!r}"
    path.write_text(text.replace(anchor, new + anchor if before else anchor + new))


def main():
    src, ext = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if ext.exists():
        shutil.rmtree(ext)
    ext.mkdir(parents=True)
    for d in ("src", "utils", "config"):
        shutil.copytree(src / d, ext / d, ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("DREAMPlace", "DREAMPlace_source", "benchmark", "policy"):
        (ext / d).symlink_to((src / d).resolve())
    shutil.copy(HERE / "regulator_guidance.py", ext / "src" / "regulator_guidance.py")

    env = ext / "src" / "place_env" / "place_env.py"
    patch(env, "        regular_mask  = self.get_regular_mask(self.macro_to_place[0])\n",
          "        self._set_guidance_mask(0)\n")
    patch(env, "        if self.place_idx < len(self.macro_to_place):\n"
               "            _, _, size_x, size_y = self.old_macro_pos[self.macro_to_place[self.place_idx]]\n",
          "        self._set_guidance_mask(self.place_idx)\n")
    patch(env, "    def set_place_order(self):\n", '''    def _set_guidance_mask(self, idx):
        # Inference-time timing/congestion masks for the actor's filter (regulator_guidance.py).
        self.args.extra_mask = None
        if not (self.args.timing_coeff or self.args.congestion_coeff) or idx >= len(self.macro_to_place):
            return
        if getattr(self.problem, "guidance", None) is None:
            from regulator_guidance import Guidance
            bench = self.problem.benchmark
            self.problem.guidance = Guidance(
                self.problem, self.grid, os.path.join(self.args.guidance_root, bench),
                os.path.join(self.args.BENCHMARK_DIR, bench, f"{bench}.lef"),
                timing_coeff=self.args.timing_coeff, congestion_coeff=self.args.congestion_coeff,
                timing_mode=self.args.timing_mode)
            self.problem.guidance.write_record(os.path.join(self.dmp_result_path, f"{bench}_guidance.json"))
        macro = self.macro_to_place[idx]
        _, _, size_x, size_y = self.old_macro_pos[macro]
        self.args.extra_mask = self.problem.guidance.mask(macro, size_x, size_y)

''')

    actor = ext / "src" / "model" / "actor.py"
    patch(actor, "        mask_min = mask2.min() + self.args.soft_coefficient\n", '''        extra = getattr(self.args, "extra_mask", None)
        if extra is not None and mask2.shape[0] == 1:
            mask2 = mask2 + th.from_numpy(extra).reshape(1, -1).to(mask2.device, mask2.dtype)
''')

    config = ext / "config" / "default.yaml"
    config.write_text(config.read_text() + """
# inference-time guidance masks (macro-regulator-ext)
timing_coeff : 0
congestion_coeff : 0
timing_mode : sta
guidance_root : ../guidance
""")
    print("ext tree at", ext)


if __name__ == "__main__":
    main()
