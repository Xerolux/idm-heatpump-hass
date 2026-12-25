"""Interactive, one-shot HTTPS client for the experimental IDM bridge limit."""

import argparse
import getpass
import http.client
import json
import re
import ssl
import sys
import warnings
from urllib.parse import urlsplit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Direct HTTPS origin of Home Assistant")
    parser.add_argument("entry_id")
    parser.add_argument("command", help="status, release, or the preconfigured watts")
    parser.add_argument("--ca-file", help="Trusted private CA certificate file")
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username is not None
        or origin.path not in ("", "/")
        or origin.query
        or origin.fragment
        or not re.fullmatch(r"[a-zA-Z0-9_-]+", args.entry_id)
    ):
        parser.error("Provide a direct HTTPS origin and a single entry ID.")
    if args.command not in ("status", "release") and not re.fullmatch("[1-9][0-9]{3,4}", args.command):
        parser.error("Expected status, release or the configured integer watt limit.")
    path = f"/api/idm_heatpump/bridge/v1/{args.entry_id}/limit"
    context = ssl.create_default_context(cafile=args.ca_file)
    conn = http.client.HTTPSConnection(origin.hostname, origin.port or 443, timeout=10, context=context)
    try:
        conn.connect()
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("Control key (hidden): ")
        if not re.fullmatch("[a-zA-Z0-9_-]{43}", key):
            sys.exit("Invalid control key format.")
        headers = {"X-IDM-Control-Key": key}
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            sys.exit(f"Challenge failed (HTTP {response.status}). No write attempted.")
        data = json.loads(response.read(4096))
        watts = data["limit_w"]
        nonce = data["nonce"]
        if type(watts) is not int or not 1000 <= watts <= 20000 or not re.fullmatch("[a-zA-Z0-9_-]{43}", nonce):
            sys.exit("Invalid challenge.")
        if args.command == "status":
            owned = data.get("owned_limit_w")
            if owned is not None and (type(owned) is not int or not data.get("min_limit_w", watts) <= owned <= watts):
                sys.exit("Unexpected bridge limit. Check register 4108 locally.")
            print(f"Allowed ceiling {watts} W. No write requested.")
            if data.get("release_pending"):
                print("Release pending. Check register 4108 locally.")
            elif owned is not None:
                print(f"Active bridge lease {owned} W. This is not a meter reading.")
            else:
                print("No active bridge lease reported.")
            return
        if args.command not in ("release", str(watts)):
            sys.exit("This watt value is not enabled. No write attempted.")
        headers.update({"X-IDM-Nonce": nonce, "X-IDM-Limit-W": args.command})
        conn.request("POST", path, body=b"", headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            sys.exit(f"Request failed (HTTP {response.status}). Check register 4108 locally.")
        print("Request accepted. Check actual consumption independently.")
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, getpass.GetPassWarning, EOFError):
        sys.exit("No confirmed result. Check the connection and register 4108 locally.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
