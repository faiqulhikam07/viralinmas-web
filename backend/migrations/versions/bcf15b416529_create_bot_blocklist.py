"""create bot blocklist

Revision ID: bcf15b416529
Revises: faa2c90aa0c4
Create Date: 2026-09-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "bcf15b416529"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "faa2c90aa0c4"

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
        "bot_blocklist",

        sa.Column(
            "id",
            sa.BigInteger(),
            primary_key=True,
            autoincrement=True,
            nullable=False,
        ),

        # Identitas utama user Telegram.
        # Username tidak digunakan sebagai
        # identitas enforcement karena bisa berubah.
        sa.Column(
            "user_id",
            sa.BigInteger(),
            nullable=False,
        ),

        # Username terakhir yang diketahui
        # saat user diblokir.
        sa.Column(
            "username_snapshot",
            sa.String(length=100),
            nullable=True,
        ),

        # Alasan blokir.
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
        ),

        # Status blokir saat ini.
        sa.Column(
            "is_blocked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),

        # Admin yang melakukan block.
        # Nullable supaya nanti sistem otomatis
        # juga bisa membuat block jika diperlukan.
        sa.Column(
            "blocked_by",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "blocked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        # Diisi ketika user di-unblock.
        sa.Column(
            "unblocked_by",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "unblocked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default="payment",
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP"
            ),
        ),

        # Satu Telegram User ID hanya mempunyai
        # satu record blocklist.
        #
        # Kalau unblock lalu block kembali,
        # record yang sama nanti diaktifkan lagi.
        sa.UniqueConstraint(
            "user_id",
            name="uq_bot_blocklist_user_id",
        ),

        # Menjaga konsistensi status.
        sa.CheckConstraint(
            """
            (
                is_blocked = TRUE
                AND blocked_at IS NOT NULL
                AND unblocked_at IS NULL
            )
            OR
            (
                is_blocked = FALSE
                AND blocked_at IS NOT NULL
                AND unblocked_at IS NOT NULL
            )
            """,
            name="ck_bot_blocklist_state",
        ),
    )

    op.create_index(
        "ix_bot_blocklist_user_id",
        "bot_blocklist",
        [
            "user_id",
        ],
        unique=False,
    )

    op.create_index(
        "ix_bot_blocklist_is_blocked",
        "bot_blocklist",
        [
            "is_blocked",
        ],
        unique=False,
    )

    op.create_index(
        "ix_bot_blocklist_username_snapshot",
        "bot_blocklist",
        [
            "username_snapshot",
        ],
        unique=False,
    )

    op.create_index(
        "ix_bot_blocklist_blocked_at",
        "bot_blocklist",
        [
            "blocked_at",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_bot_blocklist_blocked_at",
        table_name="bot_blocklist",
    )

    op.drop_index(
        "ix_bot_blocklist_username_snapshot",
        table_name="bot_blocklist",
    )

    op.drop_index(
        "ix_bot_blocklist_is_blocked",
        table_name="bot_blocklist",
    )

    op.drop_index(
        "ix_bot_blocklist_user_id",
        table_name="bot_blocklist",
    )

    op.drop_table(
        "bot_blocklist"
    )