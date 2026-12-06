"""Independent source-basis checks for Lundberg et al. Figures 2/3 and SI Tables S1/S2."""
import json
from pathlib import Path

from scripts.sprint4_benchmark import OUT, SCALES, independent_npv


def solve_price(quantity, capital, expense):
    low, high = 0., 10.
    for _ in range(90):
        price = (low + high) / 2
        if independent_npv(price, quantity, capital, expense, .05 * capital) < 0:
            low = price
        else:
            high = price
    return high


def reconcile():
    mw_feed = 7*12.011 + 8*1.008 + 15.999
    mw_product = 7*12.011 + 12*1.008 + 2*15.999
    yield_molar = 9.945 / 11.600
    purity = 9.945 / (9.945 + .001 + .008 + .001)
    result = []
    for feed, _, _, capital, _, expense, published in SCALES:
        annual = feed * 1000
        bases = {
            "S1 product stream; scaled from base": 9.945 * mw_product * 8000 * feed / 10000,
            "Exactly nominal feed; S1 molar yield": annual / mw_feed * yield_molar * mw_product,
            "Diagnostic only: molar yield treated as mass yield": annual * yield_molar,
            "Diagnostic only: Figure 3 cresol allocation scaled": annual / 1.166,
        }
        for basis, quantity in bases.items():
            price = solve_price(quantity, capital*1e6, expense*1e6)
            result.append(dict(feed_tpy=feed,basis=basis,product_kg=quantity,msp=price,
                               published=published,deviation_pct=100*(price/published-1)))
    return dict(cresol_mw=mw_feed,mcl_mw=mw_product,stream_yield_molar=yield_molar,
                product_mole_fraction=purity,rows=result)


if __name__ == "__main__":
    output = reconcile()
    (OUT/"production-basis.json").write_text(json.dumps(output,indent=2),encoding="utf8")
    for row in output["rows"]:
        print(row["feed_tpy"], row["basis"], round(row["product_kg"]), round(row["msp"],4))
