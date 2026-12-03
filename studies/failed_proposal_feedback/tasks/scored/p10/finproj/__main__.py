import json
import sys
from dataclasses import asdict
from . import cashflow_drawdown

def main():
    print(json.dumps(asdict(cashflow_drawdown(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
