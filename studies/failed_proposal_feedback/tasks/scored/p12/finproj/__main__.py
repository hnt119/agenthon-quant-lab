import json
import sys
from dataclasses import asdict
from . import repayment_charges

def main():
    print(json.dumps(asdict(repayment_charges(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
