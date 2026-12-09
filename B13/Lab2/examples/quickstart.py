"""Chạy sau khi pip install SDK và khởi động API Lab1 ở cổng 5013."""

import os

from uetshop_sdk import APIError, UetShopClient


def main():
    try:
        with UetShopClient(
            api_key=os.environ.get("UETSHOP_API_KEY", "sk_test_demo"),
            base=os.environ.get("UETSHOP_BASE_URL", "http://127.0.0.1:5013"),
        ) as client:
            print("Pricing:", client.pricing())
            print("Free trong quota:", client.usage("c1"))
            print("Free vượt quota:", client.usage("c2"))
            print("Pro vượt quota:", client.usage("c3", tier="pro"))
            print("Enterprise:", client.usage("c3", tier="ent"))
            try:
                client.usage("c1", tier="invalid")
            except APIError as exc:
                print("Tier sai:", exc.status, exc.code, exc.message)
    except APIError as exc:
        print("Gọi API thất bại:", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
