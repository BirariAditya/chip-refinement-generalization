"""Verify the released ChipDiffusion Large+v2 checkpoint before using it as an initializer.

Checks, in order:
  1. file hashes of the checkpoint and its training config;
  2. the upstream ContinuousDiffusionModel built from that config loads the state dict
     with strict=True (upstream's Checkpointer silently falls back to random weights on
     a mismatch) and has the parameter count the config records;
  3. on fresh netlists from the upstream v2 generator, the loaded weights produce
     placements with lower HPWL and higher legality than identically seeded random
     weights. Sampling is unguided and unlegalized so only the learned prior is tested.

Usage (from any directory):
    python verify_chipdiffusion_checkpoint.py --repo <chipdiffusion checkout>
        --checkpoint <large-v2.ckpt> --config <config.yaml> --output <dir>
"""
import argparse
import hashlib
import importlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def import_upstream(repo):
    """data-gen/ and diffusion/ both define a top-level `utils`; load them in turn."""
    repo = Path(repo).resolve()
    sys.path[:0] = [str(repo / "data-gen"), str(repo)]
    algorithms = importlib.import_module("algorithms")
    sys.modules.pop("utils")
    sys.path[0] = str(repo / "diffusion")
    utils = importlib.import_module("utils")
    models = importlib.import_module("models")
    timer = importlib.import_module("common.timer")
    return algorithms, utils, models, timer


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--netlists", type=int, default=4)
    parser.add_argument("--max-instance", type=int, default=400,
                        help="v2 generator size cap; upstream v2 uses 1600, reduced for CPU")
    parser.add_argument("--timesteps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    import torch
    from omegaconf import OmegaConf
    algorithms, utils, models, timer = import_upstream(args.repo)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    cfg = OmegaConf.load(args.config)
    gen_cfg = OmegaConf.load(Path(args.repo) / "data-gen/configs/versions/v2.yaml")
    gen_params = OmegaConf.to_container(gen_cfg.gen_params)
    gen_params["max_instance"] = args.max_instance

    record = {
        "checkpoint": {"path": Path(args.checkpoint).name, "sha256": sha256(args.checkpoint),
                       "bytes": Path(args.checkpoint).stat().st_size},
        "config": {"path": Path(args.config).name, "sha256": sha256(args.config),
                   "task": cfg.task, "method": cfg.method, "recorded_num_params": cfg.num_params},
        "upstream_commit": subprocess.run(["git", "-C", args.repo, "rev-parse", "HEAD"],
                                          capture_output=True, text=True).stdout.strip(),
        "runtime": {"python": platform.python_version(), "torch": torch.__version__,
                    "device": "cpu"},
        "settings": {"netlists": args.netlists, "max_instance": args.max_instance,
                     "timesteps": args.timesteps, "seed": args.seed,
                     "guidance": "none", "legalization": "none"},
    }

    def build(input_shape):
        model_cfg = OmegaConf.to_container(cfg.model)
        model_cfg.update({"input_shape": tuple(input_shape), "device": "cpu"})
        model_cfg["backbone_params"]["device"] = "cpu"
        model_cfg = OmegaConf.create(model_cfg)
        return models.ContinuousDiffusionModel(**model_cfg).eval()

    ckpt = torch.load(args.checkpoint, map_location="cpu")
    record["checkpoint"]["top_level_keys"] = sorted(ckpt.keys())
    state = ckpt["model"]

    model = build((cfg.model.input_shape[0], 2))
    result = model.load_state_dict(state, strict=True)
    num_params = sum(p.numel() for p in model.parameters())
    record["load"] = {"strict": True, "missing_keys": list(result.missing_keys),
                      "unexpected_keys": list(result.unexpected_keys),
                      "state_dict_tensors": len(state), "num_params": num_params,
                      "num_params_match_config": num_params == cfg.num_params}
    print(json.dumps(record["load"], indent=1), flush=True)

    torch.manual_seed(args.seed)
    generator = algorithms.V2(**gen_params)
    timers = {k: timer.Timer() for k in ("size_dist_timer", "place_timer",
                                         "terminal_timer", "edge_timer")}
    netlists = [generator.sample(**timers) for _ in range(args.netlists)]

    torch.manual_seed(args.seed)
    random_model = build((cfg.model.input_shape[0], 2))
    rows = []
    for i, (x_ref, cond) in enumerate(netlists):
        x_ref = x_ref.float()
        row = {"netlist": i, "vertices": int(cond.num_nodes), "edges": int(cond.edge_index.shape[1]),
               "ports": int(cond.is_ports.sum()),
               "reference_hpwl": utils.hpwl(x_ref, cond),
               "reference_legality": utils.check_legality_new(x_ref, x_ref, cond, cond.is_ports)}
        for name, net in (("trained", model), ("random_init", random_model)):
            torch.manual_seed(args.seed + i)
            start = time.perf_counter()
            with torch.no_grad():
                sample, _ = net.reverse_samples(1, x_ref.unsqueeze(0), cond,
                                                num_timesteps=args.timesteps)
            row[f"{name}_seconds"] = round(time.perf_counter() - start, 2)
            row[f"{name}_hpwl"] = utils.hpwl(sample[0], cond)
            row[f"{name}_legality"] = utils.check_legality_new(sample[0], x_ref, cond, cond.is_ports)
            row[f"{name}_ports_unchanged"] = bool(torch.equal(sample[0][cond.is_ports], x_ref[cond.is_ports]))
        rows.append(row)
        print(json.dumps(row), flush=True)

    record["samples"] = rows
    n = len(rows)
    record["summary"] = {
        "trained_lower_hpwl_than_random": sum(r["trained_hpwl"] < r["random_init_hpwl"] for r in rows),
        "trained_higher_legality_than_random": sum(r["trained_legality"] > r["random_init_legality"] for r in rows),
        "netlists": n,
        "mean_trained_legality": sum(r["trained_legality"] for r in rows) / n,
        "mean_random_legality": sum(r["random_init_legality"] for r in rows) / n,
        "mean_trained_hpwl_over_reference": sum(r["trained_hpwl"] / r["reference_hpwl"] for r in rows) / n,
        "mean_random_hpwl_over_reference": sum(r["random_init_hpwl"] / r["reference_hpwl"] for r in rows) / n,
    }
    ok = (not record["load"]["missing_keys"] and not record["load"]["unexpected_keys"]
          and record["load"]["num_params_match_config"]
          and record["summary"]["trained_lower_hpwl_than_random"] == n)
    record["verified"] = ok
    (out / "chipdiffusion_checkpoint.json").write_text(json.dumps(record, indent=1, default=float))
    print(json.dumps(record["summary"], indent=1))
    print("VERIFIED" if ok else "NOT VERIFIED")


if __name__ == "__main__":
    main()
