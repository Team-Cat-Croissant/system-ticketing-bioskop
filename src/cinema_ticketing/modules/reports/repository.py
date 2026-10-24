from sqlalchemy.orm import Session


class ReportRepository:
    """Tempat query agregasi pendapatan, popularitas film, dan okupansi."""

    def __init__(self, session: Session) -> None:
        self._session = session
