import json
from pathlib import Path
import pytest

from app.config import Settings
from app.db.database import create_lead, get_connection, init_db
from app.db.models import LeadCreate
from app.services.blueprint_engine import (
    BLUEPRINT_FILENAMES,
    create_blueprint_zip_bytes,
    generate_blueprint_from_lead,
    generate_blueprint_from_text_or_file,
    normalize_slug,
    resolve_blueprint_dir,
    update_design_tokens,
)


def _make_settings(tmp_path: Path, api_key: str = "") -> Settings:
    return Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY=api_key,
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'test_bp.db').as_posix()}",
        OUTPUT_DIR=(tmp_path / "output").as_posix(),
        WEBHOOK_ALERT_URL="",
    )


def test_normalize_slug_sanitizes_characters():
    assert normalize_slug("Clínica Norte S.A.C.!") == "clinica-norte-s-a-c"
    assert normalize_slug("  ../../etc/passwd  ") == "etc-passwd"
    assert normalize_slug("   ---   ") == "cliente-proyecto"


def test_path_traversal_blocked_on_resolve(tmp_path: Path):
    output_root = tmp_path / "output"
    output_root.mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValueError):
        resolve_blueprint_dir(output_root, "../secrets")
    with pytest.raises(ValueError):
        resolve_blueprint_dir(output_root, "..\\secrets")
    with pytest.raises(ValueError):
        resolve_blueprint_dir(output_root, "foo/bar")
    valid = resolve_blueprint_dir(output_root, "acme-corp")
    assert valid == (output_root / "acme-corp").resolve()


@pytest.mark.parametrize(
    "filename,raw_bytes,fuente_tipo",
    [
        ("brief.md", b"# Cliente Alfa\nNecesitamos una landing page comercial.", "upload"),
        ("notas.txt", b"Cliente Beta requiere sistema de reservas en linea.", "upload"),
        (
            "resumen.json",
            b'{"cliente": "Cliente Gamma", "alcance": "Portal de pedidos B2B"}',
            "upload",
        ),
    ],
)
def test_generate_blueprint_accepts_md_txt_json_files(
    tmp_path: Path, filename: str, raw_bytes: bytes, fuente_tipo: str
):
    settings = _make_settings(tmp_path)
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)

    with get_connection(db_path) as conn:
        result = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo=fuente_tipo,
            filename=filename,
            raw_bytes=raw_bytes,
            pasted_text="",
            client_name="",
        )

    assert result.run.mode == "fallback"
    assert result.run.reason
    out_dir = Path(result.run.output_dir)
    assert out_dir.exists()
    for fname in BLUEPRINT_FILENAMES:
        fpath = out_dir / fname
        assert fpath.exists()
        assert fpath.read_text(encoding="utf-8").strip() != ""

    # 02_sitemap_y_flujos.md must contain valid Mermaid block
    sitemap = (out_dir / "02_sitemap_y_flujos.md").read_text(encoding="utf-8")
    assert "```mermaid" in sitemap
    # 03_design_tokens.json must be valid JSON
    tokens = json.loads((out_dir / "03_design_tokens.json").read_text(encoding="utf-8"))
    assert isinstance(tokens, dict)
    assert "colors" in tokens


def test_rejects_empty_input_and_invalid_extensions(tmp_path: Path):
    settings = _make_settings(tmp_path)
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)

    with get_connection(db_path) as conn:
        with pytest.raises(ValueError):
            generate_blueprint_from_text_or_file(
                conn,
                settings=settings,
                fuente_tipo="paste",
                filename=None,
                raw_bytes=None,
                pasted_text="   ",
            )
        with pytest.raises(ValueError):
            generate_blueprint_from_text_or_file(
                conn,
                settings=settings,
                fuente_tipo="upload",
                filename="video_reunion.mp4",
                raw_bytes=b"binary",
                pasted_text="",
            )
        with pytest.raises(ValueError):
            generate_blueprint_from_text_or_file(
                conn,
                settings=settings,
                fuente_tipo="upload",
                filename="roto.json",
                raw_bytes=b"{not-valid-json",
                pasted_text="",
            )


def test_incremental_slug_avoids_integrity_error_in_db_and_disk(tmp_path: Path):
    settings = _make_settings(tmp_path)
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)

    with get_connection(db_path) as conn:
        r1 = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Proyecto inicial para Ferreteria Sol.",
            client_name="Ferreteria Sol",
        )
        r2 = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Segunda iteracion para Ferreteria Sol.",
            client_name="Ferreteria Sol",
        )
        # Simulate pre-existing folder on disk only (not in DB) for slug-3
        (Path(settings.OUTPUT_DIR) / "ferreteria-sol-3").mkdir(
            parents=True, exist_ok=True
        )
        r3 = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Tercera iteracion para Ferreteria Sol.",
            client_name="Ferreteria Sol",
        )

    assert r1.run.slug_cliente == "ferreteria-sol"
    assert r2.run.slug_cliente == "ferreteria-sol-2"
    assert r3.run.slug_cliente == "ferreteria-sol-4"


@pytest.mark.parametrize(
    "moneda,rango",
    [
        ("PEN", "S/ 5,000 - S/ 15,000"),
        ("USD", "$1,350 - $4,000 USD"),
    ],
)
def test_generate_blueprint_from_lead_preserves_currency(
    tmp_path: Path, moneda: str, rango: str
):
    settings = _make_settings(tmp_path)
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)

    with get_connection(db_path) as conn:
        lead = create_lead(
            conn,
            LeadCreate(
                nombre="Elena Rojas",
                empresa=f"Empresa {moneda}",
                tipo_proyecto="software",
                moneda=moneda,
                rango_presupuesto=rango,
                plazo="1-2 meses",
                descripcion="Sistema web con autenticacion, reportes y tablero comercial en tiempo real.",
                contacto="elena@empresa.com",
            ),
            puntaje=85,
            nivel_prioridad="alta",
        )
        result = generate_blueprint_from_lead(conn, lead.id, settings)

    assert result.run.fuente_tipo == "lead"
    assert result.run.lead_id == lead.id
    alcance = (Path(result.run.output_dir) / "01_alcance_mvp.md").read_text(
        encoding="utf-8"
    )
    assert moneda in alcance
    assert rango in alcance


def test_llm_success_and_fallback_on_invalid_json_or_timeout(tmp_path: Path):
    settings = _make_settings(tmp_path, api_key="valid-test-key-xyz")
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)

    valid_payload = json.dumps(
        {
            "alcance_mvp_md": "# Alcance MVP\n- Modulo principal\n## Exclusiones\n- Sin app nativa",
            "sitemap_y_flujos_md": "# Sitemap\n```mermaid\nflowchart TD\n  A[Inicio] --> B[Panel]\n```",
            "design_tokens": {
                "colors": {"primary": "#4f46e5", "background": "#f8fafc"},
                "typography": {"fontFamily": "Inter"},
                "spacing": {"base": "16px"},
            },
            "engram_seed_md": "# Engram Seed\n- ADR-101: MVP web",
        }
    )

    class _FakeResp:
        def __init__(self, text: str):
            self.text = text

    class _FakeClient:
        def __init__(self, text_to_return: str | Exception):
            self._res = text_to_return
            self.models = self

        def generate_content(self, *, model: str, contents: str):
            if isinstance(self._res, Exception):
                raise self._res
            return _FakeResp(self._res)

    with get_connection(db_path) as conn:
        ok_res = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Portal de reservas para clinica dental.",
            client_name="Clinica Dental",
            client_factory=lambda _k: _FakeClient(valid_payload),
        )
        assert ok_res.run.mode == "llm"
        assert ok_res.run.reason is None

        bad_json_res = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Portal de reservas.",
            client_name="Clinica Dos",
            client_factory=lambda _k: _FakeClient("esto no es json"),
        )
        assert bad_json_res.run.mode == "fallback"
        assert "JSON" in (bad_json_res.run.reason or "")

        timeout_res = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Sistema logistico.",
            client_name="Logistica Tres",
            client_factory=lambda _k: _FakeClient(TimeoutError("LLM timeout")),
        )
        assert timeout_res.run.mode == "fallback"
        assert "TimeoutError" in (timeout_res.run.reason or "")
        assert "valid-test-key-xyz" not in (timeout_res.run.reason or "")


def test_update_design_tokens_and_zip_export(tmp_path: Path):
    settings = _make_settings(tmp_path)
    db_path = tmp_path / "test_bp.db"
    init_db(db_path)
    output_root = Path(settings.OUTPUT_DIR)

    with get_connection(db_path) as conn:
        res = generate_blueprint_from_text_or_file(
            conn,
            settings=settings,
            fuente_tipo="paste",
            pasted_text="Ecommerce boutique de cafe peruano.",
            client_name="Cafe Altura",
        )

    slug = res.run.slug_cliente
    tokens_path = output_root / slug / "03_design_tokens.json"
    original_tokens = tokens_path.read_text(encoding="utf-8")

    # Invalid JSON must fail without overwriting disk
    with pytest.raises(ValueError):
        update_design_tokens(output_root, slug, "{invalid json")
    assert tokens_path.read_text(encoding="utf-8") == original_tokens

    # Valid JSON overwrites cleanly
    new_json = '{"colors": {"primary": "#0f172a"}, "typography": {"fontFamily": "Sora"}}'
    updated = update_design_tokens(output_root, slug, new_json)
    assert updated["colors"]["primary"] == "#0f172a"
    assert json.loads(tokens_path.read_text(encoding="utf-8"))["colors"]["primary"] == "#0f172a"

    # ZIP contains the 4 deterministic files
    import io
    import zipfile

    zip_bytes = create_blueprint_zip_bytes(output_root, slug)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        assert set(zf.namelist()) == set(BLUEPRINT_FILENAMES)
