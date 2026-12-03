import json
import sys
from finproj import closing_cash
print(json.dumps({"closing_cash": closing_cash(**json.load(sys.stdin))}))
