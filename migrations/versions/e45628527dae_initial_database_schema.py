
"""initial database schema

Revision ID: e45628527dae
Revises:
Create Date: 2026-12-16 12:58:04.114950

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e45628527dae"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Code counters
    op.create_table(
        "code_counters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.PrimaryKeyConstraint("id")
    )

    # Users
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
        sa.Column(
            "role",
            sa.String(length=20),
            server_default="user",
            nullable=False
        ),
        sa.Column(
            "token_version",
            sa.Integer(),
            server_default="0",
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

    # Case-insensitive unique email index
    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("lower(email)")],
        unique=True
    )

    # Refresh tokens
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "token_version",
            sa.Integer(),
            server_default="0",
            nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id")
    )

    op.create_index(
        "ix_refresh_tokens_id",
        "refresh_tokens",
        ["id"],
        unique=False
    )

    op.create_index(
        "ix_refresh_tokens_token_hash",
        "refresh_tokens",
        ["token_hash"],
        unique=True
    )

    op.create_index(
        "ix_refresh_tokens_user_id",
        "refresh_tokens",
        ["user_id"],
        unique=False
    )

    # URLs
    op.create_table(
        "urls",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("original_url", sa.String(), nullable=False),
        sa.Column("short_code", sa.String(length=20), nullable=False),
        sa.Column("custom_alias_key", sa.String(length=100), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=True
        ),
        sa.Column(
            "clicks",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False
        ),
        sa.Column(
            "is_custom",
            sa.Boolean(),
            server_default=sa.text("0"),
            nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "clicks >= 0",
            name="ck_urls_clicks_nonnegative"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id")
    )

    op.create_index(
        "ix_urls_id",
        "urls",
        ["id"],
        unique=False
    )

    op.create_index(
        "ix_urls_short_code",
        "urls",
        ["short_code"],
        unique=True
    )

    op.create_index(
        "ix_urls_user_id",
        "urls",
        ["user_id"],
        unique=False
    )

    # Case-insensitive unique custom alias index
    op.create_index(
        "uq_urls_custom_aliaskey_lower",
        "urls",
        [sa.text("lower(custom_alias_key)")],
        unique=True
    )


def downgrade() -> None:
    op.drop_index(
        "uq_urls_custom_aliaskey_lower",
        table_name="urls"
    )

    op.drop_index("ix_urls_user_id", table_name="urls")
    op.drop_index("ix_urls_short_code", table_name="urls")
    op.drop_index("ix_urls_id", table_name="urls")
    op.drop_table("urls")

    op.drop_index(
        "ix_refresh_tokens_user_id",
        table_name="refresh_tokens"
    )
    op.drop_index(
        "ix_refresh_tokens_token_hash",
        table_name="refresh_tokens"
    )
    op.drop_index(
        "ix_refresh_tokens_id",
        table_name="refresh_tokens"
    )
    op.drop_table("refresh_tokens")

    op.drop_index(
        "uq_users_email_lower",
        table_name="users"
    )
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")

    op.drop_table("code_counters")
