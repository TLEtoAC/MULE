"""Small helpers for SAR drafts, kept apart from ragv3.py so they load without the LLM stack."""

QUERIES = {
    "Layering": "layering, complex or unusually large transactions, rapid movement of funds between accounts, "
                "suspicious transaction reporting",
    "Smurfing": "structuring, multiple small deposits, cash transactions just below the reporting threshold, "
                "cash transaction report",
    "LowRisk": "ongoing due diligence, transaction monitoring, customer risk categorisation",
}


def pattern(answer):
    """Turn the classifier's reply into one known label. Unclear replies fall back to LowRisk, as the router did."""
    text = str(answer).lower().replace(" ", "")
    found = [label for label in ("Layering", "Smurfing") if label.lower() in text]
    return found[0] if len(found) == 1 else "LowRisk"


def legal_query(label):
    return QUERIES[label]
