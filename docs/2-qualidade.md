# 2. Atributos de qualidade

Priorizam-se segurança, manutenibilidade e eficiência de desempenho, respectivamente, pelo tratamento de dados pessoais, pela evolução do projeto e pelo custo do processamento de currículos. Abreu (2026, seções 2.3 e 2.4, p. 13–14) trata atributos como propriedades mensuráveis, recomenda cenários verificáveis e relaciona escolhas arquiteturais a trade-offs. Aqui distinguimos expectativa de resultado medido.

**Referência:** ABREU, Douglas Henrique Siqueira. *Estilos Arquiteturais de Software: guia de consulta*. 2026. Material da disciplina, fornecido pelo professor; não foi identificada URL institucional acessível.

## Segurança

Currículos e perfis contêm dados pessoais. A configuração de sessão inclui:

```python
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true',
```

[Configuração de sessão (L26-L28)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/__init__.py#L26-L28) mostra os atributos do cookie; `Secure` depende de configuração. **Decisão:** [ADR-0006 proposto](../adrs/0006-protecao-sessao.md), que registra a configuração já implementada. **Cenário:** após login em implantação HTTPS configurada, a equipe inspeciona `Set-Cookie`. **Medida e expectativa:** contar os três atributos `HttpOnly`, `SameSite=Lax` e `Secure`; espera-se encontrar 3 de 3. **Resultado medido:** não medido nesta tarefa. Implantação, acesso de outros usuários e RLS reais exigem validação integrada; testes com Supabase simulado não comprovam RLS real.

## Manutenibilidade

A evolução de políticas e integrações torna importante limitar o impacto de mudanças. O [ADR-0002](../adrs/0002-persistencia.md) registra a separação da persistência do perfil. A operação recebe contratos específicos:

```python
def update_profile_account(
    auth_writer: ProfileAuthWriter,
    profile_store: ProfilePersistence,
```

[Fluxo de perfil (L421-L423)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/routes.py#L421-L423) demonstra essa dependência. **Cenário:** em teste sem infraestrutura externa, substituir os dois colaboradores por duplos e atualizar o perfil. **Medida e expectativa:** verificar as duas chamadas e o perfil resultante no [teste de contratos (L307-L362)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/tests/test_web_filters.py#L307-L362); espera-se que as asserções passem. **Resultado medido:** teste não executado nesta tarefa. Facilidade de mudanças futuras e integração real não são medidas por esse teste.

## Eficiência de desempenho

Análises de linguagem podem consumir recursos e tempo. O [ADR-0001](../adrs/0001-estrutura-geral.md) mantém uma aplicação principal e considera avaliar processamento assíncrono se medições justificarem. A execução local também é tratada no [ADR-0004 proposto no PR #43](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/43), cuja integração à main deve ser verificada. A execução local e síncrona simplifica a implantação e a operação, mas limita a concorrência e pode aumentar o tempo de resposta. A fachada usa um lock:

```python
        with self._lock:
            with stage("input_extraction"):
```

[Fachada (L62-L63)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/facade.py#L62-L63) demonstra a região coordenada; [configuração do lock](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/analysis.py#L79-L87) o injeta. O lock controla concorrência, mas não comprova baixa latência, vazão nem isolamento de falhas.

**Cenário e medida proposta:** no ambiente de demonstração, processar um currículo para uma vaga com cinco requisitos e medir o tempo total da análise, do início do processamento até seu resultado. Registrar separadamente a primeira execução, incluindo o carregamento dos modelos, e uma execução posterior no mesmo processo, com os modelos já carregados. Anotar CPU, memória e eventual GPU, versões e revisões dos modelos e do runtime, backend, sistema operacional, tamanho do currículo, configuração do parecer opcional e carga concorrente. Manter as condições comparáveis e registrar falhas ou indisponibilidade de serviços externos; os resultados representarão somente esse cenário, não capacidade geral sob carga.

**Resultado:** Latência ainda não medida neste cenário; a meta será definida após medição de referência no ambiente de demonstração. Fila e processamento assíncrono são propostas, não implementação atual.
