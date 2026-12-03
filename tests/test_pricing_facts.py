import json
import sys

from facts import pricing
from facts.pricing import statements


def test_bulk_offer_preserves_versioned_tier_and_exact_decimal():
    lines = [
        "OfferCode,Demo",
        "Version,1",
        "Publication Date,2026-01-01",
        "SKU,RateCode,OfferTermCode,TermType,Currency,Unit,PricePerUnit,StartingRange,EndingRange,EffectiveDate",
        "sku,rate,term,OnDemand,USD,hour,0.000000001,10,Inf,2025-12-01",
        "sku,rate,term,OnDemand,EUR,hour,1,10,Inf,2025-12-01",
    ]
    (first,) = statements(lines, "Demo", "https://example.org/demo.csv", "now")
    assert first["usd"] == "0.000000001"
    assert first["region"] is None
    assert first["starting_range"] == "10"
    (later,) = statements(lines, "Demo", "https://example.org/demo.csv", "later")
    assert first["statement_id"] == later["statement_id"]
    lines[1] = "Version,2"
    (updated,) = statements(lines, "Demo", "https://example.org/demo.csv", "later")
    assert first["statement_id"] != updated["statement_id"]


def test_sample_shared_offer_once(tmp_path, monkeypatch, capsys):
    registry = tmp_path / "registry.json"
    ref = {"pricing_offer": "Demo", "pricing_source": "price"}
    registry.write_text(
        json.dumps({"services": {"a": ref, "b": ref}, "sources": {"price": {}}})
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pricing",
            "--registry",
            str(registry),
            "--all-offers",
            "--limit-per-offer",
            "1",
        ],
    )
    monkeypatch.setattr(
        pricing,
        "fetch_offer",
        lambda offer, source, limit: [{"offer": offer, "limit": limit}],
    )
    pricing.main()
    assert json.loads(capsys.readouterr().out) == {"offer": "Demo", "limit": 1}
