from app.config import Settings
from app.db.models import LeadRead
from app.services.llm_client import generate_lead_draft, is_valid_api_key


def _sample_lead(moneda: str = "USD") -> LeadRead:
    rango = "$1,350 - $4,000 USD" if moneda == "USD" else "S/ 5,000 - S/ 15,000"
    return LeadRead(
        id=1,
        nombre="Lucia Vega",
        empresa="Estudio Vega",
        tipo_proyecto="software",
        moneda=moneda,
        rango_presupuesto=rango,
        plazo="1-2 meses",
        descripcion="Portal para gestion de clientes, cotizaciones y seguimiento comercial con alertas.",
        contacto="lucia@estudiovega.pe",
        puntaje=90,
        nivel_prioridad="alta",
        estado="Nuevo",
        borrador_respuesta=None,
        created_at="2026-12-10T10:00:00+00:00",
        updated_at="2026-12-10T10:00:00+00:00",
    )


def test_placeholder_api_keys_rejected():
    assert is_valid_api_key("") is False
    assert is_valid_api_key("   ") is False
    assert is_valid_api_key("colocar_tu_api_key_real_aqui") is False
    assert is_valid_api_key("real-looking-key-123456") is True


def test_fallback_when_api_key_missing_or_placeholder():
    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="colocar_tu_api_key_real_aqui",
        LLM_MODEL="gemini-2.5-flash",
    )
    result = generate_lead_draft(_sample_lead("PEN"), settings)

    assert result.mode == "fallback"
    assert result.reason is not None
    assert "fallback" in result.reason.lower() or "api_key" in result.reason.lower()
    assert "Lucia Vega" in result.draft
    assert "PEN" in result.draft or "S/" in result.draft
    assert "S/ 5,000 - S/ 15,000" in result.draft


def test_llm_client_uses_google_genai_and_handles_errors():
    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="fake-valid-key-for-unit-test",
        LLM_MODEL="gemini-2.5-flash",
    )

    class _FakeResponse:
        text = "Hola Lucia, revisamos tu proyecto en USD ($1,350 - $4,000 USD). Agendemos una llamada."

    class _FakeModels:
        def __init__(self):
            self.last_prompt = ""
            self.last_model = ""

        def generate_content(self, *, model: str, contents: str):
            self.last_model = model
            self.last_prompt = contents
            return _FakeResponse()

    class _FakeClient:
        def __init__(self, api_key: str):
            self.api_key = api_key
            self.models = _FakeModels()

    captured = {}

    def _factory(api_key: str):
        client = _FakeClient(api_key)
        captured["client"] = client
        return client

    result = generate_lead_draft(_sample_lead("USD"), settings, client_factory=_factory)
    assert result.mode == "llm"
    assert "USD" in captured["client"].models.last_prompt
    assert "$1,350 - $4,000 USD" in captured["client"].models.last_prompt
    assert "Agendemos una llamada" in result.draft

    def _failing_factory(api_key: str):
        raise RuntimeError("Network timeout")

    fallback_on_error = generate_lead_draft(
        _sample_lead("USD"), settings, client_factory=_failing_factory
    )
    assert fallback_on_error.mode == "fallback"
    assert fallback_on_error.reason is not None
    assert "fake-valid-key-for-unit-test" not in fallback_on_error.reason
