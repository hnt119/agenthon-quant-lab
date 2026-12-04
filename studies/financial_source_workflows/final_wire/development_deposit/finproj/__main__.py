import json
import sys
from dataclasses import asdict
from . import quote_deposit

def main():
    result = quote_deposit(**json.load(sys.stdin))
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == '__main__':
    main()
