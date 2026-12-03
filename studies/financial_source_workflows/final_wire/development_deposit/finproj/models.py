from dataclasses import dataclass

@dataclass(frozen=True)
class DepositQuote:
    gross_interest: float
    withholding_tax: float
    net_interest: float
    maturity_cash: float
