# TalentMatch AI

Aplicação Flask para triagem de currículos. As instruções abaixo são para Windows.

O MVP usa PDF → NER e extração híbrida → Sentence Transformer e cosseno para recuperar evidências → Qwen local para avaliar sustentação → aderência ponderada → ranking. A qualidade das decisões ainda precisa de validação humana.

Para o bloqueio de processo/porta e a comprovação de POST, modelo, gravação e tela,
veja o [diagnóstico operacional](docs/diagnostico-operacional-contextual.md).
Para reiniciar com identidade do processo verificada, use o mesmo comando abaixo
com `-Restart`. O [diagnóstico de login](docs/diagnostico-login-contextual.md)
explica a correção do bloqueio de rede do processo e o rastreio sanitizado de Auth.

Para testar o fluxo com modelos locais preparados, encerre o servidor atual e execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\iniciar_contextual.ps1
```

Esse comando seleciona explicitamente o avaliador contextual e a recuperação
multilíngue do manifesto local. Depois, selecione o currículo na aplicação e
reprocesse: análises anteriores não são atualizadas automaticamente. Para testar
sem acessar o banco, use `.\.venv-contextual\Scripts\python.exe -m scripts.testar_fluxo_contextual`.

A regra experimental de [aderência documental](docs/aderencia.md) usa pesos por
requisito: obrigatório **2**, desejável/não obrigatório **1**, sem rejeição
automática. Veja também o [estado do projeto](docs/estado-do-projeto.md).

## Instalação

Clone o repositório e entre na pasta:
```powershell
git clone https://github.com/Makezuko/SI-PI6-2026-T101-G04.git
cd SI-PI6-2026-T101-G04
```

Crie um ambiente virtual, ative-o e instale as dependências:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Se o PowerShell impedir a ativação, use `.\.venv\Scripts\python.exe` no lugar de `python` nos próximos comandos.

## Configuração

Crie um arquivo `.env` na raiz do projeto com as credenciais do Supabase e uma chave secreta local do Flask:

```env
SUPABASE_URL=https://SEU-PROJETO.supabase.co
SUPABASE_KEY=SUA_CHAVE_PUBLICAVEL
FLASK_SECRET_KEY=UMA_CHAVE_ALEATORIA_LONGA
```

Cada integrante precisa configurar seu próprio `.env`. Não envie nem compartilhe esse arquivo. Use uma chave publicável do Supabase; não use `service_role` ou `sb_secret` na aplicação. Gere `FLASK_SECRET_KEY` localmente, por exemplo com `python -c "import secrets; print(secrets.token_hex(32))"`.

## Parecer Gemini

Opcionalmente, adicione `GEMINI_API_KEY=SUA_CHAVE` ao `.env` local e reinicie o servidor. `GEMINI_MODEL` permite selecionar outro modelo disponível na API. Para testar, processe um currículo e abra seus detalhes; confira o parecer textual. Sem chave, acesso à API ou resposta válida, a tela informa a indisponibilidade. Qwen avalia a sustentação dos requisitos, a fórmula calcula a pontuação e Gemini produz o parecer textual; sua indisponibilidade não altera a pontuação. Não compartilhe a chave. Para testar a integração sem chamar a API, execute `.\.venv-contextual\Scripts\python.exe -m unittest discover -s tests -p test_llm_justification.py`.

## Banco Supabase

Antes de usar a aplicação com um projeto Supabase, revise as migrações no diretório `sql/` e aplique as necessárias pelo SQL Editor:

1. [`sql/001_auth_vagas.sql`](sql/001_auth_vagas.sql): autenticação e propriedade das vagas.
2. [`sql/002_editar_vagas.sql`](sql/002_editar_vagas.sql): edição de vagas.
3. [`sql/003_editar_perfil.sql`](sql/003_editar_perfil.sql): edição de perfil.
4. [`sql/004_integracao_aderencia.sql`](sql/004_integracao_aderencia.sql): persistência de currículos e análises.
5. [`sql/005_excluir_vagas.sql`](sql/005_excluir_vagas.sql): exclusão de vagas próprias e exclusão individual de candidatos, sempre removendo os currículos e análises vinculados, após confirmação.

A migração 004 depende do esquema legado, especialmente da existência e do vínculo de `curriculos.vaga_id`. Antes de aplicá-la, siga a inspeção e as pré-condições descritas em [`docs/integracao-aderencia.md`](docs/integracao-aderencia.md). Não execute migrações sem autorização/revisão e não desative RLS para contornar erros. A aplicação das migrações e as políticas RLS no Supabase real ainda precisam ser confirmadas pela equipe; os testes locais usam um cliente simulado.

## Modelos de IA

O caminho padrão do modelo NER é `models/ner/augmented/best_model`. Esse diretório não é versionado; disponibilize localmente os pesos treinados. O modelo de embeddings padrão é `sentence-transformers/all-mpnet-base-v2` e pode ser baixado/cacheado na primeira análise, o que pode exigir conexão à internet.

Para configurar caminhos ou identificadores diferentes no PowerShell:

```powershell
$env:NER_MODEL_PATH = 'models/ner/augmented/best_model'
$env:EMBEDDING_MODEL = 'sentence-transformers/all-mpnet-base-v2'
```

Defina essas variáveis antes de iniciar o servidor. Falhas ao carregar os modelos são informadas pela aplicação; não há índice substituto.

O cliente é criado em `app/supabase_client.py` e pode ser usado nas rotas:

```python
from app.supabase_client import create_supabase_client

supabase = create_supabase_client()
resultado = supabase.table("vagas").select("*").limit(10).execute()
```

As consultas dependem das políticas RLS configuradas no Supabase. Não desative o RLS para contornar erros de permissão.

## Funcionalidades e limites atuais

As telas de cadastro/login, perfil, vagas e currículos estão ligadas às rotas da aplicação. As vagas e os perfis usam Supabase; currículos e análises também dependem da migração de integração e das permissões correspondentes. A tela de análise aceita arquivos PDF, exige requisitos cadastrados e revisados manualmente e apresenta decisões documentais e evidências para revisão humana. A recuperação semântica fornece trechos ao Qwen; condições antigas não participam das decisões.

O índice não é uma probabilidade de contratação nem uma decisão sobre o candidato. O arquivo PDF original não é exibido na tela de detalhes. A qualidade dos modelos em português e a integração com o Supabase real ainda precisam de validação ponta a ponta.

## Executar

Prepare os modelos e o runtime conforme [o guia contextual](docs/avaliacao-contextual.md), depois execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\iniciar_contextual.ps1
```

Depois, acesse http://127.0.0.1:5002. O servidor usa processo único sem debug/reloader.
Para encerrar, pressione `Ctrl+C` no terminal.

## Testes

```powershell
python -m unittest discover -s tests
ruff check app src
ruff format --check app src
```

Antes de executar a suíte, configure `FLASK_SECRET_KEY` no ambiente ou no arquivo `.env` local. Cada integrante deve manter sua própria chave e não versionar nem compartilhar o arquivo `.env`.

## Avaliações e ferramentas

Métricas de [NER](docs/avaliacao_ner.md) medem extração de entidades; métricas de [recuperação](docs/avaliacao-semantica-ampliada.md) medem a posição de evidências anotadas; a [avaliação contextual](docs/avaliacao-contextual.md) examina decisões fundamentadas em evidências. São etapas distintas. Resultados locais são diagnósticos, não validação geral do modelo. Consulte o [índice de scripts](scripts/README.md) para comandos e dependências.

## Documentação do projeto

A documentação técnica e acadêmica do TalentMatch AI está organizada no diretório `docs/`.

### Fundamentos e arquitetura

- [Contexto do projeto](docs/1-contexto.md)
- [Qualidade de software](docs/2-qualidade.md)
- [Arquitetura do sistema](docs/3-arquitetura.md)
- [Princípios SOLID](docs/4-solid.md)
- [Clean Code](docs/5-clean-code.md)
- [Padrões de projeto GoF](docs/6-gof.md)
- [Padrão transversal — Observabilidade](docs/7-transversal.md)
- [Conclusão do projeto](docs/8-conclusao.md)

### Avaliação e funcionamento

- [Estado atual do projeto](docs/estado-do-projeto.md)
- [Avaliação de NER](docs/avaliacao_ner.md)
- [Avaliação semântica](docs/avaliacao-semantica-ampliada.md)
- [Avaliação contextual](docs/avaliacao-contextual.md)
- [Integração de aderência](docs/integracao-aderencia.md)
- [Diagnóstico documental](docs/diagnostico-documental.md)
- [Diagnóstico de janelas contextuais](docs/diagnostico-janelas-contextuais.md)
- [Diagnóstico operacional contextual](docs/diagnostico-operacional-contextual.md)
- [Diagnóstico de login contextual](docs/diagnostico-login-contextual.md)
- [Resultados visuais](docs/resultados-visuais.md)
- [Validação da apresentação de aderência](docs/validacao-apresentacao-aderencia.md)
- [Regra de aderência](docs/aderencia.md)

### Decisões arquiteturais (ADRs)

As decisões arquiteturais são registradas no diretório `adrs/`, incluindo o contexto, alternativas consideradas, decisão adotada e suas consequências.

- [ADR-0001 — Estrutura geral](adrs/0001-estrutura-geral.md)
- [ADR-0002 — Persistência](adrs/0002-persistencia.md)
- [ADR-0003 — Organização interna](adrs/0003-organizacao-interna.md)
- [ADR-0004 — Estratégia de implantação](adrs/0004-implantacao.md)
- [ADR-0005 — Estratégia de matching](adrs/0005-estrategia-matching.md)
- [ADR-0006 — Proteção de sessão](adrs/0006-protecao-sessao.md)
- [ADR-0007 — Dados no Supabase com acesso por proprietário e análises versionadas](adrs/0007-dados-supabase-analises-versionadas.md)

### Diagramas

Os diagramas arquiteturais, de sequência e dos padrões GoF estão disponíveis no diretório [`diagrams/`](diagrams/).

- [C4 — Contexto](diagrams/c4-contexto.mmd)
- [C4 — Contêineres](diagrams/c4-conteineres.mmd)
- [C4 — Componentes](diagrams/c4-componentes.mmd)
- [Sequência — Análise de currículo](diagrams/sequencia-analise-curriculo.mmd)
- [Organização interna](diagrams/organizacao-interna.mmd)
- [GoF — Facade](diagrams/gof-facade.mmd)
- [GoF — Factory Method](diagrams/gof-factory-method.mmd)
- [GoF — Strategy](diagrams/gof-strategy.mmd)

### Scripts e ferramentas

Consulte o [índice de scripts](scripts/README.md) para instruções de execução, dependências e ferramentas auxiliares do projeto.

### Integrantes do grupo

- Ana Beatriz Maranho
- Kauê Farias Lourenço
- Julia Carolina Kimura
- Juliana Prado Ferreira
- Matias Amma
