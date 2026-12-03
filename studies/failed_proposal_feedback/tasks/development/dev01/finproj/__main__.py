import json
import sys
from dataclasses import asdict
from . import send_batches

def main():
    print(json.dumps(asdict(send_batches(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
