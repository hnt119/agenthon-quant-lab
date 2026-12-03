import json
import sys
from dataclasses import asdict
from . import weighted_tail

def main():
    print(json.dumps(asdict(weighted_tail(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
