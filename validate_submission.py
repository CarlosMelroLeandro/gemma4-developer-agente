"""Offline validation of a submission directory using the harness libraries.

Usage: .venv-harness/bin/python validate_submission.py submissions/<version>
No GPU or model server needed; tools are stubs and nothing is executed.
"""
import sys
from pathlib import Path

import yaml
from adk_submission import compile_submission, discover_adapters
from adk_submission.discovery import validate_directory
from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS, build_submission_limits
from swegemma.models import setup_gemma_model_registry
from swegemma.models.discovery import validate_single_declared_model

TOOLS = ["run_command", "submit_patch", "get_status", "read_file", "edit_file",
         "write_file", "get_code_neighbors", "search_similar_code", "get_code_subgraph"]

agent_dir = Path(sys.argv[1]).resolve()
limits, gen_constraints = build_submission_limits()

sub = validate_directory(agent_dir, limits)
print(f"[ok] validate_directory: {len(sub.all_files)} files")

print(f"[ok] single base model: {validate_single_declared_model(agent_dir)}")

adapters = discover_adapters(str(agent_dir), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
print(f"[ok] adapters: {adapters}")

cfg = yaml.safe_load((agent_dir / "eval_config.yaml").read_text())
print(f"[ok] eval_config: {cfg.get('evaluation', cfg)}")

def stub(name):
    def f() -> str:
        return "{}"
    f.__name__ = name
    return f

models = setup_gemma_model_registry(api_base="http://127.0.0.1:8000/v1", api_key="EMPTY",
                                    adapter_manifest=adapters)
root = compile_submission(agent_dir, {t: stub(t) for t in TOOLS}, models, limits=limits,
                          generation_constraints=gen_constraints, adapter_manifest=adapters)
print(f"[ok] compile_submission: root={root.name}, "
      f"tools={[getattr(t, 'name', getattr(t, '__name__', t)) for t in root.tools]}")
