from dataclasses import dataclass

@dataclass(frozen=True)
class LoanAccount:
    balance: float
    total_interest: float
    total_paid: float
