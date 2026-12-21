"""Schéma initial (créé depuis les modèles)."""
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None
from alembic import op


def upgrade():
    from app.db import Base
    from app import models  # noqa
    Base.metadata.create_all(bind=op.get_bind())


def downgrade():
    from app.db import Base
    from app import models  # noqa
    Base.metadata.drop_all(bind=op.get_bind())
