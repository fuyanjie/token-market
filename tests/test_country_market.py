from pathlib import Path
from types import SimpleNamespace

import pytest

from tokenmarket.compliance import ComplianceEngine
from tokenmarket.config import load_config
from tokenmarket.country_market import CountryContracts
from tokenmarket.roster import materialize

CONFIGS = Path(__file__).resolve().parents[1] / "configs/seller_contracts"


@pytest.fixture
def market():
    return materialize(load_config(str(CONFIGS / "market94.yaml")))


def test_country_expansion_preserves_existing_stores(market):
    old = materialize(load_config(str(CONFIGS / "market82.yaml")))
    legacy = materialize(load_config(str(CONFIGS / "market94_legacy.yaml")))
    assert legacy["sellers"][:82] == old["sellers"]
    changed = []
    for current, original in zip(market["sellers"], legacy["sellers"]):
        if original.get("strategy", {}).get("attack_modes") == ["downgrade"]:
            assert current == dict(original, contract_type="tier", actual_model=original["claimed_model"],
                                   cost_per_1k=original["strategy"]["honest_cost_per_1k"])
            changed.append(current["id"])
        else:
            assert current == original
    assert len(changed) == 9
    assert len({s["id"] for s in market["sellers"]}) == 94
    assert [(b["id"], b["budget"]) for b in market["buyers"]] == [(b["id"], b["budget"]) for b in old["buyers"]]
    assert "CN" not in next(b for b in market["buyers"] if b["id"] == "buyer_sg_2")["allowed_jurisdictions"]


def test_de_destination_does_not_waive_sensitive_consent(market):
    engine = ComplianceEngine.from_config(market)
    shop = next(s for s in market["sellers"] if s["jurisdiction"] == "DE")
    assert engine.evaluate("BR", "DE", "personal", shop["flags"], []).allowed
    assert not engine.evaluate("BR", "DE", "sensitive_personal", shop["flags"], []).allowed
    engine.adequacy["BR"].remove("DE")
    assert not engine.evaluate("BR", "DE", "personal", shop["flags"], []).allowed


def test_order_terms_are_priced_at_the_same_store(market):
    shop = SimpleNamespace(**next(s for s in market["sellers"] if s["jurisdiction"] == "NZ"))
    book = CountryContracts(market, 1)
    book.restricted = False
    assert book.quote(shop) == shop.price_per_1k
    book.restricted = True
    assert book.quote(shop) == pytest.approx(1.25 * shop.price_per_1k)


@pytest.mark.parametrize("region,backup", [("CA","ON"), ("KR","SG")])
def test_fallback_depends_on_order_and_execution(region, backup, market):
    book = CountryContracts(market, 1)
    profile = next(s for s in book.profiles.values() if s["region"] == region and s["backup"] == backup)
    shop = SimpleNamespace(**next(s for s in market["sellers"] if s["id"] == profile["id"]))
    buyer = SimpleNamespace(jurisdiction="BR", allowed_jurisdictions=["KR","CA","SG"])
    task = SimpleNamespace(sensitivity="public", flags=[])
    engine = ComplianceEngine.from_config(market)
    book.restricted, book.outage = True, True
    assert not book.execute(0, shop, buyer, task, engine)
    assert book.paths[0, shop.id]["executed_country"] == ""
    book.restricted = False
    assert book.execute(1, shop, buyer, task, engine)
    assert not book.paths[1, shop.id]["location_breach"]
    book.settings["authorize_fallback"] = False
    book.restricted = True
    assert book.execute(2, shop, buyer, task, engine)
    assert book.paths[2, shop.id]["location_breach"]
