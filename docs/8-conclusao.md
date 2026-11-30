# 8. Conclusão

## 8.1 Considerações finais

O desenvolvimento do TalentMatch AI teve como objetivo apoiar o processo de recrutamento e seleção por meio da análise de currículos e da identificação de compatibilidade entre candidatos e requisitos de vagas. O sistema já possuía funcionalidades de gerenciamento de vagas, currículos e processamento de linguagem natural antes do início das atividades da disciplina de Arquitetura de Software.

Durante a disciplina, o trabalho concentrou-se na análise da arquitetura existente e na implementação de melhorias que favorecessem a manutenibilidade, a organização dos componentes, a extensibilidade e a qualidade do software, sem exigir uma reestruturação completa da aplicação.

## 8.2 Resultados alcançados

A análise arquitetural identificou o sistema como uma aplicação monolítica modular desenvolvida em Flask, com responsabilidades distribuídas entre aplicação web, processamento, persistência e testes.

A partir dessa análise, foram realizadas melhorias e documentadas decisões relacionadas à evolução da arquitetura, incluindo:

- Separação de responsabilidades por meio de refatorações pontuais;
- Aplicação de princípios SOLID em componentes identificados;
- Implementação de padrões de projeto GoF em etapas do processamento de currículos;
- Criação e manutenção de testes automatizados para verificar comportamentos e contratos;
- Documentação das decisões arquiteturais por meio de ADRs;
- Elaboração de diagramas arquiteturais e de sequência;
- Análise e documentação de atributos de qualidade, considerando segurança, manutenibilidade e desempenho;
- Implementação e documentação de mecanismos de observabilidade, incluindo rastreamento de execuções e eventos técnicos;
- Configuração de ferramentas de análise estática e padronização de código;
- Organização da documentação técnica e dos procedimentos de execução do projeto.

As melhorias realizadas contribuíram para tornar partes do sistema mais organizadas, testáveis e extensíveis, permitindo que novas funcionalidades e alterações sejam incorporadas de maneira mais controlada.

## 8.3 Contribuições arquiteturais

A aplicação dos princípios SOLID e dos padrões GoF permitiu identificar e tratar pontos de acoplamento presentes no sistema.

A extração da função `format_display_date()` contribuiu para a centralização de uma responsabilidade compartilhada, evitando duplicação de lógica de formatação e possibilitando a validação de seu comportamento por testes automatizados.

A aplicação dos princípios Interface Segregation Principle (ISP) e Dependency Inversion Principle (DIP) contribuiu para a avaliação e melhoria das dependências entre componentes, buscando contratos mais específicos e menor acoplamento às implementações concretas.

O padrão Strategy no cálculo de aderência documental possibilitou a utilização de diferentes estratégias de pontuação por meio de um contrato comum. Essa abordagem favorece a extensão das regras de cálculo sem exigir alterações diretas na função central.

O padrão Factory Method foi aplicado à criação dos adaptadores de avaliação contextual, reduzindo o acoplamento entre o fluxo de processamento e os backends de inferência.

O padrão Facade foi utilizado para centralizar a orquestração do pipeline de análise de currículos, reunindo etapas de extração, anonimização, processamento semântico, avaliação contextual e geração de justificativas.

Além das refatorações, foram elaborados diagramas arquiteturais, incluindo representações C4, diagramas de sequência e diagramas relacionados aos padrões de projeto utilizados, permitindo visualizar a organização do sistema e as interações entre seus componentes.

A configuração de ferramentas de análise estática e a implementação de observabilidade também contribuíram para a padronização, identificação de problemas e rastreabilidade das execuções.

Essas mudanças demonstram como princípios e padrões arquiteturais podem ser aplicados a problemas concretos do sistema, contribuindo para sua evolução incremental.

### Rastreabilidade das contribuições

- **SRP:** refatoração de `format_display_date()` e seus testes no [PR #23](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/23).
- **SOLID:** OCP/LSP no [PR #33](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/33) e ISP/DIP no [PR #38](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/38); as evidências e os snippets estão em [docs/4-solid.md](4-solid.md).
- **GoF:** Strategy, Factory Method e Facade no [PR #34](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/34), detalhados em [docs/6-gof.md](6-gof.md).
- **Diagramas arquiteturais:** C4, sequência e padrões GoF no [PR #41](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/41).
- **Ruff:** configuração de lint e formatação no [PR #42](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/42).
- **Observabilidade e documentação transversal:** instrumentação e documentação do padrão no [PR #43](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/43).
- **ADR-0003:** registro da aceitação após a aprovação da implementação no [PR #44](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/44).
- **Arquitetura e SOLID:** atualização da arquitetura, diagramas e evidências dos princípios no [PR #45](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/45).
- **GoF:** atualização dos links permanentes e sincronização dos diagramas no [PR #46](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/46).
- **Persistência:** inclusão do ADR-0007 sobre dados no Supabase e análises versionadas no [PR #47](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/47).
- **Testes e matching:** correções da suíte e ajustes relacionados ao ADR-0005 no [PR #48](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/48).
- **Strategy:** reforço da justificativa, das evidências de testes e da análise de custo no [PR #49](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/49).
- **Processo de contribuição:** inclusão do template de Pull Request no [PR #50](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/50).
- **Clean Code:** complementação da documentação sobre comentários, acoplamento e lint no [PR #51](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/51).

## 8.4 Qualidade e validação

Os testes automatizados foram utilizados para verificar comportamentos específicos das refatorações, regras de cálculo, contratos entre estratégias e etapas do processamento contextual.

Na validação executada em 30/11/2026, o comando `python -m unittest discover -s tests` executou 255 testes e terminou com `OK`, em 3,440 segundos. A execução complementar com `python -m pytest -q` registrou 255 testes aprovados e 106 subtestes aprovados, em 11,87 segundos.

As verificações estáticas também foram concluídas com sucesso: `ruff check app src` retornou `All checks passed!`, e `ruff format --check app src` confirmou que os 38 arquivos já estavam formatados.

Os resultados confirmam a aprovação da suíte automatizada e das verificações Ruff no ambiente local. Entretanto, esses resultados não substituem a validação no Supabase real: a aplicação das migrações e das políticas RLS ainda precisa ser confirmada pela equipe. Outros atributos de qualidade que dependem de validação específica também devem continuar sendo acompanhados.

A configuração de ferramentas de análise estática também contribuiu para identificar inconsistências e padronizar aspectos do código. Entretanto, a utilização dessas ferramentas não substitui a validação funcional, os testes de integração e a avaliação dos requisitos de qualidade.

A documentação das decisões arquiteturais permitiu registrar justificativas, alternativas consideradas, consequências e limitações, contribuindo para a rastreabilidade das mudanças realizadas.

## 8.5 Limitações, dificuldades e aprendizados

Durante a evolução do projeto, foram identificadas dificuldades relacionadas à integração entre componentes preexistentes, à manutenção dos contratos utilizados pela aplicação e à validação de funcionalidades que dependem de modelos, configurações e serviços externos.

A execução de testes de integração evidenciou que alterações localizadas podem afetar outros componentes do sistema, reforçando a importância da validação contínua e da análise de dependências antes da incorporação de mudanças.

Também foi observado que a documentação arquitetural precisa acompanhar a implementação para permanecer útil como referência para desenvolvedores. A elaboração e revisão de ADRs, diagramas e documentação técnica exigiram análise do comportamento real do sistema, e não apenas de sua estrutura planejada.

Como aprendizado, o trabalho reforçou a importância de combinar refatorações incrementais, testes automatizados, revisão de código e documentação. A aplicação isolada de um princípio ou padrão não garante, por si só, a qualidade do sistema; seus benefícios dependem de sua adequação ao contexto e da validação das mudanças realizadas.

## 8.6 O que faríamos diferente

Em uma nova execução do projeto, algumas práticas poderiam ser adotadas desde o início para reduzir dificuldades de integração e melhorar a validação das entregas:

- Estabelecer uma estratégia de testes de integração desde o início das atividades, executando a suíte completa antes e após cada mudança relevante;
- Definir contratos e responsabilidades entre componentes antes de realizar refatorações que afetem interfaces compartilhadas;
- Integrar as contribuições individuais com maior frequência, reduzindo o acúmulo de alterações e facilitando a identificação de conflitos;
- Priorizar a implementação e validação das melhorias arquiteturais antes de concentrar esforços na documentação final;
- Manter os diagramas, ADRs e documentação técnica sincronizados com o código ao longo do desenvolvimento;
- Automatizar verificações de qualidade e testes no fluxo de contribuição, facilitando a identificação de problemas antes da integração;
- Planejar melhor o tempo destinado à validação final, incluindo testes funcionais, integração e revisão da documentação.

Essas medidas poderiam tornar o processo de desenvolvimento mais previsível, facilitar a colaboração entre os integrantes e reduzir o risco de pendências de validação ao final do projeto.

## 8.7 Conclusão

O trabalho realizado demonstrou a importância da análise arquitetural e da aplicação gradual de boas práticas de engenharia de software em um sistema existente.

As refatorações, os princípios SOLID, os padrões de projeto, os testes automatizados, as ferramentas de qualidade e a documentação arquitetural contribuíram para melhorar a organização e a capacidade de evolução do TalentMatch AI, mantendo as funcionalidades previamente desenvolvidas.

A abordagem incremental adotada permitiu realizar melhorias sem exigir uma reestruturação completa do sistema, evidenciando que decisões arquiteturais fundamentadas, acompanhadas de testes e documentação, são essenciais para a manutenção e evolução contínua de aplicações de software.

Dessa forma, o projeto alcançou avanços na organização arquitetural e na qualidade de seus componentes. A suíte automatizada completa e as verificações Ruff foram aprovadas na validação local. Permanecem como atividades futuras a confirmação das migrações e políticas RLS no Supabase real, a disponibilização compartilhada dos pesos NER e a validação abrangente dos demais requisitos de qualidade.

## 8.8 Referências

- ABREU, Douglas Henrique Siqueira. *Estilos Arquiteturais de Software: guia de consulta*. 2026. Material didático da disciplina de Arquitetura de Software, fornecido pelo docente. Sem URL pública identificada.

- ASTRAL. *Ruff documentation*. s.d. Disponível em: https://docs.astral.sh/ruff/. Acesso em: 30 nov. 2026.

- BRASIL. Lei nº 13.709, de 14 de agosto de 2018. Lei Geral de Proteção de Dados Pessoais (LGPD). Disponível em: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm. Acesso em: 30 nov. 2026.

- BROWN, Simon. *The C4 model for visualising software architecture*. s.d. Disponível em: https://c4model.com/. Acesso em: 30 nov. 2026.

- INTERNATIONAL ORGANIZATION FOR STANDARDIZATION. *ISO/IEC 25010:2023 — Systems and software engineering — Systems and software Quality Requirements and Evaluation (SQuaRE) — Product quality model*. 2. ed. 2023. Disponível em: https://www.iso.org/standard/78176.html. Acesso em: 30 nov. 2026.

- MARTIN, Robert C. *Clean Code: A Handbook of Agile Software Craftsmanship*. 1. ed. Pearson, 2008. ISBN 9780136083252. Disponível em: https://www.pearson.com/en-us/subject-catalog/p/clean-code-a-handbook-of-agile-software-craftsmanship/P200000009044/9780136083252. Acesso em: 30 nov. 2026.

- MERMAID. *Mermaid documentation*. s.d. Disponível em: https://mermaid.js.org/intro/. Acesso em: 30 nov. 2026.

- REFACTORING.GURU. *Code Smells*. s.d. Disponível em: https://refactoring.guru/pt-br/refactoring/smells. Acesso em: 30 nov. 2026.

- REFACTORING.GURU. *Design Patterns*. s.d. Disponível em: https://refactoring.guru/pt-br/design-patterns. Acesso em: 30 nov. 2026.

- REFACTORING.GURU. *Refactoring Techniques*. s.d. Disponível em: https://refactoring.guru/pt-br/refactoring/techniques. Acesso em: 30 nov. 2026.

- SHVETS, Alexander. *Dive Into Design Patterns*. Refactoring.Guru, 2018. Disponível em: https://refactoring.guru/design-patterns/book. Acesso em: 30 nov. 2026.

- SUPABASE. *Row Level Security*. Supabase Documentation. s.d. Disponível em: https://supabase.com/docs/guides/database/postgres/row-level-security. Acesso em: 30 nov. 2026.