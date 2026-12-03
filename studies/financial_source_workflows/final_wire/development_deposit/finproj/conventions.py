from datetime import date

def actual_days(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days
