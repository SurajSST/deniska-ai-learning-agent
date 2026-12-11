"""Network identity helpers.

Only trust the socket peer address here. Forwarded headers are attacker-controlled
unless a separately configured trusted-proxy layer has validated them.
"""
from fastapi import Request


def client_ip_for_rate_limit(request: Request) -> str:
    client = request.client
    return client.host if client and client.host else "unknown"
