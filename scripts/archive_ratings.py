"""Invoke only the existing dated-rating archive, with a scoped HMAC secret."""
import hashlib
import hmac
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

URL = "https://mi-cartelera.xarxesnvalls.workers.dev/api/automation/archive"
PATH = "/api/automation/archive"
STATES = {"ok", "partial", "not-configured", "unauthorized", "invalid-request",
          "source-unavailable", "stale", "no-dated-ratings", "error"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def signed_headers(secret, stamp):
    message = f"{stamp}\nPOST\n{PATH}".encode()
    signature = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return {"X-Archive-Time": str(stamp), "X-Archive-Signature": signature,
            "Accept": "application/json"}

def main():
    secret = os.environ.get("RANKING_ARCHIVE_SECRET", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", secret):
        print("Ranking archive: secret missing or invalid; no request sent.")
        return 1
    request = urllib.request.Request(URL, data=b"", method="POST",
        headers=signed_headers(secret, int(time.time()*1000)))
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=90) as response:
            result = json.loads(response.read(4096))
        state = result.get("state")
        n = result.get("observations")
        if result.get("ok") is not True or state not in {"ok","partial"} or type(n) is not int or n < 1:
            print("Ranking archive: unexpected response.")
            return 1
        print(f"Ranking archive: {state}; {n} dated observations processed.")
        return 0
    except urllib.error.HTTPError as error:
        # Never print headers, response bodies, or the secret.
        print(f"Ranking archive: HTTP {error.code}; check the public automation status.")
        return 1
    except Exception:
        print("Ranking archive: request or response failed; no credentials printed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
