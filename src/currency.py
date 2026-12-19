"""Exchange-rate transport. Only the operator configures the service origin."""
import json
import math
import re
from urllib.parse import urlsplit

import requests

from . import config

MAX_RATE_BYTES = 128 * 1024


def fetch_rates(base: str, timeout: int = 8) -> dict[str, float]:
    endpoint = config.EXCHANGE_API_URL.rstrip("/")
    origin = urlsplit(endpoint)
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.query or origin.fragment or not re.fullmatch("[A-Z]{3}", base)):
        raise ValueError("Invalid exchange service configuration.")

    with requests.get(f"{endpoint}/{base}", timeout=timeout, stream=True,
                      allow_redirects=False) as response:
        if response.status_code != 200:
            raise RuntimeError("Exchange service unavailable.")
        body = bytearray()
        for chunk in response.iter_content(8192):
            if len(body) + len(chunk) > MAX_RATE_BYTES:
                raise ValueError("Rate data too large.")
            body.extend(chunk)
    data = json.loads(body)
    if (not isinstance(data, dict) or data.get("result") != "success"
            or data.get("base_code", base) != base):
        raise ValueError("Invalid rate response.")
    rates = data.get("rates")
    if not isinstance(rates, dict) or not rates:
        raise ValueError("Missing rates.")
    for code, rate in rates.items():
        if (not re.fullmatch("[A-Z]{3}", code) or type(rate) not in (float, int)
                or not 0 < rate < 1e290 or not math.isfinite(rate)):
            raise ValueError("Invalid rate.")
    return rates
