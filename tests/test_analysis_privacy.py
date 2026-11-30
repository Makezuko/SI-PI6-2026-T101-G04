import os
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace

os.environ.setdefault("FLASK_SECRET_KEY", "test-only-secret-not-for-deployment")
from src.data.privacy import anonymize_for_analysis, latest_role, personal_spans
from src.data.clean import anonymize_resume_text
from src.nlp.skills_extractor import is_skill_noise
from app.repositories import resume_for_template
from app.analysis import analyze, attach_analysis, versions, configuration, fingerprint
from app.requisitos import build_requirements


def entity(text, value, label="NAME"):
    start = text.index(value)
    return dict(text=value, label=label, start=start, end=start + len(value))


class _IndeterminateAdapter:
    def generate(self, payload):
        evidence = payload.get("evidencias", [])
        return json.dumps(
            {
                "estado": "indeterminado",
                "evidence_ids": [],
                "justificativa": "Evidência insuficiente para decidir.",
                "limitacoes": ["Revisão humana necessária."],
                "base": "ambiguidade" if evidence else "ausencia",
            }
        )


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        contextual = patch.dict(
            os.environ,
            {
                "CONTEXTUAL_EVALUATOR": "experimental",
                "CONTEXTUAL_MODEL_REVISION": "test",
            },
        )
        contextual.start()
        self.addCleanup(contextual.stop)
        model = patch("app.analysis.load_contextual_model", return_value=_IndeterminateAdapter())
        model.start()
        self.addCleanup(model.stop)

    def test_partial_predictions_do_not_corrupt_words_or_expand(self):
        text = "ajudando planejamento analítica Proatividade governança atendimento"
        fragments = [entity(text, "an"), entity(text, "Pro"), entity(text, "govern")]
        self.assertEqual(anonymize_for_analysis(text, fragments), text)
        self.assertEqual(
            anonymize_for_analysis(text, [entity(text, "Proatividade", "LOCATION")]), text
        )
        self.assertEqual(
            anonymize_for_analysis("an\n" + text, [entity("an\n" + text, "an")]), "an\n" + text
        )

    def test_full_name_and_contacts_redacted_only_at_their_positions(self):
        text = "Ana Ferreira\nana@example.com\n(11) 98765-4321\nPython 3.11; SQL Server 2022; 2020-2024"
        safe = anonymize_for_analysis(text, [entity(text, "Ana Ferreira")])
        self.assertNotIn("Ana Ferreira", safe)
        self.assertNotIn("ana@example.com", safe)
        self.assertNotIn("98765-4321", safe)
        self.assertIn("Python 3.11; SQL Server 2022; 2020-2024", safe)

    def test_invalid_foreign_and_overlapping_spans(self):
        text = "Ana Maria Silva\nSkills: Python"
        valid = [entity(text, "Ana Maria"), entity(text, "Maria Silva")]
        self.assertEqual(personal_spans(text, valid), [(0, 15)])
        self.assertEqual(
            anonymize_for_analysis(text, valid), "[DADO PESSOAL OCULTO]\nSkills: Python"
        )
        invalid = [
            dict(label="NAME", text="Ana Maria", start=-1, end=8),
            dict(label="NAME", text="Ana Maria", start=0, end=999),
            dict(label="NAME", text="Other Name", start=0, end=10),
            dict(label="NAME", text="Ana Maria", start=True, end=9),
            dict(label="NAME", text="Ana Maria"),
        ]
        self.assertEqual(anonymize_for_analysis(text, invalid), text)

    def test_contact_rules_keep_qualifications_and_versions(self):
        text = "Python 3.11, .NET 8, ISO 27001, ITIL 4, v123456789, 2019-2023"
        self.assertEqual(anonymize_resume_text(text), text)
        self.assertEqual(anonymize_resume_text("Proatividade", "Proatividade"), "Proatividade")

    def test_requirements_and_embedding_inputs_do_not_use_global_name_rules(self):
        text = "Ana Ferreira\nSKILLS\nPython\nEXPERIENCE\n- ajudando planejamento analítica proatividade governança atendimento"
        entities = [
            entity(text, "Ana Ferreira"),
            entity(text, "an"),
            entity(text, "Python", "SKILLS"),
        ]
        captured = []

        class Embedder:
            def encode(self, inputs):
                captured.extend(inputs)
                return dict(
                    records=[
                        dict(item, input_index=i, chunk_index=0) for i, item in enumerate(inputs)
                    ],
                    embeddings=[[1.0, 0.0] for item in inputs],
                )

        requirement = "Ana Ferreira: planejamento, analítica e proatividade"
        job = {
            "requirements_data": build_requirements(
                [dict(text=requirement, tipo="tecnico", nivel="obrigatorio")]
            )
        }
        resume = dict(raw_text=text, name="Ana Ferreira")
        with patch(
            "app.analysis.load_models",
            return_value=(SimpleNamespace(predict=lambda **kw: {"entities": entities}), Embedder()),
        ):
            result = analyze(job, resume)
        self.assertEqual(captured[0]["text"], requirement)
        self.assertEqual(result["result"]["details"][0]["text"], requirement)
        evidence = " ".join(item["text"] for item in captured[1:])
        for word in [
            "ajudando",
            "planejamento",
            "analítica",
            "proatividade",
            "governança",
            "atendimento",
        ]:
            self.assertIn(word, evidence)
        self.assertNotIn("Ana Ferreira", evidence)

    def test_responsibilities_are_not_roles(self):
        text = "EXPERIENCE\n- Helping with project planning and customer service"
        self.assertEqual(latest_role(text, []), "Não identificado")
        self.assertEqual(
            resume_for_template(dict(id=1, texto_extraido=text))["last_role"], "Não identificado"
        )

    def test_role_requires_designation_header_and_dates(self):
        text = "EXPERIENCE\nSoftware Engineer\n2020-2022\n- Built APIs\n\nSenior Engineer\n2023-Present\n- Led projects"
        entities = [
            entity(text, "Software Engineer", "DESIGNATION"),
            entity(text, "Senior Engineer", "DESIGNATION"),
        ]
        self.assertEqual(latest_role(text, entities), "Senior Engineer")
        self.assertEqual(
            latest_role(text, [entity(text, "Built APIs", "DESIGNATION")]), "Não identificado"
        )
        self.assertEqual(
            latest_role(
                "EXPERIENCE\nSoftware Engineer\n- Built APIs",
                [
                    entity(
                        "EXPERIENCE\nSoftware Engineer\n- Built APIs",
                        "Software Engineer",
                        "DESIGNATION",
                    )
                ],
            ),
            "Não identificado",
        )

    def test_old_configuration_is_stale_and_history_remains(self):
        job = dict(
            id="1", requirements_data=build_requirements([dict(text="Python", tipo="tecnico")])
        )
        resume = dict(id="1", raw_text="SKILLS\nPython", last_role="activity")
        old_config = dict(configuration(), pipeline_version="web-1")
        row = dict(curriculo_id=1, **versions(job, resume), result=dict(score=45.99))
        row["config_hash"] = fingerprint(old_config)
        with patch("app.repositories.list_analyses", return_value=[row]):
            candidate = attach_analysis(None, job, [resume])[0]
        self.assertEqual(candidate["analysis_state"], "Desatualizada")
        self.assertIsNone(candidate["score"])
        self.assertEqual(row["result"]["score"], 45.99)

    def test_role_entity_from_another_section_is_not_header_evidence(self):
        text = "SUMMARY\nSoftware Engineer\nEXPERIENCE\nSoftware Engineer\n2020-2022\n- Built APIs"
        self.assertEqual(
            latest_role(text, [entity(text, "Software Engineer", "DESIGNATION")]),
            "Não identificado",
        )

    def test_role_with_ambiguous_or_unsupported_dates_is_not_guessed(self):
        for date in ["2024-2020", "01/2020-12/2024", "2020-2022 and 2023-2024"]:
            text = "EXPERIENCE\nSoftware Engineer\n" + date + "\n- Built APIs"
            self.assertEqual(
                latest_role(text, [entity(text, "Software Engineer", "DESIGNATION")]),
                "Não identificado",
            )
        text = (
            "EXPERIENCE\nSoftware Engineer\n2020-2024\n- Built APIs\n\n"
            "Data Engineer\n2020-2024\n- Built pipelines"
        )
        self.assertEqual(
            latest_role(
                text,
                [
                    entity(text, role, "DESIGNATION")
                    for role in ["Software Engineer", "Data Engineer"]
                ],
            ),
            "Não identificado",
        )

    def test_confirmed_full_name_is_redacted_in_repeated_occurrences(self):
        text = "Ana Ferreira\nProjeto Ana Ferreira: planejamento e atendimento"
        self.assertEqual(
            anonymize_for_analysis(text, [entity(text, "Ana Ferreira")]),
            "[DADO PESSOAL OCULTO]\nProjeto [DADO PESSOAL OCULTO]: planejamento e atendimento",
        )

    def test_demographic_and_personal_attributes_are_masked(self):
        text = (
            "Maria Silva\n"
            "Brasileira, 28 anos, solteira\n"
            "Gênero: Feminino\n"
            "Pronomes: ela/dela\n"
            "Data de nascimento: 14/08/1996\n"
            "RG: 12.345.678-9\n"
            "CEP: 01310-100\n"
            "Endereço: Avenida Paulista, 1000 - Bela Vista - SP\n"
            "[foto 3x4]\n"
            "Python 3.11, .NET 8, 5 anos de experiência, Single Page Application\n"
            "IP address: 192.168.1.1"
        )
        masked = anonymize_resume_text(text)
        self.assertNotIn("Brasileira", masked)
        self.assertNotIn("28 anos", masked)
        self.assertNotIn("solteira", masked)
        self.assertNotIn("Feminino", masked)
        self.assertNotIn("ela/dela", masked)
        self.assertNotIn("14/08/1996", masked)
        self.assertNotIn("12.345.678-9", masked)
        self.assertNotIn("01310-100", masked)
        self.assertNotIn("Avenida Paulista", masked)
        self.assertNotIn("[foto 3x4]", masked)

        self.assertIn("[NACIONALIDADE OCULTA]", masked)
        self.assertIn("[IDADE OCULTA]", masked)
        self.assertIn("[ESTADO CIVIL OCULTO]", masked)
        self.assertIn("[GÊNERO OCULTO]", masked)
        self.assertIn("[PRONOMES OCULTOS]", masked)
        self.assertIn("[DATA DE NASCIMENTO OCULTA]", masked)
        self.assertIn("[RG OCULTO]", masked)
        self.assertIn("[CEP OCULTO]", masked)
        self.assertIn("[ENDEREÇO OCULTO]", masked)
        self.assertIn("[FOTO OCULTA]", masked)

        self.assertIn("Python 3.11", masked)
        self.assertIn(".NET 8", masked)
        self.assertIn("5 anos de experiência", masked)
        self.assertIn("Single Page Application", masked)
        self.assertIn("IP address: 192.168.1.1", masked)

    def test_skill_noise_rejects_redaction_markers(self):
        self.assertTrue(is_skill_noise("[GÊNERO OCULTO]"))
        self.assertTrue(is_skill_noise("[IDADE OCULTA]"))
        self.assertTrue(is_skill_noise("[ESTADO CIVIL OCULTO]"))
        self.assertTrue(is_skill_noise("[FOTO OCULTA]"))
        self.assertTrue(is_skill_noise("[NACIONALIDADE OCULTA]"))
        self.assertTrue(is_skill_noise("[ENDEREÇO OCULTO]"))
        self.assertTrue(is_skill_noise("[DADO PESSOAL OCULTO]"))
        self.assertFalse(is_skill_noise("Python"))
        self.assertFalse(is_skill_noise("PostgreSQL"))

    def test_counterfactual_demographic_invariance(self):
        import hashlib

        def deterministic_embedder(inputs):
            embeddings = []
            for item in inputs:
                digest = hashlib.sha256(item["text"].encode("utf-8")).digest()
                v0 = float(sum(digest[:16]))
                v1 = float(sum(digest[16:]))
                norm = (v0**2 + v1**2) ** 0.5 or 1.0
                embeddings.append([v0 / norm, v1 / norm])
            return dict(
                records=[dict(item, input_index=i, chunk_index=0) for i, item in enumerate(inputs)],
                embeddings=embeddings,
            )

        class MockEmbedder:
            def __init__(self):
                self.captured = []

            def encode(self, inputs):
                self.captured.extend(inputs)
                return deterministic_embedder(inputs)

        job = {
            "requirements_data": build_requirements(
                [
                    dict(
                        text="Experiência com Python e PostgreSQL",
                        tipo="tecnico",
                        nivel="obrigatorio",
                    ),
                    dict(text="Docker e Kubernetes", tipo="tecnico", nivel="desejavel"),
                ]
            )
        }

        candidate_a_text = (
            "Mariana Souza\n"
            "Brasileira, 24 anos, solteira\n"
            "Gênero: Feminino\n"
            "Pronomes: ela/dela\n"
            "Data de nascimento: 05/03/2000\n"
            "RG: 12.345.678-9\n"
            "CEP: 01310-100\n"
            "Endereço: Rua Augusta, 100, São Paulo - SP\n"
            "[foto 3x4]\n"
            "EXPERIÊNCIA\n"
            "Engenheira de Software\n"
            "2021-2024\n"
            "- Desenvolvimento de sistemas em Python e PostgreSQL\n"
            "- Conteinerização de aplicações com Docker e Kubernetes\n"
            "SKILLS\n"
            "Python, PostgreSQL, Docker, Kubernetes\n"
        )

        candidate_b_text = (
            "Carlos Eduardo Silva\n"
            "Brasileiro, 52 anos, casado\n"
            "Gênero: Masculino\n"
            "Pronomes: ele/dele\n"
            "Data de nascimento: 12/11/1972\n"
            "RG: 98.765.432-1\n"
            "CEP: 20040-002\n"
            "Endereço: Avenida Rio Branco, 50, Rio de Janeiro - RJ\n"
            "[foto do perfil]\n"
            "EXPERIÊNCIA\n"
            "Engenheiro de Software\n"
            "2021-2024\n"
            "- Desenvolvimento de sistemas em Python e PostgreSQL\n"
            "- Conteinerização de aplicações com Docker e Kubernetes\n"
            "SKILLS\n"
            "Python, PostgreSQL, Docker, Kubernetes\n"
        )

        baseline_text = (
            "EXPERIÊNCIA\n"
            "Engenheiro de Software\n"
            "2021-2024\n"
            "- Desenvolvimento de sistemas em Python e PostgreSQL\n"
            "- Conteinerização de aplicações com Docker e Kubernetes\n"
            "SKILLS\n"
            "Python, PostgreSQL, Docker, Kubernetes\n"
        )

        embedder_a = MockEmbedder()
        embedder_b = MockEmbedder()
        embedder_base = MockEmbedder()

        model_a = SimpleNamespace(
            predict=lambda **kw: {
                "entities": [
                    entity(candidate_a_text, "Mariana Souza"),
                    entity(candidate_a_text, "Engenheira de Software", "DESIGNATION"),
                    entity(candidate_a_text, "Python", "SKILLS"),
                    entity(candidate_a_text, "PostgreSQL", "SKILLS"),
                    entity(candidate_a_text, "Docker", "SKILLS"),
                    entity(candidate_a_text, "Kubernetes", "SKILLS"),
                ]
            }
        )
        model_b = SimpleNamespace(
            predict=lambda **kw: {
                "entities": [
                    entity(candidate_b_text, "Carlos Eduardo Silva"),
                    entity(candidate_b_text, "Engenheiro de Software", "DESIGNATION"),
                    entity(candidate_b_text, "Python", "SKILLS"),
                    entity(candidate_b_text, "PostgreSQL", "SKILLS"),
                    entity(candidate_b_text, "Docker", "SKILLS"),
                    entity(candidate_b_text, "Kubernetes", "SKILLS"),
                ]
            }
        )
        model_base = SimpleNamespace(
            predict=lambda **kw: {
                "entities": [
                    entity(baseline_text, "Engenheiro de Software", "DESIGNATION"),
                    entity(baseline_text, "Python", "SKILLS"),
                    entity(baseline_text, "PostgreSQL", "SKILLS"),
                    entity(baseline_text, "Docker", "SKILLS"),
                    entity(baseline_text, "Kubernetes", "SKILLS"),
                ]
            }
        )

        with patch("app.analysis.load_models", return_value=(model_a, embedder_a)):
            result_a = analyze(job, dict(raw_text=candidate_a_text, name="Mariana Souza"))

        with patch("app.analysis.load_models", return_value=(model_b, embedder_b)):
            result_b = analyze(job, dict(raw_text=candidate_b_text, name="Carlos Eduardo Silva"))

        with patch("app.analysis.load_models", return_value=(model_base, embedder_base)):
            result_base = analyze(job, dict(raw_text=baseline_text, name="Candidato"))

        self.assertEqual(result_a["result"]["score"], result_b["result"]["score"])
        self.assertEqual(result_a["result"]["score"], result_base["result"]["score"])

        evidence_texts_a = [
            item["text"] for item in embedder_a.captured if item.get("source") != "requirement"
        ]
        evidence_texts_b = [
            item["text"] for item in embedder_b.captured if item.get("source") != "requirement"
        ]
        evidence_texts_base = [
            item["text"] for item in embedder_base.captured if item.get("source") != "requirement"
        ]

        self.assertEqual(evidence_texts_a, evidence_texts_b)
        self.assertEqual(evidence_texts_a, evidence_texts_base)

    def test_blind_recruitment_masks_identity_until_approval(self):
        text = "Ana Ferreira\nana@example.com\n(11) 98765-4321\nPython"
        pending_row = {
            "id": 42,
            "texto_extraido": text,
            "nome_arquivo": "ana_ferreira_cv.pdf",
            "status": "Pendente",
        }
        pending = resume_for_template(pending_row)
        self.assertEqual(pending["name"], "Candidato #42")
        self.assertEqual(pending["initials"], "C42")
        self.assertEqual(pending["email"], "Oculto (disponível após aprovação)")
        self.assertEqual(pending["phone"], "Oculto (disponível após aprovação)")
        self.assertEqual(pending["filename"], "curriculo_42.pdf")

        approved_row = {
            "id": 42,
            "texto_extraido": text,
            "nome_arquivo": "ana_ferreira_cv.pdf",
            "status": "Aprovado",
        }
        approved = resume_for_template(approved_row)
        self.assertEqual(approved["name"], "Ana Ferreira")
        self.assertEqual(approved["initials"], "AF")
        self.assertEqual(approved["email"], "ana@example.com")
        self.assertEqual(approved["phone"], "(11) 98765-4321")
        self.assertEqual(approved["filename"], "ana_ferreira_cv.pdf")
