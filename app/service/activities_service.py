# app/service/activities_service.py
"""
Service class for Activities-related business logic.

Handles journal entry operations and validation.
"""

from app.repository.activities.journal_repository import JournalRepository
from app.utils.logger_util import LoggerUtil


class ActivitiesService:
    """
    Service class for activities operations.

    Handles business logic for journal entries and activity tracking.
    """

    def __init__(self):
        self.journal_repo = JournalRepository()
        self.logger = LoggerUtil().logger

    async def check_journal_exists(
        self,
        journal_id: str,
        user_id: str
    ) -> bool:
        """
        Checks if a journal entry exists for the given journal_id and user_id.

        Args:
            journal_id: The unique identifier of the journal entry to check.
            user_id: The unique identifier of the user who owns the journal entry.

        Returns:
            True if the journal entry exists and is not deleted, False otherwise.
        """
        try:
            self.logger.info(f"Checking if journal exists: {journal_id} for user: {user_id}")

            journal = await self.journal_repo.find_journal_by_id(journal_id, user_id)

            if journal:
                self.logger.info(f"Journal entry found: {journal_id}")
                return True
            else:
                self.logger.info(f"Journal entry not found: {journal_id}")
                return False

        except Exception as e:
            self.logger.error(
                f"Error checking if journal exists {journal_id}: {str(e)}",
                exc_info=True
            )
            return False

