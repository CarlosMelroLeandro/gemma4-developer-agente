# Verified reference set

Downloaded 2026-10-25 from arXiv and the ACL Anthology, following the literature search summarised in `BRIEFING_LITERATURA.md`. Each file was checked after download: title and authors match the claimed ID, and the specific numbers quoted below were located in the PDF text with `pdftotext` + `grep`. **None was read in full.** "Located" means the figure appears in the text, not that its experimental setup was reviewed.

Rule: before using a number from these papers in a decision, read its section, not only the abstract.

| File | Paper | Priority question (see briefing) | Located in PDF | Applicability note |
|---|---|---|---|---|
| `agentless_2407.01489.pdf` | Agentless (Xia et al., 2024) | 1 | 32.00% on SWE-bench Lite, $0.70 | Two-phase localise-then-repair; older, larger budgets than ours. |
| `swe-agent_2405.15793.pdf` | SWE-agent (Yang et al., 2024) | 5 | title and abstract (ACI) | Basis for tool-interface design. 118 pages, mostly appendix. |
| `cost-effective-repo-exploration_2608.29675.pdf` | Cost-Effective Repository Exploration (Al Awad, Ivanov, 2026) | 1 | 78-94% of reference Hit@3 retained; 499 tasks | Uses its own IssueLoc-Bench derived from SWE-bench Verified. |
| `on-randomness-agentic-evals_2602.07150.pdf` | On Randomness in Agentic Evals (Bjarnason, Silva, Monperrus, 2026) | 6 | single-run pass@1 varies 2.2-6.0 pp; SD > 1.5 pp at temperature 0; 60,000 trajectories | ICLR 2026 workshop paper. Three models, two scaffolds, SWE-bench Verified. |
| `prompt-induced-waste_2608.01347.pdf` | Prompt-Induced Waste in Coding Agents (Weinberger, Hozez, 2026) | 5 | preregistered benchmark; "stopping" discussed | Abstract-level only; check which agents and tasks. |
| `sample-mix-or-verify_2610.23255.pdf` | Sample, Mix, or Verify? (Iyengar, 2026) | 4 | SPLIT within 0.02-0.8 pp of the oracle | Assumes enough budget to sample; ours is ~20 useful calls. |
| `thinking-longer-not-larger_2503.23803.pdf` | Thinking Longer, Not Larger (Ma et al., 2025) | 4 | 46% on SWE-bench Verified with a 32B model | Test-time compute with large budgets; not directly usable at 4 min. |
| `swe-protege_2602.22124.pdf` | SWE-Protege (Kon et al., 2026) | 2 | "pervasive action looping"; a loop penalty `R_loop` in the RL reward | Needs an expert model in the loop; check whether the loop result holds without it. |
| `swe-swiss_2026.findings-acl.790.pdf` | SWE-Swiss (He et al., Findings of ACL 2026) | 2 | 11.8 -> 36.0 (SFT) -> 45.0 (RL) single patch; 60.2% final; 10,254 SFT samples; rejection sampling | Base model Qwen2.5-32B-Instruct. Confirms the figures in `Docs/tecnicas.md`. |
| `scale-qlora_2609.04526.pdf` | Scale-QLoRA (Li et al., 2026) | 3 | native NVFP4/MXFP4 microscaling; "code plane" | **Low applicability.** It is about merging LoRA into native 4-bit microscaling checkpoints. The text contains neither "NF4" nor "w4a16", so it does not address NF4 -> QAT w4a16 transfer. |
| `harness-bench_2605.27922.pdf` | Harness-Bench (Yao et al., 2026) | 5 | 13.5 pp full-credit spread across harnesses for GLM-5.3; mean-score gaps 5.0-9.5 pp for nine models, 39.2 for Qwen | **Not SWE.** 300 general sandboxed work tasks with partial credit. |

## Corrections to the search report

1. **Harness-Bench.** The report quotes "23.8 points (76.2 vs 52.4)" and ranks it first for our problem. The abstract's headline is 13.5 pp (GLM-5.3, full-credit rate). The string "52.4" does not occur in the text, and "76.2" and "23.8" occur only inside flattened tables with no context. It is a general-work benchmark, not SWE-bench, so its ranking as the top paper for us is not justified. The older claim in `Docs/refs.md` ("22+ points on SWE-bench Pro") is not supported either.
2. **Scale-QLoRA.** Presented as relevant to NF4 -> QAT w4a16; it is not (see table). Question 3 stays without a relevant paper.
3. **SWE-Swiss.** The report's identification is right and the figures from `Docs/tecnicas.md` are now confirmed.

## Not downloaded, and why

- Flex-KD (arXiv 2507.10155) and MapCoder-Lite (arXiv 2509.17489): the report itself rates them marginal. Add if the distillation track is reopened.
- PE-QAT (ACL 2026 SRW): the report gave no stable ID or PDF URL, only a proceedings index.
- Harness-Zero: GitHub repository, no paper confirmed.
- SWE-bench Pro and contamination (OpenAI and Epoch AI pages): web pages, not papers. Fetch separately if question 7 matters.
- "Analysis of Degenerate Behaviors" (ACM DL, first report only): no ID given.
