# growt-vllm

**Growt structural monitoring plugin for [vLLM](https://docs.vllm.ai/)** — know when your model stops understanding.

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL_2.0-brightgreen.svg)](https://opensource.org/licenses/MPL-2.0)

> "Your model is serving. Growt tells you when it stops understanding."

Works on both **NVIDIA** and **AMD** GPUs.

## What is this?

A vLLM plugin that monitors inference health using Growt's sub-millisecond structural audit. Auto-discovered via Python entry_points — just install and start vLLM.

## Install

```bash
pip install growt-vllm
```

## Usage

```bash
# Set your Growt API key
export GROWT_API_KEY="your-key"
export GROWT_API_URL="https://api.transferoracle.ai"

# Optional: create a monitor session for real-time checks
export GROWT_SESSION_ID="your-session-id"

# Start vLLM normally — Growt plugin loads automatically
vllm serve meta-llama/Llama-3.1-8B
```

## How It Works

1. **Auto-registers** via vLLM's `entry_points` on startup
2. **stat_logger** plugin tracks per-inference metrics
3. Buffers flagged (anomalous) vectors, batch re-audits periodically
4. **Prometheus metrics** exposed at vLLM's `/metrics` endpoint

## Prometheus Metrics (→ Grafana)

| Metric | Type | Description |
|--------|------|-------------|
| `growt:total_inferences` | Counter | Total monitored inferences |
| `growt:flagged_inferences` | Counter | Anomalous inferences |
| `growt:flagged_pct` | Gauge | % flagged (0-100) |
| `growt:anomaly_score_avg` | Gauge | Rolling anomaly score |
| `growt:last_diagnosis` | Gauge | 1=SAFE, 0=not SAFE |

## vLLM Plugin Groups Used

- `vllm.general_plugins` — registration + config
- `vllm.stat_logger_plugins` — Prometheus metrics

## License

[MPL-2.0](LICENSE)

## Status & Contributing

This is an early release to get the integration started. The code works but is not battle-tested in production yet. We welcome contributions:

- Bug fixes and improvements — PRs welcome
- New features and endpoint integrations
- Better error handling and edge cases
- Documentation improvements
- Test coverage

Open an issue or submit a PR on GitHub. All contributions must be compatible with the MPL-2.0 license.


## Related

- [Documentation](https://transferoracle.ai/growt/docs) — API reference, all plugins, tiers
- [growt-client](https://github.com/LeeSandberg/growt-client) — Python client (shared by all plugins)
- [growt-modelopt](https://github.com/LeeSandberg/growt-modelopt) — NVIDIA ModelOpt
- [growt-quark](https://github.com/LeeSandberg/growt-quark) — AMD Quark
- [growt-nemo](https://github.com/LeeSandberg/growt-nemo) — NeMo / PyTorch Lightning
- [growt-vllm](https://github.com/LeeSandberg/growt-vllm) — vLLM (NVIDIA + AMD)
- [growt-triton](https://github.com/LeeSandberg/growt-triton) — Triton Inference Server
- [growt-trt-validator](https://github.com/LeeSandberg/growt-trt-validator) — TensorRT validator
- [growt-tao](https://github.com/LeeSandberg/growt-tao) — TAO Toolkit
- [mlflow-growt](https://github.com/LeeSandberg/mlflow-growt) — MLflow evaluator + Model Registry gate
- [growt-huggingface](https://github.com/LeeSandberg/growt-huggingface) — HuggingFace TrainerCallback + Model Card
- [growt-wandb](https://github.com/LeeSandberg/growt-wandb) — W&B callback, artifact metadata, registry gate

