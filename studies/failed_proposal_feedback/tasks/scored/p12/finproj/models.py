from dataclasses import dataclass

@dataclass(frozen=True)
class RepaymentAccount:
    balance: float
    charges: float
    total_cash_paid: float
    chargeable_principal: float
