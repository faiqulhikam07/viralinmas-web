"""expand broadcast audiences and add package id

Revision ID: a1b2c3d4e5f6
Revises: b04f1a2c3d4e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "b04f1a2c3d4e"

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


class BroadcastDowngradeBlockedError(
    RuntimeError
):
    """Downgrade dihentikan sebelum mengubah schema."""


def _count_incompatible_rows(
    bind,
) -> int:
    return int(
        bind.execute(
            sa.text(
                "SELECT count(*) "
                "FROM broadcast_jobs "
                "WHERE audience IN "
                "('pending', 'package')"
            )
        ).scalar_one()
    )


def upgrade() -> None:
    op.add_column(
        "broadcast_jobs",
        sa.Column(
            "audience_package_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )

    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN "
        "('all_users', 'active_members', "
        "'pending', 'package')",
    )

    op.create_check_constraint(
        "ck_broadcast_jobs_package_id_consistency",
        "broadcast_jobs",
        "(audience = 'package' "
        "AND audience_package_id IS NOT NULL) "
        "OR "
        "(audience != 'package' "
        "AND audience_package_id IS NULL)",
    )


def downgrade() -> None:
    # Fail closed SEBELUM schema berubah.
    #
    # Revision ini mempersempit kembali
    # ck_broadcast_jobs_audience dan menghapus
    # kolom audience_package_id. Jika masih ada
    # broadcast job dengan audience 'pending'
    # atau 'package', downgrade akan merusak
    # data historis atau gagal di tengah jalan.
    #
    # Karena itu: cek dulu, tolak dengan pesan
    # jelas, tanpa DELETE dan tanpa mutasi
    # schema parsial.
    bind = op.get_bind()

    incompatible = _count_incompatible_rows(
        bind
    )

    if incompatible:
        raise BroadcastDowngradeBlockedError(
            "Downgrade a1b2c3d4e5f6 dibatalkan: "
            f"{incompatible} baris broadcast_jobs "
            "masih memakai audience 'pending' "
            "atau 'package', yang tidak valid "
            "pada schema lama.\n"
            "Tidak ada data yang dihapus dan "
            "tidak ada perubahan schema yang "
            "diterapkan.\n"
            "Tindakan yang diperlukan sebelum "
            "downgrade: arsipkan atau hapus "
            "baris tersebut secara sadar "
            "(dengan backup dan persetujuan "
            "owner), contoh audit query:\n"
            "  SELECT id, audience, "
            "audience_package_id, status, "
            "created_at FROM broadcast_jobs "
            "WHERE audience IN "
            "('pending', 'package');"
        )

    op.drop_constraint(
        "ck_broadcast_jobs_package_id_consistency",
        "broadcast_jobs",
        type_="check",
    )

    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )

    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN "
        "('all_users', 'active_members')",
    )

    op.drop_column(
        "broadcast_jobs",
        "audience_package_id",
    )
