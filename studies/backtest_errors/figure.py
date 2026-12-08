"""Deterministic standalone SVG; presentation only, with no result calculation."""

from html import escape
import math

_CASES = (
    ("clean", "Clean reference"),
    ("future_close", "Future closing signal"),
    ("sale_fee_omitted", "Sale fee omitted"),
    ("cash_restart", "Cash restart each year"),
)


def render_figure(rows):
    """Render the four supplied contrasts on two independent signed axes.

    Coordinates use a symmetric linear domain per metric, including every finite
    supplied value. Labels round for readability; row titles retain exact values;
    tiny bars are never enlarged. Ties follow the registered metric tolerances.
    Missing or nonfinite values have no bar and are explicitly undefined.
    """
    records = {row["case_id"]: row for row in rows}
    if len(records) != 4 or set(records) != {key for key, _ in _CASES} or len(rows) != 4:
        raise ValueError("Expected exactly one row for each of the four registered cases")

    def finite(value):
        return value is not None and math.isfinite(value)

    def number(value):
        return ("+" if value > 0 else "") + str(value)

    def displayed(value, field):
        if field == "delta_sharpe":
            return f"{value:+.4f}" if abs(value) >= 0.00005 or value == 0 else f"{value:+.4g}"
        # Preserve small nonzero differences rather than displaying a false zero.
        if value != 0 and abs(value) < 0.5:
            return ("+" if value > 0 else "−") + "$" + f"{abs(value):.4g}"
        return ("+" if value > 0 else "−" if value < 0 else "") + "$" + f"{abs(value):,.0f}"

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 880" width="1100" height="880" role="img" aria-labelledby="figure-title figure-description">',
        '<title id="figure-title">Backtest errors: momentum minus passive BTC/cash</title>',
        '<desc id="figure-description">Evaluation: 2020–2024; development: 2017–2019. Two separate linear, symmetric axes show net Sharpe difference and terminal wealth difference in US dollars. Positive favours momentum; negative favours passive. Displayed values are rounded to four decimals for Sharpe and the nearest dollar for wealth, with extra precision for near-zero differences. Exact values are in each row title. Differences may be too small to see at the panel scale. A hollow circle marks a protocol tie; undefined values have no mark. Each panel has its own scale. Authored faults affect momentum only; the passive comparator is unchanged. No inferential intervals.</desc>',
        '<rect width="1100" height="880" fill="#fffdf8"/>',
        '<g font-family="system-ui, sans-serif" fill="#25291f">',
        '<text x="30" y="40" font-size="25" font-weight="700">When backtest errors change the comparison</text>',
        '<text x="30" y="70" font-size="17">2020–2024 evaluation · 2017–2019 development · starting capital $10,000</text>',
        '<text x="30" y="98" font-size="17">Baseline costs per fill: 20 bp fee + 4 bp adverse slippage; authored faults affect momentum only.</text>',
        '<text x="30" y="126" font-size="16">Negative: passive ahead ← 0 → Positive: momentum ahead. Each panel uses its own linear scale.</text>',
    ]
    for panel, (field, heading, unit, epsilon) in enumerate((
        ("delta_sharpe", "A · Net Sharpe difference", "Sharpe; 4 decimals", 1e-10),
        ("delta_wealth_usd", "B · Terminal wealth difference", "USD; nearest dollar", 1e-6),
    )):
        top = 175 + panel * 290
        values = [records[key][field] for key, _ in _CASES]
        extent = max((abs(value) for value in values if finite(value)), default=0)
        # An all-zero/undefined panel has no arbitrary numeric scale.
        parts.append(f'<text x="30" y="{top}" font-size="22" font-weight="700">{heading} ({unit})</text>')
        parts.append(f'<text x="830" y="{top}" font-size="15">Rounded value / rank</text>')
        center, half = 510, 260
        parts.append(f'<path d="M {center} {top+18} V {top+206}" stroke="#55594e" stroke-width="1.5"/>')
        for index, ((key, label), value) in enumerate(zip(_CASES, values)):
            y = top + 43 + index * 43
            parts.append(f'<text x="30" y="{y+5}" font-size="17">{label}</text>')
            parts.append(f'<path d="M 250 {y} H 770" stroke="#dddcd4"/>')
            if not finite(value):
                printed = 'Undefined — no rank'
            else:
                tie = abs(value) <= epsilon
                rank = 'tie' if tie else ('momentum' if value > 0 else 'passive')
                printed = f'{displayed(value, field)} · {rank}'
                endpoint = center + (value / extent * half if extent else 0)
                if value != 0:
                    parts.append(f'<rect x="{min(center, endpoint):.6f}" y="{y-8}" width="{abs(endpoint-center):.6f}" height="16" fill="#526344"/>')
                if tie:
                    parts.append(f'<circle cx="{endpoint:.6f}" cy="{y}" r="5" fill="#fffdf8" stroke="#25291f" stroke-width="2"/>')
                else:
                    parts.append(f'<path d="M {endpoint:.6f} {y-10} V {y+10}" stroke="#25291f" stroke-width="2"/>')
            exact = f"{label}: {field} = {number(value) if finite(value) else str(value)}; {printed}"
            parts.append(f'<text x="830" y="{y+5}" font-size="15"><title>{escape(exact)}</title>{escape(printed)}</text>')
        axis_y = top + 221
        if extent:
            for x, value in ((250, -extent), (510, 0), (770, extent)):
                parts.append(f'<text x="{x}" y="{axis_y}" text-anchor="middle" font-size="14">{escape(displayed(value, field))}</text>')
        else:
            parts.append(f'<text x="510" y="{axis_y}" text-anchor="middle" font-size="14">0 · no nonzero finite values to scale</text>')
    parts.extend([
        '<text x="30" y="749" font-size="16">Bars retain true proportions; small differences may be invisible. Labels are rounded; exact supplied values are in row titles and the canonical CSV.</text>',
        '<text x="30" y="777" font-size="16">Hollow circle: tie (|Sharpe difference| ≤ 1e−10; |wealth difference| ≤ $1e−6). Undefined: no bar or rank.</text>',
        '<text x="30" y="805" font-size="16">Deterministic authored faults on previously examined history; no new-market or model observations.</text>',
        '<a href="https://creativecommons.org/licenses/by-sa/4.0/"><text x="30" y="838" font-size="14" text-decoration="underline">CC BY-SA 4.0 · Derived from Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706;</text></a>',
        '<text x="30" y="861" font-size="14">normalized by ff137. See DATA-NOTICES.md for source attribution and adaptations.</text>',
        '</g></svg>',
    ])
    return '\n'.join(parts) + '\n'
