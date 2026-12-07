"""Optional cross-platform request demo. Start the API first."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

customer = json.loads(Path(__file__).with_name("customer.json").read_text())
request = Request("http://127.0.0.1:8000/predict",
                  data=json.dumps(customer).encode(), headers={"Content-Type": "application/json"})
with urlopen(request, timeout=30) as response:
    print(json.dumps(json.load(response), indent=2))