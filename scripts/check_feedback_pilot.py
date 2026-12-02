"""Prepare and exercise the private feedback pilot entirely offline."""
import argparse
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'experiments/feedback-pilot-v1'
spec=spec_from_file_location('feedback_pilot',HERE/'pilot.py')
pilot=module_from_spec(spec)
spec.loader.exec_module(pilot)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,required=True,help='Owner-held private cases and references directory outside Git')
    parser.add_argument('--out',type=Path,required=True,help='New private qualification directory outside Git')
    parser.add_argument('--public-receipt',type=Path,help='Optional path for the sanitized offline receipt')
    args=parser.parse_args()
    try:
        result=pilot.qualification(args.bundle,args.out)
        if args.public_receipt:
            require_new=not args.public_receipt.exists()
            pilot.require(require_new,'Receipt exists')
            args.public_receipt.write_bytes(pilot.canonical(result))
        print(json.dumps(result,indent=2))
    except (ValueError,OSError,KeyError) as error:
        parser.exit(1,'Stopped: '+str(error)+'\n')


if __name__=='__main__': main()
