from .models import MarginAccount
from .conventions import daily_pnl

def margin_account(initial_cash, initial_position, multiplier, initial_settlement, days):
    cash, position, previous = initial_cash, initial_position, initial_settlement
    total = fees = 0.0
    for day in days:
        pnl = daily_pnl(day['new_position'], multiplier, previous, day['settlement'])
        total += pnl
        fees += day['trade_fee']
        cash += pnl - day['trade_fee']
        position, previous = day['new_position'], day['settlement']
    return MarginAccount(cash, total, fees, position)
