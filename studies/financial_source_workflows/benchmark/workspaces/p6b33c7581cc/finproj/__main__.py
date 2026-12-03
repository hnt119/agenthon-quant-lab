import json
import sys
from dataclasses import asdict
from . import mark_forward

def main():
    payload = json.load(sys.stdin)
    result = mark_forward(**payload)
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == "__main__":
    main()
