import pytest

from app.services.lead_scoring import (
    calculate_lead_score,
    determine_priority,
    score_budget,
    score_description,
    score_project_type,
    score_timeline,
)


class TestScoreBudgetPEN:
    @pytest.mark.parametrize(
        "rango,expected",
        [
            ("< S/ 1,500", 10),
            ("S/ 1,500 - S/ 5,000", 25),
            ("S/ 5,000 - S/ 15,000", 35),
            ("> S/ 15,000", 45),
        ],
    )
    def test_pen_ranges(self, rango: str, expected: int):
        assert score_budget(rango, "PEN") == expected


class TestScoreBudgetUSD:
    @pytest.mark.parametrize(
        "rango,expected",
        [
            ("< $400 USD", 10),
            ("$400 - $1,350 USD", 25),
            ("$1,350 - $4,000 USD", 35),
            ("> $4,000 USD", 45),
        ],
    )
    def test_usd_ranges(self, rango: str, expected: int):
        assert score_budget(rango, "USD") == expected

    def test_invalid_currency_or_range_raises(self):
        with pytest.raises(ValueError):
            score_budget("> S/ 15,000", "EUR")
        with pytest.raises(ValueError):
            score_budget("presupuesto inventado", "PEN")


class TestScoreDimensions:
    @pytest.mark.parametrize(
        "plazo,expected",
        [
            ("Urgente (< 2 semanas)", 20),
            ("1-2 meses", 25),
            ("3+ meses / Flexible", 10),
        ],
    )
    def test_timeline_scores(self, plazo: str, expected: int):
        assert score_timeline(plazo) == expected

    def test_project_type_scores(self):
        assert score_project_type("software") == 15
        assert score_project_type("landing") == 10
        with pytest.raises(ValueError):
            score_project_type("mobile")

    def test_description_scores(self):
        short_desc = "Necesito una web corporativa."
        long_desc = "A" * 80
        assert len(short_desc) < 80
        assert score_description(short_desc) == 5
        assert score_description(long_desc) == 15
        assert score_description("   " + ("x" * 79) + "   ") == 5


class TestPriorityAndTotal:
    def test_max_score_pen_alta(self):
        result = calculate_lead_score(
            tipo_proyecto="software",
            moneda="PEN",
            rango_presupuesto="> S/ 15,000",
            plazo="1-2 meses",
            descripcion="Necesitamos una plataforma web B2B con panel administrativo, reportes en tiempo real y flujo comercial completo.",
        )
        assert result.puntaje == 100
        assert result.nivel_prioridad == "alta"

    def test_media_score_usd(self):
        # 25 (Tramo 2 USD) + 20 (Urgente) + 10 (landing) + 5 (<80 chars) = 60 -> media
        result = calculate_lead_score(
            tipo_proyecto="landing",
            moneda="USD",
            rango_presupuesto="$400 - $1,350 USD",
            plazo="Urgente (< 2 semanas)",
            descripcion="Landing page de captacion para campana.",
        )
        assert result.puntaje == 60
        assert result.nivel_prioridad == "media"

    def test_min_score_baja(self):
        # 10 (Tramo 1) + 10 (3+ meses) + 10 (landing) + 5 (<80 chars) = 35 -> baja
        result = calculate_lead_score(
            tipo_proyecto="landing",
            moneda="PEN",
            rango_presupuesto="< S/ 1,500",
            plazo="3+ meses / Flexible",
            descripcion="Web simple.",
        )
        assert result.puntaje == 35
        assert result.nivel_prioridad == "baja"

    def test_priority_thresholds(self):
        assert determine_priority(70) == "alta"
        assert determine_priority(69) == "media"
        assert determine_priority(40) == "media"
        assert determine_priority(39) == "baja"
