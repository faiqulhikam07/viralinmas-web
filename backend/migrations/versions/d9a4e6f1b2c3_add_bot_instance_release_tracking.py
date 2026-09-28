"""add bot instance release tracking

Revision ID: d9a4e6f1b2c3
Revises: e8d7c6b5a4f3
Create Date: 2026-09-25 10:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d9a4e6f1b2c3"
down_revision: Union[str, None] = "e8d7c6b5a4f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_NAMING_CONVENTION = {
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
}


def _release_fk_name(bind: sa.Connection) -> str:
    for foreign_key in sa.inspect(bind).get_foreign_keys("bot_instances"):
        if (
            foreign_key["constrained_columns"] == ["release_id"]
            and foreign_key["referred_table"] == "bot_definition_releases"
        ):
            return foreign_key["name"] or (
                "fk_bot_instances_release_id_bot_definition_releases"
            )
    raise RuntimeError("Existing bot_instances.release_id foreign key was not found.")


def _validate_existing_release_assignments(bind: sa.Connection) -> None:
    mismatch = bind.execute(
        sa.text(
            """
            SELECT bi.id
            FROM bot_instances AS bi
            JOIN bot_definition_releases AS release
              ON release.id = bi.release_id
            WHERE bi.release_id IS NOT NULL
              AND release.definition_id <> bi.definition_id
            LIMIT 1
            """
        )
    ).first()
    if mismatch is not None:
        raise RuntimeError(
            "Cannot add release-definition integrity: existing BotInstance mismatch."
        )


def upgrade() -> None:
    bind = op.get_bind()
    _validate_existing_release_assignments(bind)
    existing_release_fk = _release_fk_name(bind)

    with op.batch_alter_table(
        "bot_definition_releases",
        naming_convention=_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.create_unique_constraint(
            "uq_bot_definition_releases_id_definition",
            ["id", "definition_id"],
        )

    with op.batch_alter_table(
        "bot_instances",
        naming_convention=_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(existing_release_fk, type_="foreignkey")
        batch_op.create_unique_constraint(
            "uq_bot_instances_id_definition",
            ["id", "definition_id"],
        )
        batch_op.create_foreign_key(
            "fk_bot_instances_release_definition",
            "bot_definition_releases",
            ["release_id", "definition_id"],
            ["id", "definition_id"],
            ondelete="RESTRICT",
        )

    op.create_table(
        "bot_instance_release_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bot_instance_id", sa.Integer(), nullable=False),
        sa.Column("definition_id", sa.Integer(), nullable=False),
        sa.Column("from_release_id", sa.Integer(), nullable=True),
        sa.Column("to_release_id", sa.Integer(), nullable=True),
        sa.Column("changed_by_admin_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["bot_instance_id", "definition_id"],
            ["bot_instances.id", "bot_instances.definition_id"],
            name="fk_bot_instance_release_history_instance_definition",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["from_release_id", "definition_id"],
            ["bot_definition_releases.id", "bot_definition_releases.definition_id"],
            name="fk_bot_instance_release_history_from_definition",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_release_id", "definition_id"],
            ["bot_definition_releases.id", "bot_definition_releases.definition_id"],
            name="fk_bot_instance_release_history_to_definition",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_admin_id"],
            ["admin_users.id"],
            name="fk_bot_instance_release_history_changed_by_admin",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "to_release_id IS NOT NULL",
            name="ck_bot_instance_release_history_target",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bot_instance_release_history_changed_by_admin_id",
        "bot_instance_release_history",
        ["changed_by_admin_id"],
        unique=False,
    )
    op.create_index(
        "ix_bot_instance_release_history_instance_created",
        "bot_instance_release_history",
        ["bot_instance_id", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_bot_instance_release_history_instance_created",
        table_name="bot_instance_release_history",
    )
    op.drop_index(
        "ix_bot_instance_release_history_changed_by_admin_id",
        table_name="bot_instance_release_history",
    )
    op.drop_table("bot_instance_release_history")

    with op.batch_alter_table(
        "bot_instances",
        naming_convention=_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            "fk_bot_instances_release_definition",
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            "uq_bot_instances_id_definition",
            type_="unique",
        )
        batch_op.create_foreign_key(
            "fk_bot_instances_release_id_bot_definition_releases",
            "bot_definition_releases",
            ["release_id"],
            ["id"],
            ondelete="RESTRICT",
        )

    with op.batch_alter_table(
        "bot_definition_releases",
        naming_convention=_NAMING_CONVENTION,
    ) as batch_op:
        batch_op.drop_constraint(
            "uq_bot_definition_releases_id_definition",
            type_="unique",
        )
