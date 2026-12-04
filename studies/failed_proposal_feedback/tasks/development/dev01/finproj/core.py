from .models import Remittance
from .conventions import transfer_fee

def send_batches(initial_cash, transfers, fx_rate, fixed_fee, min_fee, fee_bps):
    base = fees = 0.0
    for amount in transfers:
        purchase = amount * fx_rate
        base += purchase
        fees += transfer_fee(amount, fixed_fee, min_fee, fee_bps)
    return Remittance(sum(transfers), base, fees, initial_cash - base - fees)
