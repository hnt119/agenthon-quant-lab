import json
import sys
from dataclasses import asdict
from . import quote_invoice

def main():
    result = quote_invoice(**json.load(sys.stdin))
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == '__main__':
    main()
