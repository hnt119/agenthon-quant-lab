import json
import sys
from dataclasses import asdict
from . import bond_settlement

def main():
    print(json.dumps(asdict(bond_settlement(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
