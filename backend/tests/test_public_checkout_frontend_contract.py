from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_product_routes_to_server_backed_checkout() -> None:
    product = read("frontend/app/products/[slug]/page.tsx")
    assert "/checkout/" in product
    assert "selected.offer.slug" in product
    assert "selected.offer.price !== null" in product


def test_checkout_has_loading_error_login_and_no_client_price_payload() -> None:
    page = read("frontend/app/checkout/[productSlug]/page.tsx")
    client = read("frontend/lib/public-checkout.ts")
    assert "Memuat ringkasan checkout" in page
    assert 'role="alert"' in page
    assert "CheckoutTelegramLogin" in page
    assert "product_slug" in client and "offer_slug" in client and "request_id" in client
    assert "unit_amount" not in client.split("createPublicCheckout", 1)[1]
    assert "price:" not in client.split("createPublicCheckout", 1)[1]


def test_return_and_status_never_infer_paid_from_browser() -> None:
    return_page = read("frontend/app/checkout/return/page.tsx")
    status_page = read("frontend/app/checkout/status/[orderReference]/page.tsx")
    assert "getPublicCheckout" in status_page
    assert 'payment_status === "PAID" && checkout.order_status === "PAID"' in status_page
    assert "Redirect provider bukan bukti pembayaran" in return_page
    assert "payment_status =" not in return_page


def test_public_storefront_keeps_checkout_public_and_private_routes_blocked() -> None:
    config = read("frontend/next.config.ts")
    assert 'source: "/admin"' in config
    assert 'source: "/app"' in config
    assert 'source: "/checkout"' not in config

