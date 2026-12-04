from dataclasses import dataclass

@dataclass(frozen=True)
class StubCoupon:
    coupon_amount: float
    stub_fraction: float
    regular_coupon: float
