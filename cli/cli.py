#!/usr/bin/env python3
"""
CLI OAuth2 Client

Demonstrates the OAuth2 Device Authorization Grant (RFC 8628) for CLI applications
running in headless environments (e.g., over SSH) where a browser is not available.
"""

import sys
import time

import requests

# OAuth2 Configuration
OAUTH_SERVER = "http://localhost:8080/default"
CLIENT_ID = "cli-app"


def request_device_code():
    """Request device and user codes from the authorization server."""
    response = requests.post(
        f"{OAUTH_SERVER}/device/authorize",
        data={
            "client_id": CLIENT_ID,
            "scope": "openid profile",
        },
    )
    response.raise_for_status()
    return response.json()


def poll_for_token(device_code, interval=5, expires_in=300):
    """Poll the token endpoint until the user completes authorization."""
    start_time = time.time()

    while True:
        if time.time() - start_time >= expires_in:
            raise Exception("Device code expired")

        response = requests.post(
            f"{OAUTH_SERVER}/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": CLIENT_ID,
                "device_code": device_code,
            },
        )

        if response.status_code == 200:
            return response.json()

        if response.status_code == 400:
            error = response.json().get("error")

            if error == "authorization_pending":
                print(".", end="", flush=True)
                time.sleep(interval)
                continue

            if error == "slow_down":
                interval += 5
                time.sleep(interval)
                continue

            if error == "access_denied":
                raise Exception("Authorization denied by user")

            if error == "expired_token":
                raise Exception("Device code expired")

            raise Exception(f"Authorization failed: {error}")

        response.raise_for_status()


def get_user_info(access_token):
    """Fetch user information using the access token."""
    response = requests.get(
        f"{OAUTH_SERVER}/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    response.raise_for_status()
    return response.json()


def main():
    print("CLI OAuth2 Demo (Device Flow)")
    print("=" * 40)

    # Request device code
    print("\n1. Requesting device code...")
    try:
        device_response = request_device_code()
    except requests.exceptions.RequestException as e:
        print(f"\n   Error: {e}")
        sys.exit(1)

    device_code = device_response["device_code"]
    user_code = device_response["user_code"]
    verification_uri = device_response["verification_uri"]
    expires_in = device_response.get("expires_in", 300)
    interval = device_response.get("interval", 5)

    # Display instructions (user opens URL on any device)
    print(f"\n2. Open this URL in any browser:")
    print(f"   {verification_uri}")
    print(f"   Enter code: {user_code}")
    print(f"   (Expires in {expires_in} seconds)")

    # Poll for token
    print("\n3. Waiting for authorization", end="", flush=True)
    try:
        token_response = poll_for_token(device_code, interval, expires_in)
    except Exception as e:
        print(f"\n   Error: {e}")
        sys.exit(1)

    print()
    access_token = token_response["access_token"]
    print(f"   Received access token: {access_token[:20]}...")

    # Fetch user info
    print("\n4. Fetching user info with access token...")
    user_info = get_user_info(access_token)

    print("\n" + "=" * 40)
    print("Authentication successful!")
    print("=" * 40)
    print("\nUser Info:")
    for key, value in user_info.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
