import json
import sys
from dataclasses import asdict
from . import refund_orders

def main():
    print(json.dumps(asdict(refund_orders(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
