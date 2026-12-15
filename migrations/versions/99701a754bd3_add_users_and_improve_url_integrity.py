
"""add users and improve URL integrity

Revision ID: 99701a754bd3
Revises: d4c14af0544e
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "99701a754bd3"
down_revision: Union[str, Sequence[str], None] = "d4c14af0544e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=225), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False
        ),
        sa.PrimaryKeyConstraint("id")
    )

    op.create_index(
        "ix_users_id",
        "users",
        ["id"],
        unique=False
    )

    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("lower(email)")],
        unique=True
    )

    # SQLite requires batch mode to add a foreign key
    # to an existing table.
    with op.batch_alter_table("urls") as batch_op:
        batch_op.add_column(
            sa.Column("user_id", sa.Integer(), nullable=True)
        )

        batch_op.create_foreign_key(
            "fk_urls_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL"
        )

        batch_op.create_index(
            "ix_urls_user_id",
            ["user_id"],
            unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("urls") as batch_op:
        batch_op.drop_index("ix_urls_user_id")
        batch_op.drop_constraint(
            "fk_urls_user_id_users",
            type_="foreignkey"
        )
        batch_op.drop_column("user_id")

    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
