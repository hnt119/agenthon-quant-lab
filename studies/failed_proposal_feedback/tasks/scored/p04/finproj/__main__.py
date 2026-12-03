import json
import sys
from dataclasses import asdict
from . import unitize

def main():
    print(json.dumps(asdict(unitize(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
