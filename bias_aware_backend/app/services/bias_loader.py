# services/bias_loader.py

import json
import os

def load_bias_data():
    bias_path = os.path.join("data", "bias_affiliations.json")
    with open(bias_path, "r", encoding="utf-8") as f:
        return json.load(f)

def get_bias_for_source(source_name):
    bias_data = load_bias_data()
    return bias_data.get(source_name.lower(), {"bias": "unknown"})
