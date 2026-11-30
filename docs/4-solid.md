# 4. Princípios SOLID

As evidências abaixo descrevem refatorações específicas, sem afirmar conformidade universal. Os PRs [#23](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/23) (Ana, SRP), [#33](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/33) (Kauê, OCP/LSP) e [#38](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/38) (Julia, ISP/DIP) registram as respectivas mudanças.

## SRP

A apresentação de datas de vagas e currículos repetia a formatação. A função centraliza essa responsabilidade:

```python
def format_display_date(value):
    """Formata uma data ISO para DD/MM/AAAA."""
    if not value:
        return '—'
```

[Função e consumidores](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/repositories.py#L112-L142); [testes de valores e consumidores](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/tests/test_format_display_date.py#L10-L35). A mudança concentra a regra e os testes cobrem os casos especificados, não todos os formatos possíveis. PR #23, Ana.

## OCP

O cálculo antes fixava uma única política. Agora recebe uma estratégia, mantendo a fórmula padrão:

```python
    active_strategy = WeightedConfirmedAdherence() if strategy is None else strategy
    if not isinstance(active_strategy, AdherenceScoreStrategy):
        raise TypeError('strategy deve implementar o protocolo AdherenceScoreStrategy.')
```

[Injeção](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/adherence.py#L15-L17); [contrato](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/aggregators.py#L8-L34). Uma política pode ser fornecida sem alterar a seleção padrão; isso não garante que qualquer política externa seja correta. PR #33, Kauê.

## LSP

A introdução de políticas alternativas exigiu um contrato comum verificável. Para cada estratégia e cenário, o teste chama o mesmo cálculo e verifica invariantes:

```python
                output = calculate_adherence(req_copy, dec_copy, strategy=strategy)
                self.assertEqual(output["status"], "calculado")
                self.assertGreaterEqual(output["score"], 0.0)
                self.assertLessEqual(output["score"], output["maximum_score"] + 1e-9)
                self.assertLessEqual(output["maximum_score"], 100.0 + 1e-9)
```

[Trecho do teste (L132-L136)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/tests/test_solid_matching.py#L132-L136); [estratégias, cenários e demais invariantes (L108-L142)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/tests/test_solid_matching.py#L108-L142). Os testes verificam formato e invariantes numéricos nos casos exercitados; não provam equivalência semântica entre políticas nem preservação da mesma ordenação. PR #33, Kauê.

## ISP

A edição de perfil dependia de operações de autenticação e persistência misturadas na rota. Os contratos limitam o que cada colaborador precisa expor:

```python
class ProfileAuthWriter(Protocol):
    """Operação mínima exigida do serviço de autenticação."""

    def update_user(self, attributes):
        ...
```

[Contrato de autenticação](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/routes.py#L414-L418); [contrato de persistência](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/repositories.py#L28-L37). Eles reduzem a superfície exigida neste fluxo, sem eliminar a dependência operacional do Supabase. PR #38, Julia.

## DIP

O fluxo anterior coordenava diretamente detalhes da atualização de perfil. Agora recebe contratos e delega a persistência a um adaptador:

```python
    if changes:
        updated_profile = profile_store.update_profile(
            profile['id'], auth_user_id, changes,
        )
```

[Uso do contrato](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/routes.py#L439-L443); [adaptador Supabase](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/repositories.py#L40-L56). Isso permite substituir colaboradores em testes; autenticação e banco continuam em chamadas separadas, sem transação distribuída. PR #38, Julia.
