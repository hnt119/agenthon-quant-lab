from dataclasses import dataclass

@dataclass(frozen=True)
class LoanPosition:
    monthly_payment: float
    remaining_balance: float
    interest_paid: float
