Com as restrições que descreve — **Gemma 4 31B como base fixa**, **submissão < 3 GiB em YAML**, **até 8 adapters LoRA**, **9 ferramentas fixas do harness `swegemma`**, **32k de contexto** e **avaliação binária no hardware deles** — a estratégia vencedora passa por uma combinação de **destilação de trajetórias de agente** com **alinhamento de características**, treinada com **QLoRA** e otimizada para o harness específico.

### 🧠 Destilação de Trajetórias de Agente: A Base de Tudo

A técnica mais impactante para o seu caso é a **destilação de trajetórias de agente** (*Agent Distillation*). Em vez de treinar o modelo apenas com pares pergunta-resposta (CoT estático), o aluno aprende o **comportamento completo de resolução de tarefas** do professor: raciocínio, chamadas de ferramenta, observações do ambiente e ações subsequentes.

Isto é crucial porque o SWE-bench exige **reason-act-observe** em múltiplos turnos. A investigação mostra que destilar trajetórias de agente é **muito mais eficaz** do que destilar apenas cadeias de pensamento para modelos pequenos. O modelo aprende não só *o que* fazer, mas *como* interagir com o ambiente do harness.

**Como aplicar na prática:**
1. **Gerar trajetórias com um professor forte**: Use um modelo de fronteira (ex.: Claude, GPT, ou mesmo o Gemma 4 31B base com um harness bem afinado) para resolver tarefas do SWE-bench *dentro de um harness idêntico ao `swegemma`*. Grave cada passo: o pensamento interno, a chamada de ferramenta, a observação e a próxima ação.
2. **Máscara de tokens de ferramenta**: Durante o treino, **não calcule a loss nos tokens gerados pelo ambiente** (outputs das ferramentas). Apenas os tokens gerados pelo próprio modelo (pensamento e chamadas de ferramenta) devem contribuir para a loss. Isto evita que o aluno aprenda a "prever" saídas de ferramentas e concentra o aprendizado na **política de decisão** do agente.
3. **Formato de duas fases**: Uma abordagem robusta é dividir cada trajetória em **fase de raciocínio** (o modelo pensa antes de agir) e **fase de ação** (a chamada de ferramenta). Treine o modelo para primeiro produzir um pensamento estruturado e depois a ação correspondente, replicando o comportamento do professor.

### 🧬 Alinhamento de Características: Transferir o "Como Pensar"

Com acesso aos pesos do professor, o **alinhamento de características** (*feature-based distillation*) permite transferir a **geometria funcional** interna do professor — como ele representa o código, a sintaxe e as relações entre tokens — para o aluno. Isto é especialmente valioso em programação, onde um único token errado pode quebrar uma solução.

**Técnicas específicas para código:**

*   **Alinhamento de atenção causal (LeaF)**: Identifique os "tokens de confusão" que desviam a atenção do aluno e **pode-os durante a destilação**. Isto força o aluno a alinhar a sua atenção com os tokens de contexto que o professor considera verdadeiramente críticos para a tarefa.
*   **Destilação on-policy de representações (OPRD)**: Em vez de alinhar representações em dados off-policy, alinhe os *hidden states* do aluno e do professor **nas mesmas sequências geradas pelo aluno**. Isto elimina o ruído de amostragem e fornece informação estrutural mais rica por camada, resultando num treino mais rápido e com menos memória.
*   **Projeção para espaço comum**: Como o Gemma 4 31B (aluno) pode ter uma dimensão escondida diferente da do professor, aprenda uma **projeção linear** que mapeia as ativações do aluno para o espaço do professor. Treine esta projeção em conjunto com os adapters LoRA, usando uma loss de similaridade (ex.: MSE ou CKA) nos estados escondidos de camadas intermédias.

### 📋 Receita de Treino em Duas Fases

Inspire-se na receita **SWE-Swiss**, que decompõe a resolução de issues em três habilidades centrais: **Localização**, **Reparação** e **Geração de Testes Unitários**.

**Fase 1 — Supervised Fine-Tuning (SFT) com dados multi-tarefa:**
*   **Localização**: Treine o modelo para identificar os ficheiros e funções relevantes para a issue.
*   **Reparação**: Treine o modelo para gerar o patch de correção.
*   **Geração de Testes Unitários**: Treine o modelo para escrever testes que validem a correção.
*   Combine dados das três tarefas no mesmo treino. O SWE-Swiss mostra que esta decomposição eleva a taxa de resolução de **11.8% para 36.0%** apenas com SFT. *[Verified 2026-10-25 in `Docs/referencias/swe-swiss_2026.findings-acl.790.pdf` (Findings of ACL 2026): 11.8 -> 36.0 -> 45.0 on SWE-bench Verified, base Qwen2.5-32B-Instruct, not Gemma.]* 

**Fase 2 — Reinforcement Learning (RL) com feedback de execução:**
*   Após o SFT, aplique RL com **recompensas verificáveis** (ex.: o patch resolve a issue? os testes passam?). O SWE-Swiss demonstra que esta fase adiciona **+9.0 pontos percentuais**, elevando a performance single-patch para **45.0%**. *[Verified 2026-10-25 in the same PDF: 36.0 -> 45.0 single-patch. Base model Qwen2.5-32B-Instruct, 10,254 SFT samples.]*
*   Como não tem GPU local, pode usar o **Thunder Compute** para correr o RL, ou optar por **test-time scaling** (gerar múltiplos candidatos e selecionar o melhor) se o orçamento for limitado.

### ⚙️ Configuração de LoRA e Otimização de Memória

Com **até 8 adapters LoRA**, pode especializar o modelo em diferentes subtarefas (ex.: um adapter para localização, outro para reparação, outro para testes) ou usar um único adapter maior.

*   **QLoRA para treino**: O Gemma 4 31B em QLoRA cabe em **~22 GB**, o que é viável numa **L4 (24 GB)** ou no Kaggle (30h/semana). Use quantização 4-bit com double quantization e paged optimizers para evitar picos de memória.
*   **Rank e alvo**: Para tarefas de código, um **rank `r=32`** com `target_modules` em todas as camadas lineares (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`) é um bom ponto de partida. Ajuste conforme o número de adapters que planeia usar.
*   **Máscara de tokens de ferramenta**: Reforce: **não treine nos tokens de observação do ambiente**. Apenas nos tokens gerados pelo modelo. Isto é essencial para que o aluno aprenda a **política de ação**, não a prever saídas de ferramentas.

### 🛠️ Otimização do Harness `swegemma` e das 9 Ferramentas

O harness é **tão ou mais importante que o modelo**. Estudos mostram que o mesmo modelo pode ter taxas de resolução entre **5% e mais de 30%** dependendo exclusivamente do design do harness.

*   **Alinhe o treino com o harness final**: Como não pode mudar as 9 ferramentas, **treine o modelo a usá-las exatamente como estão definidas**. Gere trajetórias do professor usando o **mesmo harness `swegemma`** e as mesmas ferramentas. O modelo deve aprender o **formato exato** das chamadas de ferramenta (nomes, parâmetros, sintaxe).
*   **Ferramentas pré-definidas vs. bash-only**: A investigação sugere que **ferramentas pré-definidas melhoram o desempenho para modelos "fracos em bash"**, enquanto interfaces bash-only reduzem custo para modelos capazes. Como as 9 ferramentas são fixas, o foco deve ser **ensinar o modelo a mapear intenções para essas ferramentas específicas**.
*   **Contexto de 32k**: Treine com sequências que se aproximem do limite de 32k. Use **packing** (concatenar múltiplas trajetórias curtas numa sequência) para maximizar a utilização do contexto e ensinar o modelo a gerir janelas longas.

### 💻 Estratégia de Recursos e Pipeline de Execução

Sem GPU local, a estratégia é usar **Kaggle (30h/semana)** para experimentação e **Thunder Compute (~$0.35/h)** para treinos mais longos.

1.  **Preparação de dados (Kaggle)**: Use o Kaggle para gerar trajetórias sintéticas com o professor, filtrar dados de baixa qualidade e pré-processar os datasets. 30h/semana é suficiente para esta fase.
2.  **Treino SFT (Thunder Compute)**: Corra o treino QLoRA no Thunder Compute. Com 4× L4, pode treinar um adapter LoRA rank 32 num Gemma 4 31B em algumas horas, dependendo do tamanho do dataset.
3.  **Validação local (Kaggle)**: Avalie o modelo no harness `swegemma` usando o Kaggle (inferência em 4-bit). Isto permite iterar rapidamente antes de submeter.
4.  **Submissão final**: A submissão em YAML com < 3 GiB deve conter o **modelo base quantizado** + os **adapters LoRA** + a **configuração do harness**. Como o modelo base é fixo (Gemma 4 31B), o tamanho dos adapters é mínimo (centenas de MB), deixando espaço para a configuração do harness.

### 🎯 Resumo das Apostas Prioritárias

| Prioridade | Técnica | Porquê |
| :--- | :--- | :--- |
| **1** | **Destilação de trajetórias de agente** | Única forma de transferir o comportamento multi-turno (reason-act-observe) essencial para SWE-bench. |
| **2** | **Máscara de tokens de ferramenta** | Evita que o aluno aprenda a prever o ambiente em vez de agir. |
| **3** | **SFT multi-tarefa (Localização + Reparação + Testes)** | Decompõe o problema e eleva a taxa de resolução de ~12% para ~36%. |
| **4** | **Alinhamento de características (LeaF, OPRD)** | Transfere a "geometria funcional" do professor, crucial para a sensibilidade sintática do código. |
| **5** | **QLoRA com rank 32** | Permite treinar o Gemma 4 31B numa L4 (24 GB) ou Kaggle. |
| **6** | **RL com recompensas de execução (se houver orçamento)** | Adiciona +9 pp após o SFT, mas requer computação extra. |

O caminho é claro: **destilar o comportamento de agente** (não apenas o raciocínio), **alinhar as representações internas** para código, **treinar com QLoRA** dentro das restrições de memória, e **otimizar para o harness `swegemma`** como se fosse parte do modelo. Com esta combinação, um Gemma 4 31B afinado pode alcançar taxas de resolução competitivas no SWE-bench, mesmo partindo de uma base que, sozinha, pontua cerca de 52%.
