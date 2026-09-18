"""PUB-008 demo mode boundary regression (P06).

The public demo is frontend-only synthetic UI. This test proves, by static
inspection of the demo sources, that the demo:

  - carries an explicit DEMO/simulasi label,
  - only uses the synthetic fixture (never admin API helpers),
  - contains no mutation/payment actions and no admin session handling,
  - contains no secret/env references.

No database, no server, no auth is involved.
"""

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

DEMO_SOURCES = [
    FRONTEND / "app" / "demo" / "page.tsx",
    FRONTEND / "lib" / "demo-fixture.ts",
]

FORBIDDEN_IMPORTS = (
    "@/lib/api",
    "@/lib/commerce-orders",
    "@/lib/commerce-payments",
    "@/lib/payment-",
    "@/lib/customer",
    "@/lib/catalog-manage",
    "getMe",
    "useRouter",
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
    "process.env",
    "fetch(",
)

def read_sources() -> dict[str, str]:
    texts = {}
    for path in DEMO_SOURCES:
        assert path.is_file(), f"missing demo source: {path}"
        texts[str(path)] = path.read_text(encoding="utf-8")
    return texts


def test_demo_sources_exist_and_are_labeled() -> None:
    texts = read_sources()
    page = texts[str(DEMO_SOURCES[0])]
    assert "Demo" in page
    assert "simulasi" in page.lower() or "Simulasi" in page


def test_demo_never_imports_backend_or_admin_helpers() -> None:
    for name, text in read_sources().items():
        for forbidden in FORBIDDEN_IMPORTS:
            assert forbidden not in text, f"{name} imports {forbidden!r}"


def test_demo_has_no_mutation_payment_or_session_paths() -> None:
    for name, text in read_sources().items():
        for forbidden in FORBIDDEN_TEXTS:
            assert forbidden not in text, f"{name} contains {forbidden!r}"


def test_demo_fixture_is_synthetic_only() -> None:
    fixture = read_sources()[str(DEMO_SOURCES[1])]
    assert "DEMO_" in fixture
    assert "dummy" in fixture.lower()
