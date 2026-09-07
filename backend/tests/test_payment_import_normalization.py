import pytest

from scripts.payment_import_normalization import (
    normalize_payment_import,
)


def base_data():
    return {
        "users": [
            {
                "user_id": 100,
                "first_name": "Existing",
                "username": "existing",
                "join_date": None,
                "last_active": None,
            }
        ],
        "vip_packages": [
            {
                "id": 1,
                "group_id": -100111,
            },
            {
                "id": 2,
                "group_id": -100222,
            },
        ],
        "transactions": [],
        "transaction_items": [],
        "member_links": [],
        "manual_claims": [],
        "vip_entitlements": [],
    }


def test_normalizes_link_and_recovers_user():
    data = base_data()

    data["member_links"].append(
        {
            "id": 1,
            "user_id": 200,
            "username": "legacyuser",
            "chat_id": -100111,
            "group_name": "VIP PREMIUM",
            "status": "Aktif",
            "package_id": None,
        }
    )

    data["vip_entitlements"].append(
        {
            "id": 10,
            "user_id": 200,
            "package_id": 1,
            "status": "active",
        }
    )

    summary = normalize_payment_import(data)

    assert data["member_links"][0]["package_id"] == 1
    assert summary["member_links_normalized"] == 1
    assert summary["recovered_users"] == 1
    assert summary["orphan_entitlements_before"] == 1
    assert summary["unresolved_entitlements_after"] == 0

    recovered = [
        user
        for user in data["users"]
        if user["user_id"] == 200
    ]

    assert len(recovered) == 1
    assert recovered[0]["username"] == "legacyuser"


def test_unmatched_link_stays_null():
    data = base_data()

    data["member_links"].append(
        {
            "id": 1,
            "user_id": 100,
            "username": "existing",
            "chat_id": -999999,
            "group_name": "VIP PREMIUM",
            "status": "Aktif",
            "package_id": None,
        }
    )

    summary = normalize_payment_import(data)

    assert data["member_links"][0]["package_id"] is None
    assert summary["member_links_normalized"] == 0
    assert summary["member_links_legacy_unmatched"] == 1


def test_orphan_entitlement_requires_exact_match():
    data = base_data()

    data["member_links"].append(
        {
            "id": 1,
            "user_id": 200,
            "username": "legacy",
            "chat_id": -999999,
            "group_name": "OLD GROUP",
            "status": "Aktif",
            "package_id": None,
        }
    )

    data["vip_entitlements"].append(
        {
            "id": 10,
            "user_id": 200,
            "package_id": 1,
            "status": "active",
        }
    )

    with pytest.raises(
        ValueError,
        match="tepat satu member_link",
    ):
        normalize_payment_import(data)


def test_two_entitlements_recover_one_user():
    data = base_data()

    data["member_links"].extend(
        [
            {
                "id": 1,
                "user_id": 200,
                "username": "legacy",
                "chat_id": -100111,
                "group_name": "VIP PREMIUM",
                "status": "Aktif",
                "package_id": None,
            },
            {
                "id": 2,
                "user_id": 200,
                "username": "legacy",
                "chat_id": -100222,
                "group_name": "VIP HIJAB",
                "status": "Aktif",
                "package_id": None,
            },
        ]
    )

    data["vip_entitlements"].extend(
        [
            {
                "id": 10,
                "user_id": 200,
                "package_id": 1,
                "status": "active",
            },
            {
                "id": 11,
                "user_id": 200,
                "package_id": 2,
                "status": "active",
            },
        ]
    )

    summary = normalize_payment_import(data)

    assert summary["recovered_users"] == 1

    recovered = [
        user
        for user in data["users"]
        if user["user_id"] == 200
    ]

    assert len(recovered) == 1
