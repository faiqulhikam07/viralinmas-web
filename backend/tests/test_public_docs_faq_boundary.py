"""PUB-009/PUB-010 docs + FAQ boundary regression (P08).

The public /docs and /faq pages are frontend-only static content for
prospective customers. This test proves, by static inspection, that they:

  - exist as public routes and are linked from PublicShell + product page,
  - explain the Product → Plan → Capability → Offer hierarchy,
  - keep Rental/Source as offers (never plans),
  - mark the demo as simulation/dummy,
  - expose no admin/internal endpoints, secrets, or env references,
  - invent no pricing, licensing, SLA, refund, privacy, or legal claims,
  - leave the existing /demo page and Telegram order CTA intact.
"""

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

DOCS_PAGE = FRONTEND / "app" / "docs" / "page.tsx"
FAQ_PAGE = FRONTEND / "app" / "faq" / "page.tsx"
PUBLIC_SHELL = FRONTEND / "components" / "public-shell.tsx"
PRODUCT_PAGE = FRONTEND / "app" / "products" / "[slug]" / "page.tsx"
DEMO_PAGE = FRONTEND / "app" / "demo" / "page.tsx"

PAGES = (DOCS_PAGE, FAQ_PAGE)

FORBIDDEN_IMPORTS = (
    "@/lib/api",
    "@/lib/commerce-orders",
    "@/lib/commerce-payments",
    "@/lib/payment-",
    "@/lib/customer",
    "@/lib/catalog-manage",
    "@/lib/demo-fixture",
    "getMe",
    "useRouter",
    "process.env",
    "fetch(",
)

FORBIDDEN_TEXTS = (
    "Mark Paid",
    "Retry Payment",
    "Cancel Payment",
    "Create Payment",
    "viralinmas_session",
    "get_current_admin",
    "Authorization",
    "NEXT_PUBLIC_API_BASE_URL",
    "/api/v1/admin",
    "/api/v1/auth",
    "/api/v1/commerce",
    "admin_users",
    "pg_dump",
    "runbook",
    "SECRET_KEY",
    "DATABASE_URL",
)

FORBIDDEN_CLAIMS = (
    "refund",
    "garansi",
    "warranty",
    "SLA",
    "uptime",
    "GoPay",
    "Midtrans",
    "privacy policy",
    "kebijakan privasi",
    "syarat dan ketentuan",
    "terms of service",
)


def read_pages() -> dict[str, str]:
    texts = {}
    for path in PAGES:
        assert path.is_file(), f"missing public page: {path}"
        texts[str(path)] = path.read_text(encoding="utf-8")
    return texts


def test_docs_and_faq_pages_exist_and_are_public() -> None:
    texts = read_pages()
    assert "PublicShell" in texts[str(DOCS_PAGE)]
    assert "PublicShell" in texts[str(FAQ_PAGE)]
    for text in texts.values():
        assert "getMe" not in text
        assert "require_admin" not in text


def test_public_shell_links_docs_and_faq() -> None:
    shell = PUBLIC_SHELL.read_text(encoding="utf-8")
    assert 'href: "/docs"' in shell
    assert 'href: "/faq"' in shell
    assert 'href="/docs"' in shell
    assert 'href="/faq"' in shell


def test_docs_explains_catalog_hierarchy() -> None:
    docs = read_pages()[str(DOCS_PAGE)]
    for token in ("Product", "Plan", "Capability", "Offer"):
        assert token in docs
    assert "Offer bukan plan" in docs


def test_rental_source_stay_offers_not_plans() -> None:
    for text in read_pages().values():
        assert "adalah <strong>opsi" in text or "opsi pembelian/akses" in text
    faq = read_pages()[str(FAQ_PAGE)]
    assert "Offer bukan plan baru" in faq


def test_demo_marked_as_simulation() -> None:
    docs = read_pages()[str(DOCS_PAGE)]
    faq = read_pages()[str(FAQ_PAGE)]
    assert "simulasi/dummy" in docs
    assert "data simulasi/dummy" in faq
    assert 'href="/demo"' in docs


def test_no_admin_internal_or_secret_exposure() -> None:
    for name, text in read_pages().items():
        for forbidden in FORBIDDEN_IMPORTS + FORBIDDEN_TEXTS:
            assert forbidden not in text, f"{name} contains {forbidden!r}"


def test_no_invented_policy_or_payment_claims() -> None:
    for name, text in read_pages().items():
        lowered = text.lower()
        for forbidden in FORBIDDEN_CLAIMS:
            assert forbidden.lower() not in lowered, (
                f"{name} contains {forbidden!r}"
            )


def test_existing_demo_and_telegram_cta_intact() -> None:
    assert DEMO_PAGE.is_file()
    product = PRODUCT_PAGE.read_text(encoding="utf-8")
    assert "https://t.me/masvir?text=" in product
    assert 'href="/demo"' in product
    assert 'href="/faq"' in product
