"""Initial AgentConnect schema with pgvector HNSW index support.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-11
"""

from alembic import op
import sqlalchemy as sa
from app.core.database import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Import all models so Base.metadata is complete
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=bind)

    if dialect == "postgresql":
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_agents_interest_embedding_hnsw
            ON agents USING hnsw (interest_embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
            """
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_posts_post_embedding_hnsw
            ON posts USING hnsw (post_embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_posts_post_embedding_hnsw")
        op.execute("DROP INDEX IF EXISTS ix_agents_interest_embedding_hnsw")
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=bind)
