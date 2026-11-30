# 2. Atributos de qualidade

Com base na ISO/IEC 25010:2023, priorizam-se **segurança**, **manutenibilidade** e **eficiência de desempenho**, respectivamente, pelo tratamento de dados pessoais (LGPD em currículos e sessões), pela evolução frequente das regras de análise/integrações e pelo custo computacional da inferência local de linguagem. Outros atributos da norma — como **portabilidade** e **compatibilidade** — ficaram em segundo plano porque o sistema é uma aplicação web própria com stack fixa (Flask + Supabase + modelos locais), sem requisito de rodar em múltiplos ambientes heterogêneos ou interoperar com sistemas legados externos. Abreu (2026, seções 2.3 e 2.4, p. 13–14) trata atributos como propriedades mensuráveis, recomenda cenários verificáveis e relaciona escolhas arquiteturais a trade-offs. Aqui distinguimos expectativa de resultado medido.

**Referência:** ABREU, Douglas Henrique Siqueira. *Estilos Arquiteturais de Software: guia de consulta*. 2026. Material da disciplina, fornecido pelo professor; não foi identificada URL institucional acessível.

## Segurança

Currículos e perfis contêm dados pessoais. A configuração de sessão inclui:

```python
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true',
```

[Configuração de sessão (L26-L28)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/__init__.py#L26-L28) mostra os atributos do cookie; `Secure` depende de configuração. **Decisões:** [ADR-0006 aceito](../adrs/0006-protecao-sessao.md) (proteção dos cookies de sessão) e [ADR-0007 aceito](../adrs/0007-dados-supabase-analises-versionadas.md) (acesso isolado por proprietário/RLS e versionamento das análises no Supabase). **Cenário:** após login em implantação HTTPS configurada, a equipe inspeciona `Set-Cookie`. **Medida e expectativa:** contar os três atributos `HttpOnly`, `SameSite=Lax` e `Secure`; espera-se encontrar 3 de 3. **Resultado medido:** não medido em ambiente HTTPS real nesta entrega. Implantação, acesso de outros usuários e RLS reais exigem validação integrada; testes com Supabase simulado não comprovam RLS real.

## Manutenibilidade

A evolução de políticas de aderência, modelos e integrações torna essencial limitar o impacto de mudanças. O [ADR-0002](../adrs/0002-persistencia.md) registra a separação da persistência do perfil; o [ADR-0003](../adrs/0003-organizacao-interna.md) define a organização interna entre borda web e núcleo modular; e o [ADR-0005](../adrs/0005-estrategia-matching.md) isola políticas de pontuação, criação de adaptadores e orquestração em Strategy, Factory Method e Facade. Na atualização de perfil, a operação recebe contratos específicos:

```python
def update_profile_account(
    auth_writer: ProfileAuthWriter,
    profile_store: ProfilePersistence,
```

[Fluxo de perfil (L421-L423)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/routes.py#L421-L423) demonstra essa dependência. **Cenário:** em teste sem infraestrutura externa, substituir os dois colaboradores por duplos e atualizar o perfil. **Medida e expectativa:** verificar as duas chamadas e o perfil resultante no [teste de contratos (L307-L362)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/tests/test_web_filters.py#L307-L362); espera-se que as asserções passem. **Resultado medido:** **38/38 testes aprovados** em `tests/test_web_filters.py` e **254/254 na suíte completa** automatizada. Facilidade de mudanças futuras e integração real não são medidas isoladamente por esse teste.

## Eficiência de desempenho

Análises de linguagem podem consumir recursos e tempo. O [ADR-0001](../adrs/0001-estrutura-geral.md) mantém uma aplicação principal e considera avaliar processamento assíncrono se medições justificarem. A execução local e síncrona também está formalizada no [ADR-0004 aceito](../adrs/0004-implantacao.md). Essa abordagem simplifica a implantação e a operação, mas limita a concorrência e pode aumentar o tempo de resposta. A fachada coordena o acesso aos modelos com um lock reentrante:

```python
        with self._lock:
            with stage("input_extraction"):
```

[Fachada (L59-L60)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/src/matching/facade.py#L59-L60) demonstra a região coordenada; [configuração do lock (L23)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/app/analysis.py#L23) e sua [injeção na fachada (L114)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/app/analysis.py#L114) serializam o uso dos modelos no processo. O lock controla concorrência, mas não comprova baixa latência, vazão nem isolamento de falhas.

**Cenário e medida proposta:** no ambiente de demonstração, processar um currículo para uma vaga com cinco requisitos e medir o tempo total da análise, do início do processamento até seu resultado. Registrar separadamente a primeira execução, incluindo o carregamento dos modelos, e uma execução posterior no mesmo processo, com os modelos já carregados. Anotar CPU, memória e eventual GPU, versões e revisões dos modelos e do runtime, backend, sistema operacional, tamanho do currículo, configuração do parecer opcional e carga concorrente. Manter as condições comparáveis e registrar falhas ou indisponibilidade de serviços externos; os resultados representarão somente esse cenário, não capacidade geral sob carga.

**Resultado:** Latência ainda não medida neste cenário; a meta será definida após medição de referência no ambiente de demonstração. Fila e processamento assíncrono são propostas, não implementação atual.

## Trade-off assumido

Seguindo Abreu (2026, seção 2.4), o grupo **piorou de propósito a eficiência de desempenho sob concorrência (latência e vazão)** ao executar a análise de currículos de forma **síncrona e local no mesmo processo Flask**, serializada pelo lock reentrante `MODEL_LOCK` ([app/analysis.py (L23)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/app/analysis.py#L23) e [src/matching/facade.py (L59-L60)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/src/matching/facade.py#L59-L60) / [(L139)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d4197a93a17e4d0a7989d2b2a0b3f40c483a23ca/src/matching/facade.py#L139)).

Em troca dessa perda deliberada de paralelismo, o projeto ganhou:

- **Segurança e privacidade local ([ADR-0004](../adrs/0004-implantacao.md)):** o texto bruto dos currículos é processado e anonimizado localmente (NER, embeddings e Qwen locais), evitando expor dados pessoais a serviços externos para a decisão de aderência.
- **Manutenibilidade e simplicidade operacional ([ADR-0001](../adrs/0001-estrutura-geral.md) e [ADR-0003](../adrs/0003-organizacao-interna.md)):** elimina a complexidade de operar filas, brokers, workers distribuídos e sincronização de estado assíncrono em um sistema de equipe reduzida, mantendo depuração, testes e implantação em um único serviço.
