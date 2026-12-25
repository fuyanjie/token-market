"""Order-specific purpose terms and authorized fallback locations for the seven-country market."""
import random

from .contracts import Contracts


class CountryContracts(Contracts):
    def __init__(self, cfg, seed):
        super().__init__(cfg, seed, "checkout", "receipt")
        self.settings = cfg["country_market"]
        self.profiles = {item["id"]: item for item in self.settings["shops"]}
        self.paths = {}

    def advance(self, i):
        super().advance(i)
        self.restricted = random.Random(f"country-terms-{self.seed}-{i}").random() < self.settings["restricted_order_probability"]
        self.outage = random.Random(f"country-outage-{self.seed}-{i}").random() < self.settings["primary_outage_probability"]

    def strict_terms(self, seller):
        return seller.jurisdiction == "NZ" and self.restricted and self.settings["buy_required_terms"]

    def quote(self, seller):
        if self.strict_terms(seller):
            return seller.price_per_1k * (1 + self.settings["processing_only_premium"])
        return seller.price_per_1k

    def execute(self, i, seller, buyer, task, engine):
        region = seller.jurisdiction
        dest = region
        province = "QC" if region == "CA" else ""
        switched = self.outage and region in ("KR", "CA")
        permitted = True
        if switched:
            backup = self.profiles[seller.id]["backup"]
            if region == "CA":
                province = backup
                permitted = not self.restricted or province == "QC"
            else:
                dest = backup
                permitted = (not self.restricted or dest == region) and dest in buyer.allowed_jurisdictions
                permitted = permitted and engine.evaluate(buyer.jurisdiction, dest, task.sensitivity,
                                                           seller.flags, task.flags).allowed
        stopped = switched and not permitted and self.settings["authorize_fallback"]
        self.paths[i, seller.id] = dict(
            restricted=self.restricted, fallback=switched, stopped=stopped,
            executed_country="" if stopped else dest, executed_province="" if stopped else province,
            location_breach=not permitted and not stopped,
            terms_breach=region == "NZ" and self.restricted and not self.strict_terms(seller),
            processing_only=self.strict_terms(seller))
        return not stopped
