from math import exp, log, sqrt
from .models import OptionPrices
from .conventions import normal_cdf

def price_option(spot, strike, years, rate, dividend_yield, volatility):
    scale = volatility * sqrt(years)
    d1 = (log(spot / strike) + (rate - dividend_yield + volatility**2 / 2) * years) / scale
    d2 = d1 - scale
    underlying_pv = spot * exp(-dividend_yield * years)
    strike_pv = strike * exp(-rate * years)
    call = underlying_pv * normal_cdf(d1) - strike_pv * normal_cdf(d2)
    put = call - underlying_pv + strike_pv
    return OptionPrices(call, put)
