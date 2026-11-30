# 7. Padrão Transversal — Observabilidade

## 7.1 Objetivo

O TalentMatch AI utiliza observabilidade para acompanhar a execução do pipeline de análise de currículos, registrar eventos técnicos, identificar falhas e auxiliar no diagnóstico de problemas.

A implementação utiliza logs estruturados, identificadores de execução e rastreamento das etapas do processamento.

O padrão foi aplicado transversalmente aos componentes responsáveis pela análise, inferência contextual, persistência e requisições HTTP.

## 7.2 Identificação das execuções

O módulo `src/matching/telemetry.py` utiliza `ContextVar` para armazenar o identificador da execução corrente.

A função `new_execution()` gera um identificador único utilizando UUID. Esse identificador é associado ao contexto da execução e incluído nos eventos registrados.

O identificador permite relacionar os eventos de uma mesma análise, facilitando o rastreamento do processamento e o diagnóstico de falhas.

**Implementação:** [telemetry.py — identificação da execução](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/src/matching/telemetry.py#L7-L16)

Exemplo simplificado:

```python
from contextvars import ContextVar
import uuid

execution_id = ContextVar("analysis_execution_id", default="-")

def new_execution():
    return execution_id.set(uuid.uuid4().hex)
```

## 7.3 Registro estruturado de eventos

Os eventos são registrados em formato JSON por meio do logger `talentmatch.analysis`.

A função `event()` centraliza o registro dos eventos e utiliza uma lista de campos permitidos (`ALLOWED`) para restringir os dados que podem ser incluídos no rastreamento técnico.

Os eventos podem incluir informações como:

- Identificador da execução;
- Identificador do requisito;
- Identificador da análise persistida;
- Etapa do processamento;
- Código de erro;
- Tempo de execução;
- Quantidade de entradas e janelas;
- Dimensão dos vetores.

A restrição de campos contribui para evitar o registro acidental de informações pessoais, textos de currículos, tokens ou conteúdos sensíveis.

**Implementação:** [telemetry.py — eventos estruturados e campos permitidos](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/src/matching/telemetry.py#L7-L22)

Exemplo simplificado:

```python
def event(name, **fields):
    if fields.keys() - ALLOWED:
        raise ValueError("Campo não permitido no rastreamento técnico")

    logger.info(
        json.dumps(
            dict(event=name, run_id=execution_id.get(), **fields),
            ensure_ascii=True,
        )
    )
```

## 7.4 Rastreamento de etapas e falhas

A função `stage()` implementa um context manager para acompanhar etapas do processamento.

Para cada etapa, são registrados eventos de início e conclusão. Caso ocorra uma exceção, a função `failure()` registra informações técnicas sobre a falha, incluindo:

- Nome da etapa;
- Tipo da exceção;
- Arquivo de origem;
- Função de origem;
- Linha de origem.

A mensagem original da exceção não é registrada, reduzindo o risco de exposição de dados sensíveis.

Após registrar a falha, a exceção é propagada para que o fluxo responsável possa realizar o tratamento adequado.

**Implementação:** [telemetry.py — rastreamento de falhas e etapas](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/src/matching/telemetry.py#L25-L43)

Exemplo de utilização:

```python
with stage("semantic_comparison"):
    results, _ = compare(
        safe_requirements,
        query_vectors,
        embedded,
    )
```

O context manager registra automaticamente o início, o término ou a falha da etapa, evitando duplicação de código de instrumentação nos diferentes componentes.

## 7.5 Aplicação no pipeline

A fachada `TalentMatchPipelineFacade`, em `src/matching/facade.py`, utiliza o rastreamento nas seguintes etapas:

- `input_extraction`: extração e preparação das entradas;
- `requirement_embeddings`: geração de embeddings dos requisitos;
- `requirement_window_validation`: agregação e validação das janelas dos requisitos;
- `evidence_embeddings`: geração dos embeddings das evidências;
- `semantic_comparison`: comparação semântica entre requisitos e evidências.

As etapas de geração de embeddings das evidências e comparação semântica são executadas quando há entradas semânticas disponíveis; caso contrário, o pipeline retorna rankings vazios para os requisitos.

O pipeline também registra eventos relacionados ao carregamento dos modelos e à execução das etapas de análise.

**Implementação:** [facade.py — instrumentação do pipeline](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/src/matching/facade.py#L62-L161)

Exemplo de registro de informações sobre o processamento:

```python
event(
    "ANALYSIS_SHAPE",
    stage="requirement_window_validation",
    count=len(requirements),
    windows=len(queries["records"]),
    dimension=len(query_vectors[0]),
)
```

Esses eventos permitem acompanhar aspectos quantitativos da execução sem registrar o conteúdo textual dos currículos ou requisitos.

## 7.6 Persistência e rastreamento HTTP

O módulo `app/__init__.py` associa um identificador de execução às requisições HTTP por meio de hooks do Flask.

No início da requisição, o identificador é criado e armazenado no contexto. Ao final, o contexto é encerrado e o token é restaurado.

A aplicação também disponibiliza os seguintes cabeçalhos HTTP:

- `X-TalentMatch-PID`: identificador do processo;
- `X-Analysis-Execution-ID`: identificador da execução.

Esses cabeçalhos permitem relacionar uma requisição HTTP ao seu contexto de execução, facilitando o diagnóstico e a correlação dos registros.

**Implementação:** [app/__init__.py — rastreamento HTTP](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/__init__.py#L34-L56)

A orquestração da análise utiliza a fachada responsável pelo pipeline contextual e trata falhas técnicas controladas por meio de `PipelineExecutionError`, convertendo-as em `AnalysisError`.

**Implementação:** [app/analysis.py — integração da análise](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/analysis.py#L80-L98)

## 7.7 Armazenamento dos logs

O servidor configurado em `app/run.py` registra informações de execução em:

`reports/contextual-server.jsonl`

O arquivo recebe eventos estruturados em JSON dos loggers `talentmatch.analysis` e `talentmatch.auth`, que compartilham um `FileHandler` configurado com `%(message)s`. O logger HTTP `werkzeug` registra o método da requisição e o código de resposta no console; ele não escreve nesse arquivo.

**Implementação:** [app/run.py — configuração dos logs](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/d53f905d8e7f06d90b628ae128b146801a48bb40/app/run.py#L17-L31)

A configuração do servidor também desativa o modo de depuração e restringe a escuta à interface local, além de impedir o compartilhamento da porta em uso, contribuindo para um comportamento mais controlado durante a execução.

## 7.8 Privacidade e segurança

A observabilidade foi implementada considerando a proteção das informações pessoais presentes nos currículos.

As principais medidas são:

- Restrição dos campos permitidos nos eventos;
- Não registro de textos de currículos ou tokens;
- Não registro de mensagens brutas de exceções;
- Registro de informações técnicas necessárias ao diagnóstico;
- Utilização de identificadores de execução para correlacionar eventos.

A observabilidade não deve ser utilizada para armazenar ou expor dados pessoais dos candidatos.

A implementação de campos permitidos e o registro de informações técnicas sobre exceções contribuem para reduzir a exposição de dados sensíveis nos logs.

## 7.9 Testes e validação

Abaixo estão resultados de uma execução específica, realizada em 2026-11-30 no commit `8dd9a5d` (`docs: finalizar documentação do projeto`). O ambiente foi macOS 26.6.2, Python 3.12.9, usando o ambiente virtual local `.venv-contextual`.

- Comando `python -m unittest discover -s tests -p test_requirement_windows.py`: 4 testes executados, todos aprovados. A suíte inclui a validação de que informações técnicas da exceção são registradas sem exposição da mensagem original.

- **Validação após a PR #48:** a suíte completa registrou **254 testes aprovados** após a integração das correções.

A necessidade de observabilidade também se relaciona à seção 18.5 do livro-base da disciplina. No TalentMatch AI, o pipeline combina extração NER, geração de embeddings, recuperação semântica e avaliação contextual com modelos locais. A quantidade de etapas e o custo de carregamento e execução desses modelos tornam importante identificar onde uma execução falhou e correlacionar os eventos pelo identificador `run_id`. Como os currículos contêm dados pessoais protegidos pela LGPD, o diagnóstico deve utilizar metadados técnicos, identificadores, etapas e tipos de exceção, sem registrar ou expor o texto dos currículos.

O identificador `run_id` permite correlacionar os eventos de uma mesma execução e localizar a etapa em que ocorreu um problema, sem depender do armazenamento do texto original dos currículos. Essa separação é especialmente importante porque os documentos contêm dados pessoais protegidos pela LGPD. Os registros devem priorizar metadados técnicos, etapas, identificadores e tipos de exceção, sem expor textos dos candidatos ou mensagens originais que possam conter informações sensíveis.

## 7.10 Considerações finais

A observabilidade é aplicada transversalmente ao fluxo de análise do TalentMatch AI, permitindo rastrear execuções, identificar etapas de processamento, diagnosticar falhas e verificar eventos técnicos.

A implementação centraliza o registro técnico em um módulo específico, promovendo consistência e facilitando a manutenção do sistema.

A utilização de identificadores de execução, eventos estruturados e rastreamento das etapas contribui para tornar o comportamento do pipeline mais transparente e facilita a investigação de problemas durante a execução.
