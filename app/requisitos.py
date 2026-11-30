"""Estrutura dos requisitos de uma vaga (técnicos e comportamentais).

Os requisitos são gravados como JSON em texto na coluna ``vagas.requisitos``,
sem alterar o esquema do banco:

    {"versao": 2, "status": "revisado" | "pendente_revisao",
     "items": [{"id": "R1", "text": "...", "tipo": "tecnico" | "comportamental",
                "nivel": "obrigatorio" | "desejavel"}]}

O ``id`` (R1, R2, ...) é estável: não muda ao editar nem ao reordenar e nunca é
reaproveitado, para que comparações futuras com currículos possam referenciá-lo.
"""

import json
import re

from src.matching.documental_rules import condition_from_form, validate_condition

TIPOS = {"tecnico": "Técnico", "comportamental": "Comportamental"}
NIVEIS = {"obrigatorio": "Obrigatório", "desejavel": "Desejável"}
STATUS_VAGA = ("Aberta", "Encerrada")

SCHEMA_VERSION = 2
MAX_ITEMS = 50
MAX_TEXT = 300  # Requisitos devem ser curtos e atômicos.

_ID_PATTERN = re.compile(r"^R(\d+)$")


def clean_text(value):
    return " ".join(str(value or "").split())


def _id_number(identifier):
    match = _ID_PATTERN.match(identifier) if isinstance(identifier, str) else None
    return int(match.group(1)) if match else None


def _assign_ids(items, known_ids=(), next_id=None):
    """Mantém ids válidos e únicos; atribui novos acima de qualquer id já usado."""
    used = {n for n in map(_id_number, known_ids) if n is not None}
    kept = set()
    for item in items:
        number = _id_number(item.get("id"))
        if number is not None and number not in kept:
            kept.add(number)
            used.add(number)
        else:
            item["id"] = None
    # ``next_id`` e o contador persistido da vaga: nunca diminui, mesmo se o ultimo
    # requisito foi removido, entao um id removido nao e reaproveitado.
    next_number = max(max(used, default=0) + 1, next_id if isinstance(next_id, int) else 1)
    for item in items:
        if item["id"] is None:
            item["id"] = f"R{next_number}"
            next_number += 1
    return items


def _next_id_counter(items, next_id=None):
    """Contador a gravar: acima de todo id em uso e do contador anterior."""
    numbers = [n for n in (_id_number(item["id"]) for item in items) if n is not None]
    previous = next_id if isinstance(next_id, int) and not isinstance(next_id, bool) else 1
    return max(max(numbers, default=0) + 1, previous)


def requirements_status(items):
    """'revisado' só quando há requisitos e todos estão classificados."""
    if items and all(item.get("tipo") in TIPOS for item in items):
        return "revisado"
    return "pendente_revisao"


def draft_from_description(description):
    """Rascunho mecânico (uma linha = um item, sem tipo). Não é extração por IA."""
    lines = (clean_text(line) for line in description.splitlines())
    items = [
        {"id": f"R{i}", "text": text, "tipo": None, "nivel": "obrigatorio"}
        for i, text in enumerate((line for line in lines if line), 1)
    ]
    return {
        "versao": SCHEMA_VERSION,
        "status": "pendente_revisao",
        "proximo_id": len(items) + 1,
        "items": items,
    }


def parse_requirements(raw):
    """Lê o valor gravado, aceitando o rascunho da etapa 1 e texto livre antigo."""
    data = raw
    if isinstance(raw, str):
        if not raw.strip():
            return {"versao": SCHEMA_VERSION, "status": "pendente_revisao", "items": []}
        try:
            data = json.loads(raw)
        except ValueError:
            return draft_from_description(raw)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return {"versao": SCHEMA_VERSION, "status": "pendente_revisao", "items": []}
    items = []
    for entry in data["items"]:
        if isinstance(entry, str):
            entry = {"text": entry}
        if not isinstance(entry, dict):
            continue
        text = clean_text(entry.get("text"))
        if not text:
            continue
        item = {
            "id": entry.get("id"),
            "text": text,
            "tipo": entry.get("tipo") if entry.get("tipo") in TIPOS else None,
            "nivel": entry.get("nivel") if entry.get("nivel") in NIVEIS else "obrigatorio",
        }
        if entry.get("condition") is not None:
            try:
                condition = validate_condition(entry["condition"])
            except ValueError:
                condition = None
            if condition is not None:
                item["condition"] = condition
        items.append(item)
    stored_next = data.get("proximo_id")
    _assign_ids(items, next_id=stored_next)
    return {
        "versao": SCHEMA_VERSION,
        "status": requirements_status(items),
        "proximo_id": _next_id_counter(items, stored_next),
        "items": items,
    }


def rows_from_form(form):
    """Lê linhas do formulário e mantém compatibilidade com formulários antigos."""
    names = ("req_id", "req_text", "req_tipo", "req_nivel")
    columns = [form.getlist(name) for name in names]

    count = max((len(column) for column in columns), default=0)

    if any(len(column) != count for column in columns):
        raise ValueError(
            "Formulário de requisitos inválido. Recarregue a página e tente de novo."
        )

    has_mode = "req_condition_mode" in form
    has_terms = "req_condition_terms" in form

    if has_mode != has_terms:
        raise ValueError(
            "Formulário de condições inválido. Recarregue a página e tente de novo."
        )

    if has_mode:
        condition_columns = [
            form.getlist("req_condition_mode"),
            form.getlist("req_condition_terms"),
        ]
        if any(len(column) != count for column in condition_columns):
            raise ValueError(
                "Formulário de condições inválido. Recarregue a página e tente de novo."
            )
        columns.extend(condition_columns)

    rows = []
    for values in zip(*columns):
        identifier, text, tipo, nivel = values[:4]
        row = {
            "id": identifier.strip(),
            "text": text,
            "tipo": tipo,
            "nivel": nivel,
        }
        if has_mode:
            row["condition_mode"], row["condition_terms"] = values[4:]
        rows.append(row)

    return rows

def build_requirements(rows, known_ids=(), next_id=None):
    """Valida as linhas e monta a estrutura a gravar.

    Linhas sem texto são ignoradas. ``known_ids`` são os ids já gravados na vaga,
    para que um id removido não seja reutilizado por um requisito novo.
    """
    items, seen = [], set()
    for row in rows:
        text = clean_text(row.get("text"))
        if not text:
            continue
        if len(text) > MAX_TEXT:
            raise ValueError(f'Cada requisito deve ter até {MAX_TEXT} caracteres: "{text[:40]}…"')
        tipo = row.get("tipo")
        if tipo not in TIPOS:
            raise ValueError(
                f'Classifique como técnico ou comportamental o requisito: "{text[:60]}"'
            )
        nivel = row.get("nivel") or "obrigatorio"
        if nivel not in NIVEIS:
            raise ValueError("Nível de requisito inválido.")
        key = (text.casefold(), tipo)
        if key in seen:
            continue
        seen.add(key)
        item = {"id": row.get("id"), "text": text, "tipo": tipo, "nivel": nivel}
        mode = row.get("condition_mode")
        if mode and mode != "auto":
            item["condition"] = condition_from_form(mode, row.get("condition_terms", ""))
        items.append(item)
    if len(items) > MAX_ITEMS:
        raise ValueError(f"Use no máximo {MAX_ITEMS} requisitos por vaga.")
    _assign_ids(items, known_ids, next_id)
    return {
        "versao": SCHEMA_VERSION,
        "status": requirements_status(items),
        "proximo_id": _next_id_counter(items, next_id),
        "items": items,
    }


def serialize(requirements):
    return json.dumps(requirements, ensure_ascii=False)


def requirement_warnings(description, requirements):
    """Aponta divergências para revisão explícita, sem modificar o JSON salvo."""
    from src.matching.documental_rules import fold

    items = requirements.get("items", [])
    warnings = []
    education = r"\b(?:formacao|graduacao|bacharelado|superior|bachelor|degree|education)\b"
    if re.search(education, fold(description or "")) and not any(
        re.search(education, fold(item["text"])) for item in items
    ):
        warnings.append(
            "A descrição menciona formação, mas os requisitos confirmados não a incluem. Revise a vaga para incluir ou dispensar explicitamente esse requisito."
        )
    for item in items:
        if re.match(r"^xperi[eê]ncia\b", item["text"], re.I):
            warnings.append(
                f"{item['id']}: texto salvo começa com ‘xperiência’. Corrija explicitamente na edição; o processamento não altera o texto."
            )
    return warnings
