"""Trace one request through the ScrapeOps proxy, then a second on the same connection (about 2 credits).

Usage, from the project root: python scripts/trace_one.py
Prints timings only. The API key is read from .env and never printed.
"""
import re
import socket
import sys
import time

import httpx

sys.path.insert(0, ".")
from ssi.settings import load_settings  # noqa: E402

HOST = "proxy.scrapeops.io"
TARGET = "https://stock.adobe.com/search?k=healthy+food&filters%5Bgentech%5D=all"

marks, info = {}, {}


def trace(event, data):
    marks[event] = time.perf_counter()
    if event == "connection.start_tls.complete":
        so = data["return_value"].get_extra_info("ssl_object")
        cert = so.getpeercert()
        flat = lambda x: {k: v for rdn in x for k, v in rdn}
        info.update(tls=so.version(), cipher=so.cipher()[0], alpn=so.selected_alpn_protocol(),
                    cn=flat(cert["subject"]).get("commonName"),
                    ca=flat(cert["issuer"]).get("organizationName"))


def ms(start, end):
    return (marks[end] - marks[start]) * 1000 if start in marks and end in marks else 0


def main():
    key = load_settings().api_key
    t = time.perf_counter()
    socket.getaddrinfo(HOST, 443)
    dns = (time.perf_counter() - t) * 1000
    with httpx.Client(timeout=150) as client:
        for i, url in enumerate([TARGET, TARGET.replace("healthy+food", "business+meeting")], 1):
            marks.clear()
            t0 = time.perf_counter()
            r = client.get(f"https://{HOST}/v1/", params={"api_key": key, "url": url, "country": "us"},
                           extensions={"trace": trace})
            total = (time.perf_counter() - t0) * 1000
            print(f"--- request {i} ---")
            if "connection.connect_tcp.complete" in marks:
                print(f"DNS    lookup {HOST:<22} {dns:8.0f} ms")
                print(f"TCP    connect :443                 "
                      f"{ms('connection.connect_tcp.started', 'connection.connect_tcp.complete'):8.0f} ms")
                print(f"TLS    handshake                    "
                      f"{ms('connection.start_tls.started', 'connection.start_tls.complete'):8.0f} ms")
                print(f"       {info['tls']}  {info['cipher']}  ALPN={info['alpn']}")
                print(f"       cert CN={info['cn']}  issuer={info['ca']}")
            else:
                print("DNS / TCP / TLS                     skipped (connection reused)")
            print(f"HTTP   {r.http_version} GET /v1/?api_key=***&url=...&country=us")
            print(f"WAIT   until first response header  "
                  f"{ms('http11.send_request_headers.started', 'http11.receive_response_headers.complete'):8.0f} ms"
                  "   <- proxy fetching the target")
            print(f"BODY   download                     "
                  f"{ms('http11.receive_response_body.started', 'http11.receive_response_body.complete'):8.0f} ms")
            print(f"       status {r.status_code}  {r.headers.get('content-type', '').split(';')[0]}  "
                  f"content-encoding={r.headers.get('content-encoding')}")
            print(f"       {r.num_bytes_downloaded:,} bytes on the wire -> {len(r.content):,} bytes of HTML")
            m = re.search(r'"search_pagination":\{"total_results":(\d+)', r.text)
            print(f'PARSE  "search_pagination":{{"total_results":{m.group(1) if m else "NOT FOUND"}')
            print(f"TOTAL  {total:,.0f} ms\n")


if __name__ == "__main__":
    main()
