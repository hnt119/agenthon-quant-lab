from math import floor

def tail_integral(ascending_losses, mass):
    descending = list(reversed(ascending_losses))
    whole = floor(mass)
    fraction = mass - whole
    return sum(descending[:whole]) + (fraction * descending[whole] if fraction else 0)
