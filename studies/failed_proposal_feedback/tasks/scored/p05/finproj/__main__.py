import json
import sys
from dataclasses import asdict
from . import margin_account

def main():
    print(json.dumps(asdict(margin_account(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
