A transferência de conhecimento profunda e estruturada, baseada em características, é a chave para criar agentes de programação especializados e eficientes. Em vez de apenas imitar as respostas finais de um modelo maior, esta abordagem foca em transferir o **"raciocínio" interno** do professor — a forma como ele representa e manipula a sintaxe, a semântica e a lógica de programação.

Esta orientação para a programação manifesta-se em várias frentes, desde o alinhamento de representações internas até à destilação de comportamentos complexos de agentes.

### 🎯 Porque a Programação Exige uma Destilação Diferente?

A programação é um domínio único que impõe desafios específicos à destilação:

*   **Raciocínio multi-step e composicional**: Um programa é uma cadeia de operações lógicas. O professor precisa de "pensar" em múltiplos passos, e o aluno deve aprender essa estrutura, não apenas o resultado final.
*   **Sensibilidade à sintaxe e semântica**: Um único token errado (uma vírgula, um parêntese) pode quebrar todo o programa. O alinhamento de características ajuda a transferir a atenção do professor a estes detalhes críticos.
*   **Uso de ferramentas e ambiente**: Agentes de programação modernos interagem com o sistema de ficheiros, executam testes e usam o terminal. A destilação precisa de capturar estas **sequências de ações** (trajectórias), não apenas o código final.

### 🧬 Como o Alinhamento de Características é Adaptado para Código

O princípio central mantém-se: alinhar os estados internos (hidden states) do aluno com os do professor. No entanto, a aplicação é adaptada:

*   **Alinhamento de Atenção Causal (LeaF)**: O método **LeaF** (Learning to Focus) identifica "tokens de confusão" que distraem o aluno. Ao podar esses tokens durante a destilação, o aluno é forçado a alinhar a sua **atenção** com os tokens de contexto que o professor considera verdadeiramente críticos para a tarefa. Em benchmarks de geração de código, esta técnica trouxe melhorias médias de **2.48% no HumanEval+** *[domínio matemática/código geral, não SWE; PDF arquivado em `Docs/arquivo/`; valor não transferível para o harness]*.
*   **Alinhamento de Representações On-Policy (OPRD)**: O **OPRD** (On-Policy Representation Distillation) alinha os hidden states do aluno e do professor **no mesmo rollout** (i.e., nas mesmas sequências geradas). Isto elimina o ruído de amostragem e fornece informação estrutural mais rica por camada, resultando num treino **1.44x mais rápido** e com **54% menos memória** em comparação com métodos de destilação de logits.
*   **Transferência da Geometria Funcional (Flex-KD)**: O **Flex-KD** foca-se em transferir apenas as **direções funcionais dominantes** do professor — as dimensões que mais contribuem para o output. Isto é crucial quando o aluno é muito mais pequeno que o professor, permitindo uma transferência de conhecimento eficaz mesmo com grandes discrepâncias dimensionais. *[NÃO VERIFICADO: o PDF `2602.06486` é o JADE, não o Flex-KD. Além disso, com professor e aluno de igual largura (d_T = d_S) o método não se aplica; ver `KD-GAE/AUDITORIA_adequacao.md`]*

### 🛠️ Destilação de Comportamentos de Agentes de Programação

Para além do código estático, a destilação baseada em características orienta-se para **comportamentos agênticos** complexos:

*   **Destilação de Habilidades (Skill Distillation)**: Em vez de transferir pesos, esta abordagem extrai **habilidades reutilizáveis** (skills) a partir de trajectórias bem-sucedidas do professor. Estas habilidades são então compiladas em documentos de texto (ex.: ficheiros `SKILL.md`) que são injetados no prompt do aluno. O aluno aprende, assim, os **procedimentos operacionais** do professor, como "como depurar um erro" ou "como escrever um teste unitário".
*   **Destilação de Harness (Harness-Zero)**: Um **harness** é o sistema que permite ao agente interagir com o ambiente (shell, ficheiros, etc.). O **Harness-Zero** destila os **benefícios induzidos por um harness otimizado** diretamente para os pesos do modelo. O objetivo é que o aluno seja capaz de manter o desempenho mesmo quando implementado com um harness mínimo. Em testes com o SpreadsheetBench, esta técnica elevou a taxa de sucesso de **23.3% para 44.3%**.
*   **Destilação Multi-Agente (MapCoder-Lite)**: Sistemas multi-agente de codificação (com agentes especializados em planeamento, codificação, depuração) são poderosos, mas computacionalmente caros. O **MapCoder-Lite** destila o raciocínio complexo de um sistema multi-agente num **único modelo de 7B**. Através de uma metodologia de três pilares (destilação de trajectórias, correção supervisionada e fine-tuning LoRA), o modelo pequeno mais do que **duplica a precisão no xCodeEval** (de 13.2% para 28.3%), eliminando falhas de formato e reduzindo o uso de memória GPU e o tempo de geração em **4x** em comparação com um modelo de 32B.

### 📊 Resultados e Benchmarks

A eficácia desta orientação para a programação é validada por ganhos consistentes em benchmarks especializados:

| Técnica | Domínio | Resultado |
| :--- | :--- | :--- |
| **MapCoder-Lite** | Programação competitiva | Precisão no xCodeEval: 13.2% → **28.3%** (mais que duplica) |
| **LeaF** | Geração de código | Ganho médio de **2.48%** no HumanEval+ |
| **Harness-Zero** | Tarefas agênticas | Taxa de sucesso no SpreadsheetBench: 23.3% → **44.3%** |
| **AMR-Evol** | Geração de código | **+3.0 pontos** no HumanEval-Plus e **+1.0 ponto** no MBPP-Plus |

### 💎 Resumo

A destilação baseada em características para agentes de programação vai muito além de alinhar vetores. Ela adapta o processo para capturar a **essência do raciocínio de programação** — a atenção à sintaxe, a lógica multi-step e as interações com o ambiente. Desde o alinhamento de mapas de atenção para evitar distrações (LeaF), até à destilação de trajectórias complexas de sistemas multi-agente (MapCoder-Lite) ou a transferência de comportamentos de harness (Harness-Zero), o objetivo é sempre o mesmo: **transferir a "sabedoria" operacional do professor** para um aluno mais pequeno e eficiente, mantendo a sua capacidade de resolver problemas de programação do mundo real.A transferência de conhecimento profunda e estruturada, baseada em características, é a chave para criar agentes de programação especializados e eficientes. Em vez de apenas imitar as respostas finais de um modelo maior, esta abordagem foca em transferir o **"raciocínio" interno** do professor — a forma como ele representa e manipula a sintaxe, a semântica e a lógica de programação.

Esta orientação para a programação manifesta-se em várias frentes, desde o alinhamento de representações internas até à destilação de comportamentos complexos de agentes.

### 🎯 Porque a Programação Exige uma Destilação Diferente?

A programação é um domínio único que impõe desafios específicos à destilação:

*   **Raciocínio multi-step e composicional**: Um programa é uma cadeia de operações lógicas. O professor precisa de "pensar" em múltiplos passos, e o aluno deve aprender essa estrutura, não apenas o resultado final.
*   **Sensibilidade à sintaxe e semântica**: Um único token errado (uma vírgula, um parêntese) pode quebrar todo o programa. O alinhamento de características ajuda a transferir a atenção do professor a estes detalhes críticos.
*   **Uso de ferramentas e ambiente**: Agentes de programação modernos interagem com o sistema de ficheiros, executam testes e usam o terminal. A destilação precisa de capturar estas **sequências de ações** (trajectórias), não apenas o código final.

### 🧬 Como o Alinhamento de Características é Adaptado para Código

O princípio central mantém-se: alinhar os estados internos (hidden states) do aluno com os do professor. No entanto, a aplicação é adaptada:

*   **Alinhamento de Atenção Causal (LeaF)**: O método **LeaF** (Learning to Focus) identifica "tokens de confusão" que distraem o aluno. Ao podar esses tokens durante a destilação, o aluno é forçado a alinhar a sua **atenção** com os tokens de contexto que o professor considera verdadeiramente críticos para a tarefa. Em benchmarks de geração de código, esta técnica trouxe melhorias médias de **2.48% no HumanEval+** *[domínio matemática/código geral, não SWE; PDF arquivado em `Docs/arquivo/`; valor não transferível para o harness]*.
*   **Alinhamento de Representações On-Policy (OPRD)**: O **OPRD** (On-Policy Representation Distillation) alinha os hidden states do aluno e do professor **no mesmo rollout** (i.e., nas mesmas sequências geradas). Isto elimina o ruído de amostragem e fornece informação estrutural mais rica por camada, resultando num treino **1.44x mais rápido** e com **54% menos memória** em comparação com métodos de destilação de logits.
*   **Transferência da Geometria Funcional (Flex-KD)**: O **Flex-KD** foca-se em transferir apenas as **direções funcionais dominantes** do professor — as dimensões que mais contribuem para o output. Isto é crucial quando o aluno é muito mais pequeno que o professor, permitindo uma transferência de conhecimento eficaz mesmo com grandes discrepâncias dimensionais. *[NÃO VERIFICADO: o PDF `2602.06486` é o JADE, não o Flex-KD. Além disso, com professor e aluno de igual largura (d_T = d_S) o método não se aplica; ver `KD-GAE/AUDITORIA_adequacao.md`]*

### 🛠️ Destilação de Comportamentos de Agentes de Programação

Para além do código estático, a destilação baseada em características orienta-se para **comportamentos agênticos** complexos:

*   **Destilação de Habilidades (Skill Distillation)**: Em vez de transferir pesos, esta abordagem extrai **habilidades reutilizáveis** (skills) a partir de trajectórias bem-sucedidas do professor. Estas habilidades são então compiladas em documentos de texto (ex.: ficheiros `SKILL.md`) que são injetados no prompt do aluno. O aluno aprende, assim, os **procedimentos operacionais** do professor, como "como depurar um erro" ou "como escrever um teste unitário".
*   **Destilação de Harness (Harness-Zero)**: Um **harness** é o sistema que permite ao agente interagir com o ambiente (shell, ficheiros, etc.). O **Harness-Zero** destila os **benefícios induzidos por um harness otimizado** diretamente para os pesos do modelo. O objetivo é que o aluno seja capaz de manter o desempenho mesmo quando implementado com um harness mínimo. Em testes com o SpreadsheetBench, esta técnica elevou a taxa de sucesso de **23.3% para 44.3%**.
*   **Destilação Multi-Agente (MapCoder-Lite)**: Sistemas multi-agente de codificação (com agentes especializados em planeamento, codificação, depuração) são poderosos, mas computacionalmente caros. O **MapCoder-Lite** destila o raciocínio complexo de um sistema multi-agente num **único modelo de 7B**. Através de uma metodologia de três pilares (destilação de trajectórias, correção supervisionada e fine-tuning LoRA), o modelo pequeno mais do que **duplica a precisão no xCodeEval** (de 13.2% para 28.3%), eliminando falhas de formato e reduzindo o uso de memória GPU e o tempo de geração em **4x** em comparação com um modelo de 32B.

### 📊 Resultados e Benchmarks

A eficácia desta orientação para a programação é validada por ganhos consistentes em benchmarks especializados:

| Técnica | Domínio | Resultado |
| :--- | :--- | :--- |
| **MapCoder-Lite** | Programação competitiva | Precisão no xCodeEval: 13.2% → **28.3%** (mais que duplica) |
| **LeaF** | Geração de código | Ganho médio de **2.48%** no HumanEval+ |
| **Harness-Zero** | Tarefas agênticas | Taxa de sucesso no SpreadsheetBench: 23.3% → **44.3%** |
| **AMR-Evol** | Geração de código | **+3.0 pontos** no HumanEval-Plus e **+1.0 ponto** no MBPP-Plus |

### 💎 Resumo

A destilação baseada em características para agentes de programação vai muito além de alinhar vetores. Ela adapta o processo para capturar a **essência do raciocínio de programação** — a atenção à sintaxe, a lógica multi-step e as interações com o ambiente. Desde o alinhamento de mapas de atenção para evitar distrações (LeaF), até à destilação de trajectórias complexas de sistemas multi-agente (MapCoder-Lite) ou a transferência de comportamentos de harness (Harness-Zero), o objetivo é sempre o mesmo: **transferir a "sabedoria" operacional do professor** para um aluno mais pequeno e eficiente, mantendo a sua capacidade de resolver problemas de programação do mundo real.
