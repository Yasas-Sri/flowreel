import requests

import orders


def create(payload):
    orders.create_order(payload)
    requests.post("https://fraud.internal/score", json=payload)
