def copy_lots(lots):
    return [dict(quantity=l['quantity'], unit_cost=l['unit_cost']) for l in lots]
