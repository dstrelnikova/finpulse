import pytest

from app.infrastructure.moex.moex_service import MoexService


@pytest.mark.unit
def test_moex_service_returns_fallback_on_fetch_error(monkeypatch):
    svc = MoexService()

    def _boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(svc, "_fetch_quotes_rows", _boom)

    data = svc.get_imoex_quotes(limit=3)

    assert data.fallback is True
    assert len(data.items) == 3
    assert data.source.startswith("MOEX ISS")


@pytest.mark.unit
def test_moex_service_clamps_limit_to_available_tickers(monkeypatch):
    svc = MoexService()

    captured = {}

    def _fake_fetch(tickers):
        captured["tickers"] = tickers
        return []

    monkeypatch.setattr(svc, "_fetch_quotes_rows", _fake_fetch)

    svc.get_imoex_quotes(limit=999)

    assert len(captured["tickers"]) <= 12
    assert len(captured["tickers"]) > 0


@pytest.mark.unit
def test_moex_service_calculates_change_percent_fallback():
    assert MoexService._calc_change_percent(last=105.0, change=5.0) == 5.0


@pytest.mark.unit
@pytest.mark.parametrize(
    ("last", "change", "previous_close", "expected"),
    [(105.0, 5.0, 100.0, 5.0), (95.0, -5.0, 100.0, -5.0), (100.0, 0.0, 100.0, 0.0)],
)
def test_moex_change_percent_uses_documented_change_and_previous_close(
    last, change, previous_close, expected
):
    assert MoexService._calc_change_percent(last, change, previous_close) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("last", "change", "previous_close"),
    [(None, 1.0, 100.0), (100.0, None, 100.0), (5.0, 5.0, 0.0), (105.0, 5.0, 99.0)],
)
def test_moex_change_percent_rejects_missing_zero_or_inconsistent_source_values(
    last, change, previous_close
):
    assert MoexService._calc_change_percent(last, change, previous_close) is None


@pytest.mark.unit
def test_moex_numeric_parser_rejects_nonfinite_and_malformed_values():
    assert MoexService._to_float("not-a-price") is None
    assert MoexService._to_float("NaN") is None
    assert MoexService._to_float("Infinity") is None


@pytest.mark.unit
def test_moex_quote_mapping_uses_documented_fields_not_unknown_percent_field(monkeypatch):
    service = MoexService()
    requested = {}

    def fake_get_json(url, retries=2):
        requested["url"] = url
        return {
            "securities": {
                "columns": ["SECID", "SHORTNAME", "PREVPRICE"],
                "data": [["SBER", "Sberbank", 100.0]],
            },
            "marketdata": {
                "columns": ["SECID", "LAST", "CHANGE", "UPDATETIME", "LASTTOPREVPRICE"],
                "data": [["SBER", 105.0, 5.0, "12:00:00", 777.0]],
            },
        }

    monkeypatch.setattr(service, "_get_json_with_retries", fake_get_json)
    quote = service._fetch_quotes_rows(["SBER"])[0]
    assert "securities.columns=SECID,SHORTNAME,PREVPRICE" in requested["url"]
    assert quote.change_percent == 5.0
