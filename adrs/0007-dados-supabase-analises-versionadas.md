# ADR-0007 — Dados no Supabase com acesso por proprietário e análises versionadas

**Status:** Aceito

**Responsável:** Julia

**Data:** 30/11/2026

## 1. Contexto

O TalentMatch AI guarda dados de recrutadores, vagas, currículos e resultados de análise. Currículos contêm dados pessoais de candidatos, e cada recrutador só deve ver as próprias vagas e os candidatos vinculados a elas.

A análise de um currículo é cara: executa NER, embeddings e o avaliador contextual local. O mesmo resultado, porém, só continua válido enquanto o texto do currículo, os requisitos revisados da vaga e a configuração dos modelos e da fórmula permanecem iguais.

O [ADR-0002](0002-persistencia.md) trata apenas da separação da persistência no fluxo de edição de perfil. A decisão geral sobre onde e como os dados do sistema são armazenados, protegidos e versionados ainda não estava registrada. Este ADR registra essa decisão, que já está implementada.

## 2. Decisão

Manter os dados do sistema no PostgreSQL do Supabase, com autenticação pelo Supabase Auth e isolamento por proprietário aplicado no próprio banco por políticas RLS:

1. **Tabelas:** `usuarios`, `vagas`, `curriculos` e `analises_aderencia`, criadas e ajustadas pelas migrações versionadas em [`sql/`](../sql/).
2. **Acesso por proprietário:** RLS habilitado em todas as tabelas. Políticas restritivas limitam `curriculos` e `analises_aderencia` às vagas cujo `criado_por` pertence ao usuário autenticado (`auth.uid()`); o papel `anon` não tem acesso a essas tabelas.
3. **Chave pública na aplicação:** a aplicação usa somente a chave `sb_publishable_` e um cliente por requisição, de modo que as consultas sempre passam pelo RLS. Chaves `service_role`/`sb_secret` não são usadas.
4. **Currículo sem duplicação:** cada currículo guarda `content_hash` (SHA-256 do texto extraído), com índice único por `(vaga_id, content_hash)`. Reenviar o mesmo PDF para a mesma vaga reaproveita o registro.
5. **Análise versionada e idempotente:** cada resultado é gravado com `requirements_hash`, `text_hash` e `config_hash`, e o `upsert` usa a chave única `(vaga_id, curriculo_id, requirements_hash, text_hash, config_hash)`. Uma mudança nos requisitos, no texto ou na configuração gera uma nova versão em vez de sobrescrever a anterior; repetir a mesma análise não cria linhas duplicadas.
6. **Texto armazenado, PDF não:** a tabela `curriculos` guarda o texto extraído e o texto anonimizado; o arquivo PDF original não é armazenado.

Trechos que comprovam a decisão:

```sql
create unique index if not exists aderencia_version_uidx on public.analises_aderencia
  (vaga_id, curriculo_id, requirements_hash, text_hash, config_hash);

alter table public.curriculos enable row level security;
alter table public.analises_aderencia enable row level security;
```

[sql/004_integracao_aderencia.sql (L109-L113)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/sql/004_integracao_aderencia.sql#L109-L113) · [políticas por proprietário (L135-L146)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/sql/004_integracao_aderencia.sql#L135-L146) · [deduplicação de currículos (L25-L28)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/sql/004_integracao_aderencia.sql#L25-L28)

```python
    response = client.table('analises_aderencia').upsert(
        values, on_conflict='vaga_id,curriculo_id,requirements_hash,text_hash,config_hash'
    ).execute()
    if not response.data:
        raise RuntimeError('Não foi possível confirmar a persistência da análise.')
```

[app/repositories.py (L397-L408)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/repositories.py#L397-L408) · [gravação do currículo com `content_hash` (L292-L317)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/repositories.py#L292-L317)

## 3. Alternativas consideradas

### Banco local (SQLite) ou arquivos na máquina de cada integrante

Foi descartada porque cada integrante teria dados diferentes e a autenticação e o controle de acesso precisariam ser implementados na aplicação. O Supabase já oferece Auth e RLS no mesmo serviço.

### Controle de acesso apenas no código da aplicação

Foi descartada porque um filtro esquecido em uma rota exporia vagas ou currículos de outro recrutador. Com RLS, o banco recusa o acesso mesmo quando a consulta da aplicação está incompleta.

### Sobrescrever uma única análise por currículo

Foi descartada porque não seria possível saber se o resultado exibido corresponde aos requisitos e à configuração atuais. Os hashes permitem identificar e reaproveitar o resultado válido e exigir reprocessamento quando algo muda.

### Recalcular a análise a cada visualização

Foi descartada pelo custo: NER, embeddings e avaliador contextual levariam segundos ou minutos por currículo a cada abertura da tela.

### Armazenar o PDF original (Supabase Storage)

Foi descartada porque o PDF não é exibido nem usado depois da extração do texto, e guardá-lo aumentaria a quantidade de dados pessoais retidos.

## 4. Consequências positivas

- O isolamento entre recrutadores é aplicado pelo banco, e não depende só das rotas.
- Reenviar o mesmo currículo não cria registros duplicados.
- Repetir a mesma análise não duplica resultados, e uma análise antiga não é confundida com a atual.
- A aplicação funciona apenas com uma chave pública.
- Os testes usam um cliente Supabase simulado, sem credenciais reais.

## 5. Consequências negativas

- O texto extraído (`texto_extraido`) contém dados pessoais e fica armazenado no banco; a proteção depende do RLS e da configuração do projeto Supabase.
- As versões de análise se acumulam em `analises_aderencia`; não há rotina de limpeza das versões antigas.
- O `config_hash` cobre a configuração de `app/analysis.py`, mas não a estratégia de aderência escolhida em tempo de execução.
- As migrações são aplicadas manualmente pelo SQL Editor, e a 004 depende do esquema legado; não há ferramenta de migração automatizada.
- A aplicação depende do Supabase para autenticação e persistência; sem ele, não funciona.
- A aplicação das migrações e das políticas RLS no Supabase real ainda precisa ser confirmada pela equipe; os testes locais não comprovam o RLS real.

## 6. Implementação e validação

A estrutura e as políticas estão nas migrações [`sql/001_auth_vagas.sql`](../sql/001_auth_vagas.sql) a [`sql/005_excluir_vagas.sql`](../sql/005_excluir_vagas.sql). O acesso aos dados está em [app/repositories.py](../app/repositories.py) e [app/supabase_client.py](../app/supabase_client.py).

A conferência da migração 004 pode ser feita com [`sql/conferir_integracao_aderencia.sql`](../sql/conferir_integracao_aderencia.sql) no SQL Editor do Supabase.

## 7. Pull Requests

A integração de currículos e análises (migração 004, `content_hash` e `upsert` versionado) entrou na `main` pelo commit [497a116](https://github.com/Makezuko/SI-PI6-2026-T101-G04/commit/497a116), em 12/11/2026, antes da proteção do `main` e sem PR. As políticas de exclusão (migração 005) entraram pelo [PR #37](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/37).

O registro desta decisão é feito no [PR #47](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/47).
