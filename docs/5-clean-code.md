# 5. Aplicação das práticas de Clean Code

Esta análise considera o código da `main`, incorporado pelo PR #38. O objetivo é registrar evidências concretas da aplicação de Clean Code na edição de perfil, sem alterar outras áreas do sistema.

## 5.1 Responsabilidade única e funções pequenas

A rota `editar_perfil()` de [app/routes.py](../app/routes.py) concentrava três responsabilidades: ler e validar dados do formulário, calcular mudanças no perfil e atualizar autenticação, banco e sessão.

Essa organização dificultava testar cada regra separadamente e misturava validação, integração externa e apresentação.

### Antes

Antes da refatoração, toda a lógica estava dentro de `editar_perfil()`:

```python
@app.route('/perfil', methods=['GET', 'POST'])
@login_required
def editar_perfil():
    form = {
        'name': g.profile.get('nome') or '',
        'email': g.profile.get('email') or '',
        'company': g.profile.get('empresa') or '',
    }
    if request.method == 'POST':
        form.update({
            'name': request.form.get('name', '').strip(),
            'email': request.form.get('email', '').strip().lower(),
            'company': request.form.get('company', '').strip(),
        })
        password = request.form.get('password', '')
        password_confirm = request.form.get('password_confirm', '')
        error = None

        if not all(form.values()):
            error = 'Preencha nome, e-mail e empresa.'
        elif len(form['name']) > 120 or len(form['company']) > 120:
            error = 'Nome e empresa devem ter no máximo 120 caracteres.'
        elif len(form['email']) > 254 or not re.fullmatch(
            r'[^@\s]+@[^@\s]+\.[^@\s]+',
            form['email'],
        ):
            error = 'Informe um endereço de e-mail válido.'
        elif password and password != password_confirm:
            error = 'As senhas não coincidem.'
        elif password and (len(password) < 8 or len(password) > 128):
            error = 'A nova senha deve ter entre 8 e 128 caracteres.'

        if error:
            return render_template(
                'editar_perfil.html',
                active_page='configuracoes',
                form=form,
                error=error,
            ), 400

        profile_changes = {}
        if form['name'] != (g.profile.get('nome') or ''):
            profile_changes['nome'] = form['name']
        if form['company'] != (g.profile.get('empresa') or ''):
            profile_changes['empresa'] = form['company']
        if form['email'] != (g.profile.get('email') or '').lower():
            profile_changes['email'] = form['email']

        attributes = {}
        if 'nome' in profile_changes or 'empresa' in profile_changes:
            attributes['data'] = {
                'name': form['name'],
                'company': form['company'],
            }
        if 'email' in profile_changes:
            attributes['email'] = form['email']
        if password:
            attributes['password'] = password

        try:
            if attributes:
                response = g.supabase.auth.update_user(attributes)
                if not response.user:
                    raise RuntimeError(
                        'Supabase não retornou o usuário atualizado.'
                    )
                if 'email' in profile_changes:
                    effective_email = (
                        response.user.email or g.profile['email']
                    ).lower()
                    profile_changes['email'] = effective_email
            updated_profile = g.profile
            if profile_changes:
                updated_profile = update_profile(
                    g.supabase,
                    g.profile['id'],
                    session['auth_user_id'],
                    profile_changes,
                )
        except AuthApiError:
            return render_template(
                'editar_perfil.html',
                active_page='configuracoes',
                form=form,
                error='Não foi possível atualizar o perfil. '
                      'Confira o e-mail e os requisitos da nova senha.',
            ), 400
        except Exception as error:
            app.logger.warning(
                'Falha ao atualizar perfil (%s, código=%s): %s',
                type(error).__name__,
                getattr(error, 'code', None),
                getattr(error, 'message', str(error)),
            )
            abort(
                503,
                description='Não foi possível confirmar a atualização do '
                            'perfil. Reabra a tela antes de tentar novamente.',
            )

        g.profile = updated_profile
        session['user_profile'] = updated_profile
        session['user_name'] = updated_profile['nome']
        session['user_email'] = updated_profile['email']
        session['user_initials'] = ''.join(
            part[0]
            for part in updated_profile['nome'].split()[:2]
        ).upper()
        if updated_profile['email'] != form['email']:
            flash(
                'Perfil atualizado. Confirme o link enviado ao novo '
                'e-mail para concluir a alteração.',
                'success',
            )
        else:
            flash('Perfil atualizado com sucesso.', 'success')
        return redirect(url_for('editar_perfil'))

    return render_template(
        'editar_perfil.html',
        active_page='configuracoes',
        form=form,
        error=None,
    )
```

### Depois

A refatoração criou funções com responsabilidades únicas:

```python
def profile_form(profile, submitted=None):
    form = {
        'name': profile.get('nome') or '',
        'email': profile.get('email') or '',
        'company': profile.get('empresa') or '',
    }
    if submitted is not None:
        form.update({
            'name': submitted.get('name', '').strip(),
            'email': submitted.get('email', '').strip().lower(),
            'company': submitted.get('company', '').strip(),
        })
    return form
```

```python
def validate_profile_form(form, password, password_confirm):
    if not all(form.values()):
        return 'Preencha nome, e-mail e empresa.'
    if len(form['name']) > 120 or len(form['company']) > 120:
        return 'Nome e empresa devem ter no máximo 120 caracteres.'
    if len(form['email']) > 254 or not re.fullmatch(
        r'[^@\s]+@[^@\s]+\.[^@\s]+', form['email']
    ):
        return 'Informe um endereço de e-mail válido.'
    if password and password != password_confirm:
        return 'As senhas não coincidem.'
    if password and (len(password) < 8 or len(password) > 128):
        return 'A nova senha deve ter entre 8 e 128 caracteres.'
    return None
```

As funções `profile_changes()`, `auth_profile_attributes()` e `update_profile_account()` foram separadas para comparar os dados, construir atributos do Supabase e executar a atualização. `sync_profile_session()` passou a concentrar a atualização da sessão.

> *Links permanentes:*
> - [app/routes.py (L363-L458)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/routes.py#L363-L458)
> - [app/routes.py (L460-L504)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/routes.py#L460-L504)
> - [tests/test_web_filters.py (L307-L362)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/tests/test_web_filters.py#L307-L362)

## 5.2 Nomes claros

Os nomes expressam a responsabilidade de cada unidade:

- `profile_form`: monta os valores exibidos no formulário.
- `validate_profile_form`: valida o formulário.
- `profile_changes`: calcula somente os campos alterados.
- `auth_profile_attributes`: prepara os dados enviados ao Supabase Auth.
- `update_profile_account`: coordena persistência de autenticação e perfil.
- `sync_profile_session`: atualiza os dados da sessão.

## 5.3 Funções pequenas e coesão

`editar_perfil()` deixou de repetir validações e montagem de atributos. Agora ela:

1. cria o formulário inicial;
2. valida um POST;
3. chama a atualização;
4. sincroniza a sessão;
5. informa o usuário.

O código continua integrado ao Flask, mas cada regra pode ser encontrada em uma unidade pequena.

As unidades foram obtidas com a técnica **Extract Method** do catálogo de
refatorações do Refactoring Guru: cada bloco antigo que tinha uma intenção
independente passou a ser chamado por nome. Isso transforma um método longo
com muitas responsabilidades em uma sequência curta de operações coerentes.
O code smell relacionado é [Método longo (*Long Method*)](https://refactoring.guru/pt-br/smells/long-method),
acompanhado de parte de [Código duplicado (*Duplicate Code*)](https://refactoring.guru/pt-br/smells/duplicate-code)
que recalculava diferenças e atributos do perfil. A técnica aplicada é
[Extrair método (*Extract Method*)](https://refactoring.guru/pt-br/extract-method).

## 5.4 Ausência de duplicação relevante

A rota anterior recalculava os dados enviados em várias comparações. A função `profile_changes()` centraliza essas diferenças. O mesmo `form` é reutilizado para autenticação, banco e resposta ao usuário, evitando transformações e validações duplicadas.

## 5.5 Tratamento explícito de erros

A atualização não usa mais um `except Exception` nesta rota. Os casos conhecidos são tratados separadamente:

- `AuthApiError`: credenciais ou requisitos da nova senha inválidos;
- `LookupError`: nenhuma linha de perfil foi atualizada;
- `APIError`: falha reportada pelo Supabase;
- `RuntimeError`: falha operacional ou resposta ausente do Supabase.

Os erros conhecidos produzem respostas HTTP explícitas. Uma exceção não prevista não é transformada em uma falsa confirmação de sucesso.

Na rota, os três grupos de erros têm respostas diferentes:

```python
        except AuthApiError:
            return render_template(
                'editar_perfil.html', active_page='configuracoes', form=form,
                error='Não foi possível atualizar o perfil. Confira o e-mail e os requisitos da nova senha.',
            ), 400
        except LookupError as error:
            app.logger.warning('Perfil não foi atualizado: %s', str(error))
            abort(503, description='Não foi possível confirmar a atualização do perfil. Confira a migração de edição de perfil.')
        except (APIError, RuntimeError) as error:
            app.logger.warning(
                'Falha ao atualizar perfil (%s, código=%s): %s',
                type(error).__name__,
                getattr(error, 'code', None),
                getattr(error, 'message', str(error)),
            )
            abort(503, description='Não foi possível confirmar a atualização do perfil. Reabra a tela antes de tentar novamente.')
```

[app/routes.py (L483-L498)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/routes.py#L483-L498)

## 5.6 Testes automatizados

A suíte completa fica em [`tests/`](../tests/) e roda com:

```bash
python -m unittest discover -s tests
```

Além da edição de perfil, ela cobre a regra de aderência documental (`test_adherence.py`, `test_documental_rules.py`), os contratos SOLID e GoF (`test_solid_matching.py`, `test_gof_patterns.py`), a privacidade e a persistência versionada das análises (`test_analysis_privacy.py`, `test_analysis_persistence.py`), as rotas web (`test_analysis_web.py`, `test_web_filters.py`) e o upload de PDF (`test_pdf_upload.py`).

Os testes automatizados não carregam os modelos treinados. Eles usam dados sintéticos e dublês: clientes Supabase simulados (`FakeClient`, `FakeQuery`) e substituições com `unittest.mock.patch` para o preditor NER, o gerador de embeddings e o avaliador contextual. Assim, verificam contratos, regras e fluxos sem depender de pesos locais nem de credenciais. Alguns módulos, como `test_ner_evaluation.py`, ainda exigem as bibliotecas listadas em `requirements.txt` (por exemplo, `datasets` e `seqeval`), mas não os modelos.

As avaliações que carregam modelos reais ficam fora da suíte de testes e são executadas por scripts próprios: `src/nlp/evaluate.py` (métricas do NER), `scripts/avaliar_contextual.py` (avaliador contextual) e `scripts/avaliar_amostra_semantica.py` (etapa semântica). Elas dependem dos modelos e do ambiente descritos no [README](../README.md) e em [docs/avaliacao-contextual.md](avaliacao-contextual.md), e seus resultados medem a qualidade dos modelos, não a correção do código.

Para a edição de perfil, os testes em [tests/test_web_filters.py](../tests/test_web_filters.py) cobrem:

- apresentação dos valores atuais;
- atualização conjunta de nome, e-mail, empresa, senha e perfil;
- mudança de senha sem atualização desnecessária no banco;
- rejeição de senhas diferentes;
- rejeição de e-mail inválido;
- rejeição de senha curta.

Os testes são executados com clientes Supabase simulados, sem depender de credenciais reais.

### 5.6.1 Validação executada

```powershell
python -m unittest discover -s tests -p "test_web_filters.py"
```

Resultado em `d53f905`, em 30/11/2026 (UTC): 38 testes, todos passando.

Validação da suíte completa após a PR #48: **254 testes aprovados**.

Na validação posterior, executada em 30/11/2026 com `python -m unittest discover -s tests`, foram executados **255 testes**, todos aprovados (`OK`).

## 5.7 Alterações realizadas

- [app/routes.py](../app/routes.py): separação da montagem, validação, comparação, atualização e sincronização da edição de perfil.
- [tests/test_web_filters.py](../tests/test_web_filters.py): inclusão de testes para e-mail inválido e senha curta.
- [docs/5-clean-code.md](5-clean-code.md): documentação do antes e depois da refatoração.
- [adrs/0002-persistencia.md](../adrs/0002-persistencia.md): registro da decisão sobre persistência da edição de perfil.
- [app/repositories.py](../app/repositories.py): contrato específico `ProfilePersistence` e adaptador `SupabaseProfilePersistence` para isolamento da persistência do perfil.
- [tests/test_web_filters.py](../tests/test_web_filters.py): teste das interfaces mínimas usadas pela atualização da conta.

O benefício principal é concentrar cada regra em uma unidade pequena e testável. A mudança preserva a atualização de autenticação, banco e sessão.

## 5.8 Limitações e continuidade

A refatoração melhora a organização da edição de perfil, mas não separa todo o sistema em repositórios ou serviços independentes.

Os testes usam `FakeClient` e `FakeQuery`. Eles não validam a configuração real do Supabase, especialmente confirmação de e-mail, políticas RLS e indisponibilidade temporária do serviço.

Ainda é possível melhorar outros métodos grandes de [app/routes.py](../app/routes.py) e reduzir os 15 usos de `except Exception` existentes nesse arquivo. Essas mudanças não foram incluídas nesta refatoração para manter o PR pequeno.

## 5.9 SOLID relacionado

### ISP

`ProfilePersistence` e `ProfileAuthWriter` são contratos separados:
`ProfilePersistence` expõe apenas a escrita necessária no banco de perfil,
enquanto `ProfileAuthWriter` expõe apenas `update_user()`. A coordenação da
conta não recebe um cliente amplo que permita todas as operações de banco,
Autenticação, RPC e sessão.

### DIP

`update_profile_account()` recebe contratos por parâmetro. A infraestrutura
concreta é fornecida pela rota por `g.supabase.auth` e
`SupabaseProfilePersistence(g.supabase)`. Os testes simulam essas duas
dependências com clientes mínimos, provando a atualização sem acoplar a regra
de coordenação à implementação completa do Supabase.

## 5.10 Comentários para explicar o porquê

Como regra, o projeto evita comentários que repetem o que o código faz; eles aparecem quando a razão de uma escolha não é visível pelo código. Os exemplos abaixo registram intenções que o código sozinho não mostra:

```python
    payload = analyze(job, resume)
    # Evita publicar como atual uma análise cujo texto/requisitos mudaram durante o cálculo.
    from app.repositories import get_job
    latest_job = get_job(client, job['id'])
```

[app/analysis.py (L260-L263)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/analysis.py#L260-L263) — explica por que a vaga e o currículo são lidos de novo antes de salvar.

```python
                  # ISO UTC explícito: timestamptz conserva o instante;
                  # timestamp conserva os campos UTC, sem guardar o offset.
                  # Não reinterpretar datas legadas sem fuso na leitura.
                  analisado_em=datetime.now(timezone.utc).isoformat())
```

[app/repositories.py (L399-L402)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/repositories.py#L399-L402) — explica a escolha do fuso, que não é óbvia pelo código.

## 5.11 Baixo acoplamento e alta coesão

`update_profile_account()` recebe dois contratos pequenos, `ProfileAuthWriter` e
`ProfilePersistence`, e depende apenas de `update_user()` e `update_profile()`,
não do cliente Supabase inteiro. Isso reduz o acoplamento da regra de
atualização com a infraestrutura concreta. Cada função extraída também
concentra uma responsabilidade, favorecendo a coesão.

```python
def update_profile_account(
    auth_writer: ProfileAuthWriter,
    profile_store: ProfilePersistence,
    profile,
    auth_user_id,
    form,
    password,
):
```

[app/routes.py (L421-L428)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/routes.py#L421-L428) ·
[app/repositories.py (L28-L37)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/repositories.py#L28-L37)

O contrato de persistência limita a dependência às operações necessárias:

```python
class ProfilePersistence(Protocol):
    """Contrato mínimo usado pela atualização de perfil."""

    def update_profile(
        self,
        profile_id,
        auth_user_id,
        values,
    ):
        ...
```

Uma limitação permanece quanto ao número de parâmetros: `update_profile_account()`
ainda recebe seis. Agrupar `profile`, `auth_user_id`, `form` e `password` em um
objeto de comando reduziria essa lista, com a técnica
[Introduzir objeto de parâmetro (*Introduce Parameter Object*)](https://refactoring.guru/pt-br/introduce-parameter-object).
As funções de validação e comparação mantêm listas curtas, como
`validate_profile_form(form, password, password_confirm)` e `profile_changes(profile, form)`.

Há também uma limitação entre camadas: `app/repositories.py` ainda importa
`src/nlp/skills_extractor.py` para montar dados de exibição, como já registrado
em [docs/3-arquitetura.md](3-arquitetura.md).

## 5.12 Linter e formatador

- **Ferramenta:** [Ruff](https://docs.astral.sh/ruff/) 0.17.6, fixado em `requirements-dev.txt` e configurado em [`pyproject.toml`](../pyproject.toml).
- **Regras ligadas:** `E4` (imports), `E7` (instruções), `E9` (erros de sintaxe/IO) e `F` (Pyflakes: nomes indefinidos e imports sem uso). Versão-alvo Python 3.10, comprimento de linha configurado em 100 caracteres (usado pelo formatador; a regra `E501` não está habilitada, então o lint não reprova linhas longas) e a pasta `models` excluída.
- **Formatação:** aspas duplas, indentação com espaços e finais de linha LF.
- **Escopo:** `app/` e `src/`. As pastas `tests/` e `scripts/` ainda não são verificadas.

Instalar as dependências de desenvolvimento:

```bash
pip install -r requirements-dev.txt
```

Verificar o lint e a formatação sem modificar arquivos:

```bash
ruff check app src
ruff format --check app src
```

Aplicar a formatação:

```bash
ruff format app src
```

O workflow [`.github/workflows/ruff.yml`](../.github/workflows/ruff.yml) executa `ruff check` e `ruff format --check` em todo push e pull request. A configuração entrou pelo [PR #42](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/42).
 
- **Validação executada em `a7fb0b0` (`main`), em 30/11/2026:** `ruff check app src` passou sem erros.
- **Formatação:** `ruff format --check app src` informou que os 38 arquivos verificados em `app/` e `src/` já estão formatados.
- **Workflow na `main`:** [execuções do Ruff](https://github.com/Makezuko/SI-PI6-2026-T101-G04/actions/workflows/ruff.yml?query=branch%3Amain).
## 5.13 Pull Request
 
As alterações e análises desta seção estão relacionadas ao [PR #38](https://github.com/Makezuko/SI-PI6-2026-T101-G04/pull/38).
 
Elas incluem a separação das responsabilidades, os testes de e-mail inválido e senha curta, esta documentação e a ligação com [ADR-0002 — Persistência separada do fluxo de edição de perfil](../adrs/0002-persistencia.md).
 