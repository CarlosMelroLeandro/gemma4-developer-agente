# Fórum da competição — registo de discussões

Registo manual (o Kaggle não é legível por fetch; o texto é colado pelo utilizador).
Formato por entrada: link, autor, data, resumo, resposta oficial, implicação para nós.
Datas relativas ("9 days ago") convertidas com base em 2026-10-05.

---

## 743573 — Como empacotar tools Python custom no submission.zip?

- Link: https://www.kaggle.com/competitions/gemma-4-developer-agent/discussion/743573
- Autor: M.A.P.L.E MAGI Labs (1706.º). Publicado ~2026-09-26.
- Pergunta: o overview fala em "custom tools" no zip, mas o `HARNESS_README.md` (§2.1, §6) diz que só há 9 tools no `ToolRegistry` fechado e que `importlib` nunca é usado. Como se declara uma tool Python própria em `agent.yaml`? "Custom tools" = só `agent_tool` (sub-agentes)? Alternativa: correr scripts via `run_command`, com custo de tokens (escaping, quoting).
- **Resposta oficial (Ryan Holbrook, Kaggle Staff, ~2026-09-26):** "Include them as scripts in a skill. They will be available in the sandbox and your agent can execute them there."

### Implicações para nós

- Não há tools Python nativas. Qualquer utilitário próprio (extrator de símbolos AST, patcher, pesquisa com limite de tokens) vai em `skills/<name>/` como `.py` e é executado no sandbox via `run_command`.
- `.py` já é extensão permitida só para "ADK skill scripts" (README linha 144), o que confirma o caminho. Limite: 50 MiB por skill, 1000 skills.
- Custo em tokens: manter os scripts com CLI curta (`python3 /caminho/tool.py <args>`) e output já truncado a <5k caracteres (limite de output do `run_command`).
- Os scripts não devem escrever em `/workspace` (tudo o que for untracked entra no patch); usar `/tmp`.

### Verificado no código (2026-10-05)

Fontes: `google/adk/tools/skill_toolset.py` (`RunSkillScriptTool`, `_build_wrapper_code`), `adk_eval_core/sandbox/base.py` (`AdkSandboxCodeExecutor`), `swegemma/harness/agent_runner.py:322-340`.

- **Não há caminho fixo.** A skill não é montada no sandbox. O `SkillToolset` dá ao agente as tools `list_skills`, `load_skill`, `load_skill_resource` e `run_skill_script(skill_name, file_path, args)`. Ao correr um script, o host gera um wrapper Python que escreve **todos** os ficheiros da skill (`scripts/`, `references/`, `assets/`) num `tempfile.TemporaryDirectory`, faz `chdir` para lá, corre o script e apaga tudo no fim.
- Por isso **`run_command python3 /algum/caminho/tool.py` não funciona**: o ficheiro não existe fora da chamada. Os scripts têm de ser chamados por `run_skill_script`.
- Isto responde à dúvida do tópico sobre bloat de tokens: os argumentos vão como JSON (`args` lista ou dict, `short_options`, `positional_args`), sem shell, sem quoting nem escaping.
- Só `.py` (via `runpy.run_path`, `run_name='__main__'`, `sys.argv` preenchido) e `.sh`/`.bash` (subprocess `bash`). Outras extensões devolvem erro.
- **O cwd do script é o tempdir, não `/workspace`.** Os scripts têm de usar caminhos absolutos (`/workspace/...`). Um script `.py` corre com o `python3` do sandbox, no mesmo processo do wrapper; não pode contar com dependências além das que o sandbox já tem.
- O wrapper é escrito em `/workspace/.adk_exec_<hex>.py` e removido num `finally` logo a seguir. Fica untracked por instantes; só entra no patch se o processo morrer a meio (timeout/kill) antes do `rm`.
- Timeout: `config.harness.command_timeout_seconds` (default 300 s), limitado ao tempo que resta do orçamento da tarefa. Excedido o orçamento, devolve erro sem executar.
- `skills:` tem de estar declarado no agente que as usa (root ou sub-agente), com caminhos relativos à raiz do zip, sem `..`. Cada skill precisa de `SKILL.md`.
- **Por verificar:** se `run_skill_script` conta para `max_tool_calls` (provavelmente sim, é uma tool normal; só `submit_patch` e `get_status` estão isentos segundo o README), e quanto contexto custam as 4 declarações de tools do `SkillToolset` + o texto de instruções que ele injeta (`process_llm_request`) em cada pedido. Com contexto de 32k isto importa; medir antes de adotar skills no root agent.

---

## (título não copiado) — Tool results chegam ao modelo com JSON duplamente codificado

- Link: não registado (o utilizador colou só o texto). Autor do tópico: não colado; comentários de D A M (608.º), MrMadsheep (92.º) e Ryan Holbrook (Staff). Publicado ~2026-09-28; última resposta ~2026-10-02.
- Relato: `swegemma` devolvia strings JSON; o ADK embrulhava em `{"result": ...}` e o LiteLLM serializava outra vez, por isso aspas e `\n` chegavam como `\\\"` e `\\n`. O modelo copiava escapes para `old_string` e `edit_file` falhava (62 de 299 edições nos traces do autor; 39 provadamente por escape).
- **Estado oficial:** corrigido no wheelhouse de 09-30. Os resultados chegam com um só nível de JSON e `edit_file` ganhou um fallback que repete o match sem escapes (`strategy: "unescaped"`).
- Medição de D A M (30 contextos fixos, 3 amostras por condição): JSON dentro de JSON 22 % de falhas; um nível de JSON 62 %; texto cru 0 %. Um só nível piora porque `\n` parece escape normal de Python. Restam falhas por argumento perdido quando uma string é fechada com backtick (4/45 e 7/40).
- Ryan Holbrook: "The latest wheelhouse should have this fixed." Não confirmou a variante de texto cru.

### Efeito em nós (traces `v2_noanalyzer`, dev30, 2026-10-01; 28 tarefas com edits)

- O nosso wheelhouse v28 (`swegemma` 0.2.7, `adk-submission` 0.2.12) já tem a correção: `parse_tool_response` devolve dict, `apply_replacement` tem a estratégia `unescaped`, e nenhuma das 425 observações de `read_file` tem o wrapper `{"result"`. As corridas de 2026-10-01/02 já usaram o harness corrigido.
- O fallback está a salvar edições: 16 de 66 edits bem-sucedidos usaram `unescaped` (24 %).
- **O problema dominante nosso é outro:** 95 de 172 chamadas `edit_file` (55 %) falharam com `Invoking edit_file() failed ... mandatory input parameters are not present: old_string`. Nunca chega ao ficheiro. Nos argumentos vê-se o parser a partir a chamada: chaves espúrias com fragmentos de código e valores terminados em `` ` `` ou `<|"|>`. É o modo "argumento perdido" que D A M descreve.
- Concentração: 7 de 28 tarefas, com `requests_6644` (55 falhas, uma sequência de 37 seguidas), `rich_3718` (16), `rich_3454` (13). Resolvidas: 3/7 com falha vs 6/21 sem; amostra pequena, sem significado estatístico.
- Falhas reais "old_string not found": 6 de 172. Só 2 têm barras literais em `old_string` (`fastapi_14077`, `fastapi_14482`), por isso o escape já custa pouco.
