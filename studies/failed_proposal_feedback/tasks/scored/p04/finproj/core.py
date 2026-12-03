from .models import FundUnits
from .conventions import issue_units

def unitize(initial_nav, initial_units, events):
    nav, units = initial_nav, initial_units
    initial_price = nav / units
    for event in events:
        nav *= 1 + event['pre_flow_return']
        current_price = nav / units
        units += issue_units(event['flow'], initial_price)
        nav += event['flow']
    price = nav / units
    return FundUnits(nav, units, price, price / initial_price - 1)
