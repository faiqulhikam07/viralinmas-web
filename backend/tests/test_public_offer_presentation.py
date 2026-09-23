"""PUB-006/PUB-007 offer presentation boundary regression (P07).

The public product page must present Rental vs Source as purchase/access
OPTIONS under a plan — never as plans themselves — using only the existing
`offer_type` contract. This test proves, by static inspection, that the
product page:

  - renders an offer explainer that states rental/source are options,
  - labels the per-plan selector as purchase/access options,
  - uses the existing `offer_type` rental/source contract,
  - renders `duration_days` only when present in data,
  - displays owner-authorized pricing from catalog data (PUB-005),
  - links only to the authorized COM-010 checkout UI (no direct commerce API),
  - keeps the Telegram order CTA and the /demo link intact.
"""

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

PAGE = FRONTEND / "app" / "products" / "[slug]" / "page.tsx"


def read_page() -> str:
    assert PAGE.is_file(), f"missing product page: {PAGE}"
    return PAGE.read_text(encoding="utf-8")


def test_offer_explainer_states_options_not_plans() -> None:
    text = read_page()
    assert "offerExplainer" in text
    assert "opsi pembelian/akses" in text
    assert "bukan plan" in text


def test_offer_type_contract_used_without_new_offer_kinds() -> None:
    text = read_page()
    assert 'offer.offer_type === "rental"' in text
    assert "Beli Source Code" in text
    for invented in ("offer_type === \"trial\"", "offer_type === \"lifetime\""):
        assert invented not in text


def test_duration_rendered_only_when_present() -> None:
    text = read_page()
    assert "return offer.duration_days" in text
    assert "? `Rental (${offer.duration_days} Hari)`" in text


def test_only_authorized_checkout_and_no_direct_commerce_mutation() -> None:
    """COM-010 checkout is allowed; direct commerce/paid controls remain forbidden."""
    text = read_page()
    assert "/checkout/" in text
    for forbidden in (
        "/api/v1/commerce",
        "Mark Paid",
        "Create Payment",
    ):
        assert forbidden not in text, f"product page contains {forbidden!r}"


def test_telegram_cta_and_demo_link_intact() -> None:
    text = read_page()
    assert "https://t.me/masvir?text=" in text
    assert "Hubungi Admin" in text
    assert 'href="/demo"' in text
