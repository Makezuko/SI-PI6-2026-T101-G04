# 1. Contexto — TalentMatch AI

O TalentMatch AI apoia recrutadores na organização de vagas e currículos e na triagem documental. A comparação auxilia a revisão humana; não é uma decisão automática de contratação. O escopo inclui cadastro de vagas, recebimento de PDFs, análise e apresentação de resultados. Autenticação e persistência dependem do Supabase; seleção final e contratação estão fora do escopo.

O fluxo atual é PDF → NER e extração híbrida → Sentence Transformer e cosseno para recuperar evidências → Qwen para avaliar a sustentação documental → aderência ponderada → ranking. Recuperar um trecho semanticamente próximo não significa que o requisito foi atendido. O Gemini é opcional e produz parecer textual sem alterar a nota. Por exemplo, a fachada primeiro calcula as decisões e depois gera a justificativa:

```python
result = evaluate_batch(
    safe_requirements,
    results,
    inputs,
    adapter,
    strategy=active_strategy,
)
```

A [chamada (L150-L156)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/facade.py#L150-L156) avalia os requisitos; a [geração posterior do parecer (L171-L179)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/facade.py#L171-L179) recebe o resultado. O [cálculo de aderência (L13-L17)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/adherence.py#L13-L17) exclui cossenos. A sequência detalhada e demais evidências estão em [arquitetura](3-arquitetura.md).

O Projeto Integrador já fornecia a aplicação Flask, a integração Supabase, o gerenciamento de vagas e currículos e o processamento de linguagem. Na disciplina de Arquitetura, a equipe documentou contexto, qualidade e decisões, organizou diagramas e refatorou responsabilidades existentes. A separação modular é gradual, não uma reimplementação completa.

Contribuições registradas: [PR #21](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/21) (contexto e qualidade), [#22](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/22) (arquitetura e ADR-0001), [#23](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/23) (SRP), [#33](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/33) (OCP/LSP), [#34](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/34) (GoF e ADR-0005), [#38](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/38) (perfil, ISP/DIP), [#41](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/41) (diagramas e ADR-0003), [#42](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/42) (Ruff), [#43](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/43) (ADR-0004, transversal e conclusão), [#45](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/45) (ADR-0006 e revisão SOLID), [#47](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/47) (ADR-0007), [#48](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/48) (ajustes da suíte ADR-0005), [#50](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/50) (template de PR) e [#51](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/51) (Clean Code). A autoria e os limites das refatorações são detalhados em [SOLID](4-solid.md).
