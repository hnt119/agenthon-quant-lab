import json
import sys
from dataclasses import asdict
from . import amortize

def main():
    payload = json.load(sys.stdin)
    print(json.dumps(asdict(amortize(**payload)), allow_nan=False, sort_keys=True))

if __name__ == '__main__':
    main()
