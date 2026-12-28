"""Settings tables with a single row, created on the first save."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def get_singleton_for_update[T](db: Session, model: type[T], row_id: int) -> T:
    """The locked row; without one, a new row that is part of the current transaction."""
    row = db.get(model, row_id, with_for_update=True, populate_existing=True)
    if row is None:
        try:
            with db.begin_nested():
                row = model(id=row_id)
                db.add(row)
        except IntegrityError:
            # Another administrator made the first save at the same time
            row = db.get_one(model, row_id, with_for_update=True, populate_existing=True)
    return row
