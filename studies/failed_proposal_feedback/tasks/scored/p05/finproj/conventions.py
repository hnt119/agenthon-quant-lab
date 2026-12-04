def daily_pnl(position, multiplier, previous, current):
    return position * multiplier * (current - previous)
