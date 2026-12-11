Here is the revised reference list, now in English and with explicit URLs for each entry.

---

## 1. Agent Trajectory Distillation

This is the foundation: teaching the model to reason, act, and observe within the harness, rather than just imitating final answers.

**Core paper:**
- **SWE-ZERO to SWE-HERO** — A two-stage SFT recipe that distills open-weight frontier LLMs (Qwen3-Coder-480B) for software engineering agents. It releases 300k SWE-ZERO (execution-free) and 13k SWE-HERO (execution-based) trajectories. This is the most directly aligned reference for your case, as it shows how to distill complete agent trajectories for SWE-bench.  
  Paper: https://ar5iv.labs.arxiv.org/html/2604.01496  
  HuggingFace Papers: https://huggingface.co/papers/2604.01496

**Alternatives and complements:**
- **SWE-smith-trajectories** — A dataset of 5,016 expert trajectories generated with Claude 3.7 Sonnet over 50k+ task instances, including the SWE-agent-LM-32B model.  
  Dataset: https://huggingface.co/datasets/SWE-bench/SWE-smith-trajectories  
  Paper (SWE-smith): https://arxiv.org/abs/2504.21798

- **SWE-agent** — The original paper on the Agent-Computer Interface (ACI). Critical for understanding how the harness influences agent behavior. The key insight is that a raw shell is not enough; the ACI must be designed for the model.  
  Paper: https://arxiv.org/abs/2405.15793  
  Project page: https://swe-agent.com/latest/background/

---

## 2. Feature-Based Distillation

With access to the teacher's weights, this is the path to transferring the internal "functional geometry" — how the teacher represents code, syntax, and relationships between tokens.

**LeaF (Learning to Focus):**
- **Paper (NeurIPS 2025)** — A two-stage framework that identifies "confounding tokens" via gradients and prunes them during distillation, aligning the student's attention with the tokens the teacher truly considers critical. Achieves average gains of +2.48% on HumanEval+.  
  Paper: https://arxiv.org/pdf/2506.07851  
  GitHub: https://github.com/RUCBM/LeaF

**OPRD (On-Policy Representation Distillation):**
- **Paper** — The first method to lift on-policy distillation into the hidden-state space. It aligns student and teacher representations on the same rollouts, eliminating sampling variance. Training is 1.44× faster and uses 54% less memory than logit distillation.  
  Paper: https://www.semanticscholar.org/paper/OPRD%3A-On-Policy-Representation-Distillation-Yang-Zhu  
  GitHub: https://github.com/ShenzhiYang2000/OPRD

**Flex-KD:**
- A parameter-free method that transfers only the dominant functional directions of the teacher. Ideal for large dimensional mismatches between teacher and student.  
  Paper: https://arxiv.org/abs/2602.06486

**TinyBERT:**
- The classic two-stage feature distillation approach that aligns embeddings, hidden states, and attention matrices. Useful as a reference for layer-mapping strategies.  
  Paper: https://aclanthology.org/2020.findings-emnlp.372/

---

## 3. Multi-Task SFT (Localization + Repair + Test Generation)

**Core paper:**
- **SWE-Swiss** — A complete multi-task SFT + RL recipe. Phase 1 trains the model on three skills: **Localization**, **Repair**, and **Unit Test Generation**, with 10,254 high-quality samples. It raises the resolution rate from ~11.8% to ~36.0% with SFT alone. Phase 2 adds RL with verifiable rewards, reaching ~45.0%.  
  Paper: https://aclanthology.org/2025.emnlp-industry.45/  
  GitHub: https://github.com/zhenyuhe00/SWE-Swiss

---

## 4. QLoRA Configuration

**Kaggle + Unsloth (your primary infrastructure):**
- **Unsloth Gemma 4 Fine-Tuning Guide** — Official guide with specific configurations for Gemma 4 31B. The model in QLoRA 4-bit occupies **~22 GB**, fitting comfortably on Kaggle's 2× Tesla T4 (30h/week).  
  Guide: https://unsloth.ai/docs/models/gemma-4/train  
  Kaggle Notebook: https://www.kaggle.com/code/danielhanchen/gemma4-31b-unsloth

**Recommended LoRA configuration:**
- **target_modules**: `["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]` — covers attention + MLP, essential for code tasks.
- **Rank (r)**: Start with `r=32` and adjust based on the submission size budget (< 3 GiB). If size is restrictive, `r=16` is a good balance.
- **lora_alpha**: Typically equal to `r` (e.g., alpha=32 for r=32).

---

## 5. Optimizing the `swegemma` Harness and the 9 Tools

**Fundamental references:**
- **SWE-agent paper (NeurIPS 2024)** — The seminal paper on Agent-Computer Interfaces. It shows that ACI design is as important as the model: the same model can have radically different performance depending on the harness.  
  Paper: https://arxiv.org/abs/2405.15793

- **HarnessBench** — Measures the effect of the harness on models within realistic agent workflows. It confirms that the scaffold architecture accounts for a variation of **22+ points** on SWE-bench Pro, while model choice contributes only ~1 point.    **[2026-10-25: this description is NOT supported by the paper. See `Docs/referencias/README.md`: Harness-Bench is a 300-task general work benchmark, not SWE-bench Pro, and the "22+ points" figure is not in it.]**
  Paper: https://arxiv.org/abs/2605.27922  
  GitHub: https://github.com/Shikhaar/HarnessBench

- **SWE-agent ACI documentation** — Details on the ACI features that proved useful during design (e.g., file visualization, test feedback, context management).  
  Documentation: https://swe-agent.com/latest/background/aci/

**Alternative harnesses for reference:**
- **OpenHands** — An open-source platform with SOTA on SWE-bench Verified.  
  Blog (CodeAct 2.1): https://www.openhands.dev/blog/openhands-codeact-21-an-open-state-of-the-art-software-development-agent  
  Paper: https://arxiv.org/abs/2407.16741

**Critical point for your case**: Since the 9 tools are fixed, training must use **exactly the same tool-call format** as the final harness. Generate all teacher trajectories within `swegemma` to ensure perfect alignment.

---

## 6. Reinforcement Learning with Verifiable Rewards

**Core papers:**
- **DeepSWE** — Large-scale RL with verified task completion as the sole reward, achieving SOTA results on SWE-bench-style evaluations.  
  Blog: https://www.together.ai/blog/deepswe  
  Paper: https://arxiv.org/abs/2507.02019

- **SWE-RL (Meta)** — Trained Llama3-SWE-RL-70B with a reward based on diff similarity against ground-truth patches. Achieved 41% on SWE-bench Verified.  
  Paper: https://arxiv.org/abs/2502.18449

- **SkyRL-Agent** — An efficient RL framework for multi-turn agents. SA-SWE-32B reaches 39.4% Pass@1 on SWE-bench Verified.  
  Paper: https://ar5iv.labs.arxiv.org/html/2511.16108  
  GitHub: https://github.com/NovaSky-AI/SkyRL

- **Lego-RL** — Harness-native RL for coding agents. Trains Qwen3.5-35B-A3B under three native harnesses and evaluates on SWE-bench Verified.  
  Paper: https://huggingface.co/papers/2608.17393  
  GitHub: https://github.com/LegoX/Lego-RL

**Process rewards:**
- **SWE-TRACE** — Introduces Rubric-Based Process Reward Models (PRM) for RL of long-horizon SWE agents, with stepwise oracle verification. Useful if you want to go beyond the final binary reward.  
  Paper: https://ar5iv.labs.arxiv.org/html/2604.14820

---

## 7. Infrastructure: Kaggle and Thunder Compute

**Kaggle (30h/week):**
- **Unsloth Kaggle Notebook** — Gemma 4 31B fine-tuning in QLoRA 4-bit with ~22 GB VRAM, fitting on Kaggle's 2× T4.  
  Notebook: https://www.kaggle.com/code/danielhanchen/gemma4-31b-unsloth

- **Gemma 4 Good Hackathon** — Resources and notebooks for inference + fine-tuning of the 31B on Kaggle.  
  Hackathon page: https://www.kaggle.com/competitions/gemma-4-good-hackathon

**Thunder Compute (decentralized GPUs):**
- **RTX A6000**: $0.35/GPU/hr — 24 GB VRAM, sufficient for QLoRA of the 31B.  
  **A100 80GB**: $1.09/GPU/hr — for longer training or RL.  
  **Free $20 for students** — available with a verified student email.  
  Pricing: https://www.thundercompute.com/cloud  
  Student Program: https://www.thundercompute.com/student-program

**Inference optimization (if you need to evaluate locally):**
- **vLLM + PagedAttention** — Manages the KV cache in blocks like virtual memory, eliminating fragmentation and enabling continuous batching. Essential for evaluating many trajectories in parallel.  
  Paper: https://arxiv.org/abs/2309.06180

---

## 8. Cross-Cutting References (Context Reading)

- **SWE-bench official** — Official repository with Docker for reproducible evaluation. Includes SWE-bench Multimodal v2 with 480 tasks for local evaluation.  
  GitHub: https://github.com/SWE-bench/SWE-bench

- **SWE-bench Verified (OpenAI)** — A subset of 500 human-validated instances, relevant for calibrating performance expectations.  
  Page: https://www.swebench.com/verified.html  
  OpenAI blog: https://openai.com/index/introducing-swe-bench-verified/

- **SWE-bench Multimodal** — Extends repository-level repair to visually grounded issues from JavaScript repositories.  
  Paper: https://arxiv.org/abs/2410.03859

---

## Summary Table by Priority

| Step | Indispensable Reference | Type | URL |
| :--- | :--- | :--- | :--- |
| **1. Trajectory Distillation** | SWE-ZERO to SWE-HERO | Paper + Dataset | https://ar5iv.labs.arxiv.org/html/2604.01496 |
| | SWE-smith-trajectories | Dataset | https://huggingface.co/datasets/SWE-bench/SWE-smith-trajectories |
| **2. Feature Alignment** | LeaF (NeurIPS 2025) | Paper + GitHub | https://github.com/RUCBM/LeaF |
| | OPRD | Paper + GitHub | https://github.com/ShenzhiYang2000/OPRD |
| **3. Multi-Task SFT** | SWE-Swiss (Phase 1) | Paper + GitHub | https://github.com/zhenyuhe00/SWE-Swiss |
| **4. QLoRA** | Unsloth Gemma 4 Guide + Kaggle Notebook | Docs + Notebook | https://unsloth.ai/docs/models/gemma-4/train |
| **5. Harness** | SWE-agent paper + HarnessBench | Paper | https://arxiv.org/abs/2405.15793 |
| **6. RL** | DeepSWE + SkyRL-Agent + SWE-RL | Papers | https://www.together.ai/blog/deepswe |
| **7. Infrastructure** | Unsloth + Thunder Compute | Docs + Pricing | https://www.thundercompute.com/cloud |

These are the references that cover every step of your pipeline. The combination of **SWE-ZERO to SWE-HERO** for trajectories, **LeaF/OPRD** for feature alignment, **SWE-Swiss** for multi-task SFT, and **Unsloth + Kaggle** for QLoRA training forms the technical backbone of the program.


> **Nota 2026-10-24 (revisão):** dois PDFs em `Docs/` NÃO são os papers listados: `2025.emnlp-industry.45.pdf` é "Banking Done Right" (Ryt Bank), não SWE-Swiss, e `2602.06486v4.pdf` é JADE (avaliação de tarefas profissionais), não Flex-KD. Os números de SWE-Swiss (11.8→36.0→45.0) e Flex-KD em `tecnicas.md` não estão verificados. Ver `results/REVIEW_2026-10-24.md`.

> **Nota 2026-10-25 (arquivo):** movidos para `Docs/arquivo/` os 5 PDFs fora do núcleo: `2025.emnlp-industry.45` (Ryt Bank, trocado por SWE-Swiss), `2602.06486v4` (JADE, trocado por Flex-KD), `2506.07851v2` (LeaF, matemática/HumanEval), `OPRD` (matemática) e `2020.findings-emnlp.372` (TinyBERT, BERT/GLUE). Ficam em `Docs/` os dois centrais: `2604.01496v2` (SWE-ZERO→SWE-HERO) e `2504.21798v2` (SWE-smith). Em `tecnicas.md` e `metodo.md` os números de SWE-Swiss, Flex-KD e LeaF ficaram marcados como não verificados / não transferíveis. Harness-Zero (SpreadsheetBench) e MapCoder-Lite (xCodeEval) em `metodo.md` também não têm PDF local e são de outros domínios.
