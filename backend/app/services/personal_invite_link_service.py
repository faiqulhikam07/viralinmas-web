from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PersonalInviteLink

from app.schemas.personal_invite_link import (
    PersonalInviteLinkData,
    PersonalInviteLinkLookupData,
)


def serialize_personal_invite_link(
    link: PersonalInviteLink,
) -> PersonalInviteLinkData:
    return PersonalInviteLinkData(
        id=link.id,

        user_id=link.user_id,

        package_id=link.package_id,

        chat_id=link.chat_id,

        invite_link=link.invite_link,

        telegram_name=(
            link.telegram_name
        ),

        creates_join_request=(
            link.creates_join_request
        ),

        is_retired=(
            link.is_retired
        ),

        retired_reason=(
            link.retired_reason
        ),

        retired_at=(
            link.retired_at
        ),

        last_used_at=(
            link.last_used_at
        ),

        created_by=(
            link.created_by
        ),

        source=link.source,

        created_at=(
            link.created_at
        ),

        updated_at=(
            link.updated_at
        ),
    )


def get_personal_link_by_user_package(
    db: Session,
    *,
    user_id: int,
    package_id: int,
) -> PersonalInviteLink | None:
    return db.scalar(
        select(
            PersonalInviteLink
        )
        .where(
            PersonalInviteLink.user_id
            == user_id,

            PersonalInviteLink.package_id
            == package_id,
        )
        .limit(1)
    )


def lookup_personal_link(
    db: Session,
    *,
    user_id: int,
    package_id: int,
) -> PersonalInviteLinkLookupData:
    link = (
        get_personal_link_by_user_package(
            db,
            user_id=user_id,
            package_id=package_id,
        )
    )

    if link is None:
        return PersonalInviteLinkLookupData(
            found=False,

            user_id=user_id,

            package_id=package_id,

            link=None,
        )

    return PersonalInviteLinkLookupData(
        found=True,

        user_id=user_id,

        package_id=package_id,

        link=(
            serialize_personal_invite_link(
                link
            )
        ),
    )


def get_personal_link_by_invite_link(
    db: Session,
    *,
    invite_link: str,
) -> PersonalInviteLink | None:
    clean_link = (
        invite_link.strip()
    )

    if not clean_link:
        return None

    return db.scalar(
        select(
            PersonalInviteLink
        )
        .where(
            PersonalInviteLink.invite_link
            == clean_link
        )
        .limit(1)
    )


def get_personal_links_for_user(
    db: Session,
    *,
    user_id: int,
    include_retired: bool = False,
) -> list[PersonalInviteLink]:
    query = (
        select(
            PersonalInviteLink
        )
        .where(
            PersonalInviteLink.user_id
            == user_id
        )
    )

    if not include_retired:
        query = query.where(
            PersonalInviteLink.is_retired
            .is_(False)
        )

    query = query.order_by(
        PersonalInviteLink.package_id.asc()
    )

    return list(
        db.scalars(
            query
        ).all()
    )