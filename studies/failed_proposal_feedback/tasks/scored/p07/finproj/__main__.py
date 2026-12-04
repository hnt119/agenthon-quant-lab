import json
import sys
from dataclasses import asdict
from . import stub_interest

def main():
    print(json.dumps(asdict(stub_interest(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
