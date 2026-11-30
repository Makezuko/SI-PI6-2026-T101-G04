# ADR-0006 — Manter proteção dos cookies de sessão

**Status:** Aceito

**Registro:** [PR #45](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/45)

## Contexto

A aplicação manipula sessões de recrutadores e dados pessoais de candidatos. Os ADRs 0001, 0002, 0003 e 0005 não registram uma decisão para os atributos dos cookies de sessão, e o [ADR-0004](0004-implantacao.md) (implantação) também não a define.

## Decisão

Manter os atributos `HttpOnly` e `SameSite=Lax` dos cookies de sessão e tornar `Secure` configurável por `SESSION_COOKIE_SECURE`. Em implantação HTTPS, configurar `SESSION_COOKIE_SECURE=true` e verificar o cookie emitido.

Esta decisão formaliza a configuração já existente na aplicação; o PR #45 registra a decisão sem modificar o mecanismo ou a implantação. A [configuração em produção](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/__init__.py#L20-L31) demonstra os três atributos e o padrão `false` de `Secure`.

## Alternativas consideradas

- **Não configurar os atributos explicitamente:** descartada porque deixaria essas proteções dependentes de padrões externos e menos visíveis na configuração.
- **Exigir `Secure` sempre:** aumentaria a proteção do transporte do cookie em HTTPS, mas não atenderia à execução local documentada em HTTP sem mudar seu ambiente. Pode ser reavaliada para uma implantação exclusivamente HTTPS.

## Consequências

### Positivas

- Explicita as proteções de cookie diretamente na configuração da aplicação (`HttpOnly` e `SameSite=Lax`).
- Preserva a execução local documentada em HTTP sem exigir certificado TLS no ambiente de desenvolvimento.

### Negativas

- A opção `Secure` pode permanecer desativada se o ambiente HTTPS for configurado incorretamente, exigindo checklist de implantação.
- `HttpOnly` e `SameSite` não substituem autorização nem validação de RLS no Supabase real.
- A inspeção do cabeçalho `Set-Cookie` em ambiente HTTPS configurado para validar os três atributos permanece pendente de verificação em implantação real.
