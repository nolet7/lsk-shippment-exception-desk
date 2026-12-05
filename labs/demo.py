import json

from src.app import evidence, priority, reconcile, shipment

for case_id in ["S-1042", "S-1043", "S-1044"]:
    source = shipment(case_id)
    print(json.dumps([reconcile(source), priority(source), evidence(source, "carrier rate and invoice")], indent=2))
