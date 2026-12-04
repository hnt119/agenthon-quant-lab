import json
import sys
from dataclasses import asdict
from . import mark_nav

def main():
    print(json.dumps(asdict(mark_nav(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
