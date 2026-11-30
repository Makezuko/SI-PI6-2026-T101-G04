"""Testes da etapa Auth/vagas, com Supabase simulado e os HTMLs existentes."""

import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FLASK_SECRET_KEY", "test-only-secret-not-for-deployment")

from app import app
from app.repositories import PROFILE_FIELDS
from app.routes import update_profile_account
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError


class FakeQuery:
    def __init__(self, client, table):
        self.client, self.table_name = client, table
        self.filters, self.payload, self.columns = {}, None, None
        self.limit_value, self.bounds, self.desc = None, None, False
        self.returning, self.update_payload = "representation", None
        self.delete_requested = False

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def order(self, key, desc=False):
        self.desc = desc
        return self

    def range(self, start, end):
        self.bounds = (start, end)
        return self

    def insert(self, value, returning="representation"):
        self.payload, self.returning = value, returning
        return self

    def upsert(self, value, on_conflict):
        self.conflict_fields = on_conflict.split(",")
        self.payload = value
        return self

    def update(self, value):
        assert set(value) <= {
            "titulo",
            "descricao",
            "requisitos",
            "status",
            "email",
            "nome",
            "empresa",
        }
        self.update_payload = value
        return self

    def delete(self):
        self.delete_requested = True
        return self

    def execute(self):
        db, uid = self.client.db, self.client.uid
        profile_ids = {r["id"] for r in db["profiles"] if r["auth_user_id"] == uid}
        job_ids = {r["id"] for r in db["jobs"] if r["criado_por"] in profile_ids}

        if self.table_name == "usuarios":
            rows = db["profiles"]
            visible = [r for r in rows if r["auth_user_id"] == uid]
        elif self.table_name == "vagas":
            rows = db["jobs"]
            visible = [r for r in rows if r["criado_por"] in profile_ids]
        elif self.table_name == "analises_aderencia":
            rows = db.setdefault("analyses", [])
            visible = [r for r in rows if r.get("vaga_id") in job_ids]
        else:
            rows = db.setdefault("resumes", [])
            visible = [r for r in rows if r.get("vaga_id") in job_ids]

        if self.payload is not None:
            if self.table_name == "vagas" and db.get("fail_insert"):
                raise RuntimeError("database unavailable")
            if self.table_name == "curriculos" and db.get("fail_insert_resumes"):
                raise RuntimeError("database unavailable")
            value = dict(self.payload)
            if hasattr(self, "conflict_fields"):
                for row in visible:
                    if all(row.get(key) == value.get(key) for key in self.conflict_fields):
                        row.update(value)
                        return SimpleNamespace(data=[dict(row)])
            if self.table_name == "usuarios":
                assert value["auth_user_id"] == uid
                assert self.returning == "minimal", "Não retornar senha_hash na criação de perfil."
            elif self.table_name == "vagas":
                assert value["criado_por"] in profile_ids
            else:
                assert value["vaga_id"] in job_ids
            value.update(id=len(rows) + 1, enviado_em="2026-10-22T10:00:00")
            if self.table_name == "vagas":
                value["status"] = "Aberta"
            if self.table_name == "curriculos":
                value.setdefault("status", "Analisado")
            rows.append(value)
            return SimpleNamespace(data=[] if self.returning == "minimal" else [dict(value)])

        for key, value in self.filters.items():
            visible = [r for r in visible if str(r.get(key)) == str(value)]
        if self.delete_requested:
            if db.get("fail_delete"):
                raise RuntimeError("database unavailable")
            if self.table_name == "vagas" and any(
                str(resume.get("vaga_id")) in {str(row["id"]) for row in visible}
                for resume in db.get("resumes", [])
            ):
                raise RuntimeError("vaga possui currículos vinculados")
            removed = [dict(row) for row in visible]
            for row in visible:
                rows.remove(row)
            if self.columns:
                selected_columns = self.columns.split(",")
                removed = [
                    {key: row[key] for key in selected_columns if key in row} for row in removed
                ]
            return SimpleNamespace(data=removed)
        if self.update_payload is not None:
            if db.get("fail_update"):
                raise RuntimeError("database unavailable")
            for row in visible:
                row.update(self.update_payload)
            if self.columns:
                selected_columns = self.columns.split(",")
                visible = [
                    {key: row[key] for key in selected_columns if key in row} for row in visible
                ]
            return SimpleNamespace(data=[dict(r) for r in visible])
        if self.desc:
            visible = sorted(visible, key=lambda r: r["id"], reverse=True)
        if self.bounds:
            visible = visible[self.bounds[0] : self.bounds[1] + 1]
        if self.limit_value is not None:
            visible = visible[: self.limit_value]
        if self.table_name == "usuarios":
            assert self.columns == PROFILE_FIELDS
        return SimpleNamespace(data=[dict(r) for r in visible])


class FakeClient:
    def __init__(self, db):
        self.db, self.uid, self.auth = db, None, self

    def table(self, name):
        return FakeQuery(self, name)

    def rpc(self, name, params):
        return FakeRpcQuery(self, name, params)

    def user(self):
        info = self.db["users"][self.uid]
        return SimpleNamespace(
            id=self.uid, email=info["email"], user_metadata=info.get("metadata", {})
        )

    def response(self):
        return SimpleNamespace(
            user=self.user(),
            session=SimpleNamespace(
                access_token="access-" + self.uid, refresh_token="refresh-" + self.uid
            ),
        )

    def sign_in_with_password(self, values):
        for uid, info in self.db["users"].items():
            if info["email"] == values["email"] and info["password"] == values["password"]:
                self.uid = uid
                return self.response()
        raise AuthApiError("invalid", 400, "invalid_credentials")

    def set_session(self, access, refresh):
        uid = access.removeprefix("access-")
        if uid not in self.db["users"] or refresh != "refresh-" + uid:
            raise AuthApiError("invalid", 401, "invalid_token")
        self.uid = uid
        return self.response()

    def get_user(self, token):
        return SimpleNamespace(user=self.user())

    def sign_up(self, values):
        if self.db.get("confirmation_required"):
            return SimpleNamespace(user=None, session=None)
        self.uid = "new-user"
        self.db["users"][self.uid] = {
            "email": values["email"],
            "password": values["password"],
            "metadata": values["options"]["data"],
        }
        return self.response()

    def update_user(self, attributes):
        if self.db.get("fail_auth_update"):
            raise AuthApiError("invalid", 400, "validation_failed")
        info = self.db["users"][self.uid]
        if "email" in attributes:
            info["email"] = attributes["email"]
        if "password" in attributes:
            info["password"] = attributes["password"]
        if "data" in attributes:
            info["metadata"] = attributes["data"]
        return SimpleNamespace(user=self.user())

    def sign_out(self, *args):
        pass


class FakeRpcQuery:
    def __init__(self, client, name, params):
        self.client, self.name, self.params = client, name, params

    def execute(self):
        if self.name != "delete_job_with_candidates":
            if self.name == "delete_candidate":
                return self.execute_delete_candidate()
            raise AssertionError(f"RPC inesperada: {self.name}")
        db, uid = self.client.db, self.client.uid
        if db.get("fail_delete"):
            if db["fail_delete"] == "PGRST202":
                raise APIError(
                    {
                        "code": "PGRST202",
                        "message": "function unavailable",
                        "details": None,
                        "hint": None,
                    }
                )
            raise RuntimeError("database unavailable")
        profile_ids = {row["id"] for row in db["profiles"] if row["auth_user_id"] == uid}
        job_id = int(self.params["p_job_id"])
        job = next(
            (row for row in db["jobs"] if row["id"] == job_id and row["criado_por"] in profile_ids),
            None,
        )
        if job is None:
            raise LookupError("vaga indisponível")
        db["analyses"] = [
            row for row in db.get("analyses", []) if str(row.get("vaga_id")) != str(job_id)
        ]
        db["resumes"] = [
            row for row in db.get("resumes", []) if str(row.get("vaga_id")) != str(job_id)
        ]
        db["jobs"].remove(job)
        return SimpleNamespace(data=None)

    def execute_delete_candidate(self):
        db, uid = self.client.db, self.client.uid
        if db.get("fail_delete"):
            raise RuntimeError("database unavailable")
        profile_ids = {row["id"] for row in db["profiles"] if row["auth_user_id"] == uid}
        job_id = int(self.params["p_job_id"])
        candidate_id = int(self.params["p_candidate_id"])
        job = next(
            (row for row in db["jobs"] if row["id"] == job_id and row["criado_por"] in profile_ids),
            None,
        )
        if job is None:
            raise LookupError("vaga indisponível")
        resume = next(
            (
                row
                for row in db.get("resumes", [])
                if row["id"] == candidate_id and row.get("vaga_id") == job_id
            ),
            None,
        )
        if resume is None:
            raise LookupError("Candidato não encontrado nesta vaga.")
        db["analyses"] = [
            row
            for row in db.get("analyses", [])
            if not (row.get("vaga_id") == job_id and row.get("curriculo_id") == candidate_id)
        ]
        db["resumes"].remove(resume)
        return SimpleNamespace(data=None)


class WebFiltersTestCase(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.tmp = tempfile.TemporaryDirectory()
        from cachelib import FileSystemCache

        self.previous_cache = app.session_interface.cache
        app.session_interface.cache = FileSystemCache(self.tmp.name, mode=0o600)
        self.db = {
            "profiles": [],
            "jobs": [],
            "resumes": [],
            "users": {
                "u1": {"email": "ana@example.test", "password": "password1"},
                "u2": {"email": "bia@example.test", "password": "password2"},
            },
        }
        self.patch = patch(
            "app.routes.create_supabase_client", side_effect=lambda: FakeClient(self.db)
        )
        self.patch.start()
        self.client = app.test_client()

    def tearDown(self):
        self.patch.stop()
        app.session_interface.cache = self.previous_cache
        self.tmp.cleanup()

    def post(self, path, data, client=None):
        return (client or self.client).post(path, data=data, headers={"Origin": "http://localhost"})

    def login(self, client=None, email="ana@example.test", password="password1"):
        return self.post("/login", {"email": email, "password": password}, client)

    def create(self, title="Vaga de teste"):
        return self.post("/nova-vaga", {"title": title, "description": "Python\nSQL"})

    def test_requires_real_session(self):
        with self.client.session_transaction() as sess:
            sess["user_email"] = "mock@example.test"
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_invalid_login(self):
        self.assertEqual(self.login(password="wrong").status_code, 401)
        self.assertFalse(self.db["profiles"])

    def test_profile_and_server_side_session(self):
        response = self.login()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.db["profiles"]), 1)
        self.assertNotIn("password", self.db["profiles"][0])
        self.assertNotIn("senha_hash", self.db["profiles"][0])
        self.assertNotIn("access-u1", str(response.headers.getlist("Set-Cookie")))
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_edit_profile_page_shows_current_values(self):
        self.login()
        response = self.client.get("/perfil")
        page = response.data.decode()
        self.assertEqual(response.status_code, 200)
        self.assertRegex(page, r'name="name"\s+value="ana"')
        self.assertRegex(page, r'name="email"\s+value="ana@example\.test"')
        self.assertRegex(page, r'name="company"\s+value=""')
        self.assertIn('name="password"', page)
        self.assertIn('href="/logout"', page)
        self.assertGreater(page.index("Salvar alterações"), page.index("Alterar senha"))
        self.assertGreater(page.index("Sair da conta"), page.index("Salvar alterações"))
        self.assertIn('class="profile-logout-link"', page)

    def test_configuracoes_opens_profile_page(self):
        self.login()
        response = self.client.get("/configuracoes")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/perfil")

    def test_edit_profile_updates_auth_and_profile(self):
        self.login()
        self.db["profiles"][0]["senha_hash"] = "legacy-hash"
        response = self.post(
            "/perfil",
            {
                "name": "Ana Silva",
                "email": "ana.silva@example.test",
                "company": "Empresa Nova",
                "password": "newpassword1",
                "password_confirm": "newpassword1",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db["users"]["u1"]["email"], "ana.silva@example.test")
        self.assertEqual(self.db["users"]["u1"]["password"], "newpassword1")
        self.assertEqual(
            self.db["users"]["u1"]["metadata"], {"name": "Ana Silva", "company": "Empresa Nova"}
        )
        profile = self.db["profiles"][0]
        self.assertEqual(
            (profile["nome"], profile["email"], profile["empresa"]),
            ("Ana Silva", "ana.silva@example.test", "Empresa Nova"),
        )
        with self.client.session_transaction() as sess:
            self.assertEqual(sess["user_name"], "Ana Silva")
            self.assertEqual(sess["user_email"], "ana.silva@example.test")

    def test_password_change_does_not_require_profile_database_update(self):
        self.login()
        self.db["profiles"][0]["empresa"] = "Empresa"
        self.db["fail_update"] = True
        response = self.post(
            "/perfil",
            {
                "name": "ana",
                "email": "ana@example.test",
                "company": "Empresa",
                "password": "newpassword1",
                "password_confirm": "newpassword1",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db["users"]["u1"]["password"], "newpassword1")

    def test_profile_account_update_depends_on_small_contracts(self):
        calls = []

        class AuthOnly:
            def update_user(self, attributes):
                calls.append(("auth", attributes))
                return SimpleNamespace(
                    user=SimpleNamespace(
                        email="nova@example.test",
                    )
                )

        class PersistenceOnly:
            def update_profile(self, profile_id, auth_user_id, values):
                calls.append(("profile", profile_id, auth_user_id, values))
                return {
                    "id": profile_id,
                    "auth_user_id": auth_user_id,
                    "nome": "Ana Nova",
                    "email": "nova@example.test",
                    "empresa": "Empresa Nova",
                }

        profile = {
            "id": 7,
            "auth_user_id": "u1",
            "nome": "Ana",
            "email": "ana@example.test",
            "empresa": "Empresa",
        }
        form = {
            "name": "Ana Nova",
            "email": "nova@example.test",
            "company": "Empresa Nova",
        }

        updated = update_profile_account(
            AuthOnly(),
            PersistenceOnly(),
            profile,
            "u1",
            form,
            "newpassword1",
        )

        self.assertEqual(updated["nome"], "Ana Nova")
        self.assertEqual(calls[0][0], "auth")
        self.assertEqual(
            calls[0][1],
            {
                "data": {"name": "Ana Nova", "company": "Empresa Nova"},
                "email": "nova@example.test",
                "password": "newpassword1",
            },
        )
        self.assertEqual(
            calls[1],
            (
                "profile",
                7,
                "u1",
                {"nome": "Ana Nova", "email": "nova@example.test", "empresa": "Empresa Nova"},
            ),
        )

    def test_edit_profile_rejects_mismatched_passwords(self):
        self.login()
        response = self.post(
            "/perfil",
            {
                "name": "Ana",
                "email": "ana@example.test",
                "company": "Empresa",
                "password": "newpassword1",
                "password_confirm": "different",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.db["users"]["u1"]["password"], "password1")

    def test_edit_profile_rejects_invalid_email(self):
        self.login()
        response = self.post(
            "/perfil",
            {
                "name": "Ana",
                "email": "email-invalido",
                "company": "Empresa",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Informe um endere", response.data.decode())
        self.assertEqual(self.db["profiles"][0]["email"], "ana@example.test")

    def test_edit_profile_rejects_short_password(self):
        self.login()
        response = self.post(
            "/perfil",
            {
                "name": "Ana",
                "email": "ana@example.test",
                "company": "Empresa",
                "password": "curta",
                "password_confirm": "curta",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("entre 8 e 128 caracteres", response.data.decode())

    def test_create_and_reopen_job(self):
        self.login()
        response = self.create()
        self.assertEqual(response.status_code, 302)
        row = self.db["jobs"][0]
        self.assertEqual(row["descricao"], "Python\nSQL")
        self.assertEqual(row["criado_por"], self.db["profiles"][0]["id"])
        self.assertEqual(json.loads(row["requisitos"])["status"], "pendente_revisao")
        self.assertIn(b"Vaga de teste", self.client.get("/").data)
        self.assertEqual(self.client.get("/vagas/1").status_code, 200)

    def test_job_form_shows_save_action_feedback(self):
        self.login()
        page = self.client.get("/nova-vaga").data.decode()
        self.assertIn("Salvar Vaga", page)
        self.assertIn("btn.textContent = 'Salvando vaga...';", page)
        self.assertNotIn("Processando os requisitos da vaga com IA...", page)

    def test_persists_after_logout(self):
        self.login()
        self.create()
        self.client.get("/logout")
        self.login()
        self.assertIn(b"Vaga de teste", self.client.get("/").data)
        self.assertEqual(len(self.db["jobs"]), 1)

    def test_other_owner_not_visible(self):
        self.login()
        self.create()
        second = app.test_client()
        self.login(second, "bia@example.test", "password2")
        self.assertEqual(second.get("/vagas/1").status_code, 404)
        self.assertNotIn(b"Vaga de teste", second.get("/").data)

    def test_invalid_job_does_not_fallback(self):
        self.login()
        self.create()
        for identifier in ["999", "abc", "-1"]:
            self.assertEqual(self.client.get("/vagas/" + identifier).status_code, 404)

    def test_save_failure_not_success(self):
        self.login()
        self.db["fail_insert"] = True
        response = self.create()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.db["jobs"])

    def test_empty_job_rejected(self):
        self.login()
        self.assertEqual(self.post("/nova-vaga", {"title": "", "description": ""}).status_code, 400)
        self.assertFalse(self.db["jobs"])

    def test_no_fake_upload_without_files(self):
        self.login()
        self.create()
        response = self.post("/vagas/1/adicionar-curriculos", {})
        self.assertEqual(response.status_code, 400)

    def test_pdf_upload_to_job(self):
        from test_pdf_upload import make_sample_pdf
        import io

        self.login()
        self.create()
        pdf_bytes = make_sample_pdf(
            [
                "Marcos Lima",
                "marcos@test.com",
                "TECHNICAL SKILLS",
                "Python, Docker",
                "EXPERIENCE",
                "Dev Python",
            ]
        )
        data = {"files": (io.BytesIO(pdf_bytes), "marcos_cv.pdf")}
        response = self.client.post(
            "/vagas/1/adicionar-curriculos",
            data=data,
            content_type="multipart/form-data",
            headers={"Origin": "http://localhost"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.db["resumes"]), 1)
        saved = self.db["resumes"][0]
        self.assertEqual(saved["nome_arquivo"], "marcos_cv.pdf")
        self.assertEqual(saved["vaga_id"], 1)
        self.assertIn("[E-MAIL OCULTO]", saved["texto_anonimizado"])

        vagas_page = self.client.get("/vagas/1").data.decode("utf-8")
        self.assertIn("Candidato #1", vagas_page)
        self.assertNotIn("Marcos Lima", vagas_page)

        detalhe_page = self.client.get("/vagas/1/candidato/1").data.decode("utf-8")
        self.assertIn("Candidato #1", detalhe_page)
        self.assertNotIn("Marcos Lima", detalhe_page)
        self.assertIn("Oculto (disponível após aprovação)", detalhe_page)
        self.assertIn("candidate-status-form", detalhe_page)

        status_update = self.post("/vagas/1/candidato/1/status", {"status": "Aprovado"})
        self.assertEqual(status_update.status_code, 302)
        self.assertEqual(self.db["resumes"][0]["status"], "Aprovado")

        detalhe_aprovado = self.client.get("/vagas/1/candidato/1").data.decode("utf-8")
        self.assertIn("Marcos Lima", detalhe_aprovado)
        self.assertIn("marcos@test.com", detalhe_aprovado)
        self.assertNotIn("candidate-status-form", detalhe_aprovado)

        status_update = self.post("/vagas/1/candidato/1/status", {"status": "Descartado"})
        self.assertEqual(status_update.status_code, 302)
        detalhe_descartado = self.client.get("/vagas/1/candidato/1").data.decode("utf-8")
        self.assertIn("Descartado", detalhe_descartado)
        self.assertNotIn("candidate-status-form", detalhe_descartado)

    def test_upload_page_advertises_only_pdf_and_reports_other_formats(self):
        import io

        self.login()
        self.create()
        page = self.client.get("/vagas/1/adicionar-curriculos").data.decode()
        self.assertIn("Formato aceito: PDF.", page)
        self.assertNotIn(".docx", page)
        self.assertIn('accept=".pdf"', page)
        response = self.client.post(
            "/vagas/1/adicionar-curriculos",
            data={"files": (io.BytesIO(b"not a PDF"), "curriculo.docx")},
            content_type="multipart/form-data",
            headers={"Origin": "http://localhost"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("Envie arquivos no formato PDF.", self.client.get("/vagas/1").data.decode())
        self.assertFalse(self.db["resumes"])

    def test_original_filters_render(self):
        self.login()
        self.create()
        page = self.client.get("/vagas/1").data.decode()
        for identifier in [
            "filter-search",
            "filter-status",
            "filter-date",
            "filter-sort",
            "select-job-rank",
        ]:
            self.assertIn('id="' + identifier + '"', page)
        upload = self.client.get("/vagas/1/adicionar-curriculos").data.decode()
        for identifier in ["triagem-search", "triagem-status", "triagem-date", "btn-ver-ranking"]:
            self.assertIn('id="' + identifier + '"', upload)

    def test_email_confirmation_does_not_login(self):
        self.db["confirmation_required"] = True
        response = self.post(
            "/cadastro",
            {
                "name": "Ana",
                "company": "Empresa",
                "email": "new@example.test",
                "password": "password123",
                "password_confirm": "password123",
            },
        )
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as sess:
            self.assertNotIn("sb_access_token", sess)

    def test_signup_without_confirmation_session(self):
        response = self.post(
            "/cadastro",
            {
                "name": "Ana",
                "company": "Empresa",
                "email": "new@example.test",
                "password": "password123",
                "password_confirm": "password123",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db["profiles"][0]["nome"], "Ana")

    def test_cross_origin_rejected(self):
        self.login()
        response = self.client.post(
            "/nova-vaga",
            data={"title": "X", "description": "Y"},
            headers={"Origin": "https://other.test"},
        )
        self.assertEqual(response.status_code, 403)

    def test_no_origin_rejected(self):
        self.assertEqual(
            self.client.post("/login", data={"email": "a", "password": "b"}).status_code, 403
        )

    def test_logout_clears_local_session(self):
        self.login()
        self.client.get("/logout")
        with self.client.session_transaction() as sess:
            self.assertNotIn("sb_access_token", sess)

    def test_vagas_redirects_to_first_job(self):
        self.login()
        self.create()
        response = self.client.get("/vagas")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/vagas/1")

    def test_edit_job_prefilled_and_updates(self):
        self.login()
        self.create()
        get_res = self.client.get("/vagas/1/editar")
        self.assertEqual(get_res.status_code, 200)
        self.assertIn("Vaga de teste", get_res.data.decode())
        post_res = self.post(
            "/vagas/1/editar",
            {"title": "Vaga Atualizada", "description": "Python avançado", "status": "Encerrada"},
        )
        self.assertEqual(post_res.status_code, 302)
        row = self.db["jobs"][0]
        self.assertEqual(row["titulo"], "Vaga Atualizada")
        self.assertEqual(row["status"], "Encerrada")
        self.assertEqual(row["descricao"], "Python avançado")

    def test_requirement_guidance_on_create_and_edit(self):
        self.login()
        self.create()
        for path in ("/nova-vaga", "/vagas/1/editar"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                page = response.data.decode("utf-8")
                self.assertIn("Prepare os requisitos", page)
                self.assertIn("Prioridade", page)
                self.assertIn("Ajustes avan", page)

    def test_edit_other_owner_job_forbidden(self):
        self.login()
        self.create()
        second = app.test_client()
        self.login(second, "bia@example.test", "password2")
        self.assertEqual(second.get("/vagas/1/editar").status_code, 404)
        self.assertEqual(
            self.post(
                "/vagas/1/editar",
                {"title": "Hacked", "description": "X", "status": "Aberta"},
                second,
            ).status_code,
            404,
        )
        self.assertEqual(self.db["jobs"][0]["titulo"], "Vaga de teste")

    def test_dashboard_lists_vagas_with_contextual_actions(self):
        self.login()
        self.create()
        page = self.client.get("/").data.decode()
        self.assertIn("Vagas cadastradas", page)
        self.assertIn("Opções da vaga", page)
        self.assertIn("Editar vaga", page)
        self.assertIn("Excluir vaga", page)

    def test_delete_empty_job_from_dashboard_action(self):
        self.login()
        self.create()
        response = self.post("/vagas/1/excluir", {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        self.assertEqual(self.db["jobs"], [])
        self.assertIn("Vaga excluída com sucesso", self.client.get("/").data.decode())

    def test_delete_job_with_candidates_after_confirmation(self):
        self.login()
        self.create()
        self.db["resumes"].append({"id": 1, "vaga_id": 1})
        self.db["analyses"] = [{"id": 1, "vaga_id": 1, "curriculo_id": 1}]
        page = self.client.get("/").data.decode()
        self.assertIn('onsubmit="return confirm(', page)
        self.assertIn("Todos os currículos e análises vinculados também serão removidos", page)
        response = self.post("/vagas/1/excluir", {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db["jobs"], [])
        self.assertEqual(self.db["resumes"], [])
        self.assertEqual(self.db["analyses"], [])
        self.assertIn(
            "1 currículo(s) e análises vinculados foram removidos",
            self.client.get("/").data.decode(),
        )

    def test_delete_candidate_after_confirmation(self):
        self.login()
        self.create()
        self.db["resumes"].append({"id": 1, "vaga_id": 1, "status": "Pendente"})
        self.db["analyses"] = [{"id": 1, "vaga_id": 1, "curriculo_id": 1}]
        page = self.client.get("/vagas/1/candidato/1").data.decode()
        self.assertIn("Excluir candidato", page)
        self.assertIn("O currículo e a análise vinculada serão removidos permanentemente", page)
        response = self.post("/vagas/1/candidato/1/excluir", {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/vagas/1")
        self.assertEqual(self.db["resumes"], [])
        self.assertEqual(self.db["analyses"], [])
        ranking = self.client.get("/vagas/1").data.decode()
        self.assertIn("Candidato excluído com sucesso", ranking)

    def test_delete_other_owner_job_forbidden(self):
        self.login()
        self.create()
        second = app.test_client()
        self.login(second, "bia@example.test", "password2")
        self.assertEqual(self.post("/vagas/1/excluir", {}, second).status_code, 404)
        self.assertEqual(len(self.db["jobs"]), 1)

    def test_missing_delete_migration_has_actionable_error(self):
        self.login()
        self.create()
        self.db["fail_delete"] = "PGRST202"
        response = self.post("/vagas/1/excluir", {})
        self.assertEqual(response.status_code, 503)
        self.assertIn("sql/005_excluir_vagas.sql", response.data.decode())
        self.assertEqual(len(self.db["jobs"]), 1)

    def test_create_and_edit_job_with_classified_requirements(self):
        self.login()
        res = self.post(
            "/nova-vaga",
            {
                "title": "Vaga Completa",
                "description": "Texto da vaga",
                "req_id": ["", ""],
                "req_text": ["Python", "Trabalho em equipe"],
                "req_tipo": ["tecnico", "comportamental"],
                "req_nivel": ["obrigatorio", "desejavel"],
            },
        )
        self.assertEqual(res.status_code, 302)
        job = self.db["jobs"][-1]
        import json

        reqs = json.loads(job["requisitos"])
        self.assertEqual(reqs["status"], "revisado")
        self.assertEqual(len(reqs["items"]), 2)
        self.assertEqual(reqs["items"][0]["tipo"], "tecnico")
        self.assertEqual(reqs["items"][1]["tipo"], "comportamental")
        res_edit = self.post(
            f"/vagas/{job['id']}/editar",
            {
                "title": "Vaga Completa",
                "description": "Texto da vaga",
                "status": "Aberta",
                "req_id": [reqs["items"][0]["id"], ""],
                "req_text": ["Python Avançado", "Comunicação"],
                "req_tipo": ["tecnico", "comportamental"],
                "req_nivel": ["obrigatorio", "obrigatorio"],
            },
        )
        self.assertEqual(res_edit.status_code, 302)
        updated = json.loads(self.db["jobs"][-1]["requisitos"])
        self.assertEqual(updated["items"][0]["id"], "R1")
        self.assertEqual(updated["items"][0]["text"], "Python Avançado")
        self.assertEqual(updated["items"][1]["id"], "R3")


if __name__ == "__main__":
    unittest.main()
