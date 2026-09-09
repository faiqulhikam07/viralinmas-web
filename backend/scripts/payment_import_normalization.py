from collections import defaultdict
from typing import Any


def _key(value: Any) -> str | None:
    if value is None:
        return None

    raw = str(value).strip()

    return raw or None


def _clean_username(value: Any) -> str | None:
    if value is None:
        return None

    raw = str(value).strip()

    return raw or None


def normalize_payment_import(
    imported_data: dict[str, list[dict]],
) -> dict[str, int]:
    users = imported_data["users"]
    packages = imported_data["vip_packages"]
    member_links = imported_data["member_links"]
    entitlements = imported_data["vip_entitlements"]

    package_ids_by_group: dict[str, list[int]] = defaultdict(list)

    for package in packages:
        group_key = _key(package.get("group_id"))

        if group_key is None:
            continue

        package_ids_by_group[group_key].append(
            int(package["id"])
        )

    normalized_links = 0
    unmatched_links = 0
    ambiguous_links = 0

    for link in member_links:
        if link.get("package_id") is not None:
            continue

        chat_key = _key(link.get("chat_id"))

        if chat_key is None:
            unmatched_links += 1
            continue

        matches = package_ids_by_group.get(
            chat_key,
            [],
        )

        if len(matches) == 1:
            link["package_id"] = matches[0]
            normalized_links += 1
            continue

        if not matches:
            unmatched_links += 1
            continue

        ambiguous_links += 1

    if ambiguous_links:
        raise ValueError(
            "STOP: ditemukan member_links dengan "
            "chat_id yang cocok ke lebih dari satu package."
        )

    existing_user_ids = {
        int(user["user_id"])
        for user in users
        if user.get("user_id") is not None
    }

    links_by_user: dict[int, list[dict]] = defaultdict(list)

    for link in member_links:
        user_id = link.get("user_id")

        if user_id is None:
            continue

        links_by_user[int(user_id)].append(link)

    orphan_entitlements = [
        entitlement
        for entitlement in entitlements
        if entitlement.get("user_id") is not None
        and int(entitlement["user_id"])
        not in existing_user_ids
    ]

    orphan_user_ids = {
        int(entitlement["user_id"])
        for entitlement in orphan_entitlements
    }

    for entitlement in orphan_entitlements:
        user_id = int(entitlement["user_id"])
        package_id = entitlement.get("package_id")

        matches = [
            link
            for link in links_by_user.get(user_id, [])
            if link.get("status") == "Aktif"
            and link.get("package_id") == package_id
        ]

        if len(matches) != 1:
            raise ValueError(
                "STOP: orphan entitlement tidak punya "
                "tepat satu member_link aktif yang cocok. "
                f"user_id={user_id} "
                f"package_id={package_id} "
                f"matches={len(matches)}"
            )

    recovered_users = 0
    recovered_username_exact = 0
    recovered_username_ambiguous = 0

    for user_id in sorted(orphan_user_ids):
        user_links = links_by_user.get(
            user_id,
            [],
        )

        usernames = {
            username
            for username in (
                _clean_username(
                    link.get("username")
                )
                for link in user_links
            )
            if username is not None
        }

        username = None

        if len(usernames) == 1:
            username = next(iter(usernames))
            recovered_username_exact += 1
        elif len(usernames) > 1:
            recovered_username_ambiguous += 1

        users.append(
            {
                "user_id": user_id,
                "first_name": None,
                "username": username,
                "join_date": None,
                "last_active": None,
            }
        )

        existing_user_ids.add(user_id)
        recovered_users += 1

    unresolved_entitlements = sum(
        1
        for entitlement in entitlements
        if entitlement.get("user_id") is not None
        and int(entitlement["user_id"])
        not in existing_user_ids
    )

    if unresolved_entitlements:
        raise ValueError(
            "STOP: masih ada entitlement tanpa users row "
            "setelah normalization."
        )

    return {
        "member_links_total": len(member_links),
        "member_links_normalized": normalized_links,
        "member_links_legacy_unmatched": unmatched_links,
        "member_links_ambiguous": ambiguous_links,
        "source_users": len(users) - recovered_users,
        "recovered_users": recovered_users,
        "users_ready": len(users),
        "orphan_entitlements_before": len(
            orphan_entitlements
        ),
        "unresolved_entitlements_after": (
            unresolved_entitlements
        ),
        "recovered_username_exact": (
            recovered_username_exact
        ),
        "recovered_username_ambiguous": (
            recovered_username_ambiguous
        ),
    }
