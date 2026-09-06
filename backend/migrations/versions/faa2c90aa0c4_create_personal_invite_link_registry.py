"""create personal invite link registry

Revision ID: faa2c90aa0c4
Revises: 5f0f9b3812c4
Create Date: 2026-09-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "faa2c90aa0c4"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "5f0f9b3812c4"

branch_labels: Union[
    str,
    Sequence[str],
    None,
] = None

depends_on: Union[
    str,
    Sequence[str],
    None,
] = None


def upgrade() -> None:
    op.create_table(
        "personal_invite_links",

        sa.Column(
            "id",
            sa.BigInteger(),
            primary_key=True,
            autoincrement=True,
            nullable=False,
        ),

        # Pemilik link.
        # Sengaja tanpa FK ke users karena
        # data legacy dapat mempunyai orphan user.
        sa.Column(
            "user_id",
            sa.BigInteger(),
            nullable=False,
        ),

        # Paket yang dimiliki user.
        sa.Column(
            "package_id",
            sa.Integer(),
            nullable=False,
        ),

        # Grup Telegram tujuan link.
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            nullable=False,
        ),

        # Invite link asli dari Telegram.
        sa.Column(
            "invite_link",
            sa.Text(),
            nullable=False,
        ),

        # Nama internal saat link dibuat.
        # Contoh:
        # vip-p6-u123456789
        sa.Column(
            "telegram_name",
            sa.String(
                length=100
            ),
            nullable=True,
        ),

        # Personal link kita nantinya wajib
        # menggunakan join request.
        sa.Column(
            "creates_join_request",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),

        # Link tidak dinonaktifkan hanya karena
        # membership revoke atau user leave group.
        #
        # Field ini disiapkan hanya untuk kondisi
        # khusus seperti duplicate legacy / cleanup
        # / link Telegram benar-benar rusak.
        sa.Column(
            "is_retired",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),

        sa.Column(
            "retired_reason",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "retired_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=True,
        ),

        # Snapshot aktivitas link.
        sa.Column(
            "last_used_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=True,
        ),

        # Siapa / sistem apa yang membuat registry.
        sa.Column(
            "created_by",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "source",
            sa.String(
                length=50
            ),
            nullable=False,
            server_default="payment",
        ),

        sa.Column(
            "created_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(
                timezone=True
            ),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        # Inti aturan:
        #
        # 1 MEMBER + 1 PAKET
        # hanya mempunyai 1 personal link.
        sa.UniqueConstraint(
            "user_id",
            "package_id",
            name=(
                "uq_personal_invite_links_user_package"
            ),
        ),

        # 1 link Telegram tidak boleh
        # dimiliki dua user berbeda.
        sa.UniqueConstraint(
            "invite_link",
            name=(
                "uq_personal_invite_links_invite_link"
            ),
        ),

        sa.CheckConstraint(
            """
            (
                is_retired = FALSE
                AND retired_at IS NULL
            )
            OR
            (
                is_retired = TRUE
            )
            """,
            name=(
                "ck_personal_invite_links_retired_state"
            ),
        ),
    )

    op.create_index(
        "ix_personal_invite_links_user_id",
        "personal_invite_links",
        [
            "user_id",
        ],
        unique=False,
    )

    op.create_index(
        "ix_personal_invite_links_package_id",
        "personal_invite_links",
        [
            "package_id",
        ],
        unique=False,
    )

    op.create_index(
        "ix_personal_invite_links_chat_id",
        "personal_invite_links",
        [
            "chat_id",
        ],
        unique=False,
    )

    op.create_index(
        "ix_personal_invite_links_lookup",
        "personal_invite_links",
        [
            "user_id",
            "package_id",
            "is_retired",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_personal_invite_links_lookup",
        table_name="personal_invite_links",
    )

    op.drop_index(
        "ix_personal_invite_links_chat_id",
        table_name="personal_invite_links",
    )

    op.drop_index(
        "ix_personal_invite_links_package_id",
        table_name="personal_invite_links",
    )

    op.drop_index(
        "ix_personal_invite_links_user_id",
        table_name="personal_invite_links",
    )

    op.drop_table(
        "personal_invite_links"
    )