def monthly_rate(annual_rate):
    return annual_rate / 12

def level_payment(principal, rate, months):
    if rate == 0:
        return principal / months
    return principal * rate / (1 - (1 + rate) ** (-months))
