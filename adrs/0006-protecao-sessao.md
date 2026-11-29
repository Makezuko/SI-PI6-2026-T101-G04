# ADR-0006 — Manter proteção dos cookies de sessão

**Status:** Proposto

**Registro:** [PR #45](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/45)

## Contexto

A aplicação manipula sessões de recrutadores e dados pessoais de candidatos. Os ADRs 0001, 0002, 0003 e 0005 não registram uma decisão para os atributos dos cookies de sessão. A proposta de implantação [ADR-0004 no PR #43](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/43) também não a define.

## Decisão

Manter os atributos `HttpOnly` e `SameSite=Lax` dos cookies de sessão e tornar `Secure` configurável por `SESSION_COOKIE_SECURE`. Em implantação HTTPS, configurar `SESSION_COOKIE_SECURE=true` e verificar o cookie emitido.

Este ADR propõe o registro para revisão da configuração já existente; o PR #45 não implementa o mecanismo nem modifica a implantação. A [configuração existente](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/__init__.py#L20-L31) demonstra os três atributos e o padrão `false` de `Secure`.

## Alternativas consideradas

- **Não configurar os atributos explicitamente:** descartada porque deixaria essas proteções dependentes de padrões externos e menos visíveis na configuração.
- **Exigir `Secure` sempre:** aumentaria a proteção do transporte do cookie em HTTPS, mas não atenderia à execução local documentada em HTTP sem mudar seu ambiente. Pode ser reavaliada para uma implantação exclusivamente HTTPS.

## Consequências

- A configuração explicita proteções do cookie e permite execução local HTTP.
- A opção `Secure` pode permanecer desativada se o ambiente HTTPS for configurado incorretamente; é necessária verificação de implantação. `HttpOnly` e `SameSite` não substituem autorização nem validação de RLS no Supabase real.
- É preciso inspecionar o cabeçalho `Set-Cookie` em ambiente HTTPS configurado e verificar os três atributos; esta validação ainda está pendente.
