# app/service/quests_service.py
"""
Service class for Quest-related business logic.

Handles quest assignment, management, and business operations.
"""

import random
from typing import List, Optional
from datetime import datetime, timezone
from app.repository.quests.quests_definition_repository import QuestDefinitionRepository
from app.repository.quests.daily_quests_repository import DailyQuestRepository
from app.repository.quests.user_quests_repository import UserQuestRepository
from app.utils.logger_util import LoggerUtil
from app.config.env_config import env


class QuestService:
    """
    Service class for quest operations.

    Handles business logic for quest assignment, validation, and management.
    """

    def __init__(self):
        self.quest_definition_repo = QuestDefinitionRepository()
        self.daily_quest_repo = DailyQuestRepository()
        self.user_quest_repo = UserQuestRepository()
        self.logger = LoggerUtil().logger

        # Get number of daily quests from environment, default to 3
        self.daily_quests_count = env.DAILY_QUESTS_COUNT

    async def assign_daily_quests(self) -> dict:
        """
        Assigns daily quests by randomly selecting from active quest definitions.

        This method is designed to be called by a cron job (e.g., Google Cloud Scheduler).
        It performs the following steps:
        1. Checks if daily quests have already been assigned today
        2. Retrieves all active quest definitions
        3. Randomly selects N quests (configured via DAILY_QUESTS_COUNT env variable)
        4. Creates global daily quests for all users

        Returns:
            dict: Summary of the operation including:
                - success: bool indicating if operation succeeded
                - message: str describing the result
                - quests_assigned: int number of quests assigned
                - quest_ids: list of assigned daily quest IDs

        Raises:
            Exception: If there's an error during the assignment process
        """
        try:
            self.logger.info("Starting daily quest assignment process")

            # Step 1: Check if daily quests already exist for today
            existing_global_quests = await self.daily_quest_repo.find_global_daily_quests()

            if existing_global_quests:
                # Check if any quest was created today
                today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

                for quest in existing_global_quests:
                    quest_timestamp = quest.get('timestamp')

                    # Handle both datetime objects and strings
                    if isinstance(quest_timestamp, str):
                        quest_timestamp = datetime.fromisoformat(quest_timestamp.replace('Z', '+00:00'))

                    # Ensure timezone awareness
                    if quest_timestamp.tzinfo is None:
                        quest_timestamp = quest_timestamp.replace(tzinfo=timezone.utc)

                    if quest_timestamp >= today_start:
                        self.logger.warning(
                            f"Daily quests already assigned today. Found {len(existing_global_quests)} existing quests."
                        )
                        return {
                            "success": False,
                            "message": "Daily quests have already been assigned for today",
                            "quests_assigned": 0,
                            "quest_ids": [],
                            "existing_count": len(existing_global_quests)
                        }

            # Step 2: Retrieve all active quest definitions
            active_quests = await self.quest_definition_repo.find_all_active_quests()

            if not active_quests:
                self.logger.error("No active quest definitions found")
                return {
                    "success": False,
                    "message": "No active quest definitions available",
                    "quests_assigned": 0,
                    "quest_ids": []
                }

            self.logger.info(f"Found {len(active_quests)} active quest definitions")

            # Step 3: Randomly select N quests
            # If there are fewer active quests than the configured count, use all of them
            num_quests_to_assign = min(self.daily_quests_count, len(active_quests))
            selected_quests = random.sample(active_quests, num_quests_to_assign)

            self.logger.info(
                f"Randomly selected {num_quests_to_assign} quests from {len(active_quests)} available quests"
            )

            # Step 4: Delete old global daily quests before assigning new ones
            deleted_count = await self.daily_quest_repo.delete_all_global_daily_quests()
            if deleted_count > 0:
                self.logger.info(f"Deleted {deleted_count} old global daily quests")

            # Step 5: Create global daily quests
            assigned_quest_ids = []
            for quest_def in selected_quests:
                quest_definition_id = quest_def.get('quest_definition_id')
                quest_name = quest_def.get('name')

                daily_quest = await self.daily_quest_repo.create_global_daily_quest(
                    quest_definition_id=quest_definition_id
                )

                if daily_quest:
                    assigned_quest_ids.append(daily_quest.get('daily_quest_id'))
                    self.logger.info(
                        f"Assigned global daily quest: {quest_name} (ID: {quest_definition_id})"
                    )
                else:
                    self.logger.error(
                        f"Failed to assign daily quest: {quest_name} (ID: {quest_definition_id})"
                    )

            success_count = len(assigned_quest_ids)

            self.logger.info(
                f"Daily quest assignment completed. Successfully assigned {success_count}/{num_quests_to_assign} quests"
            )

            return {
                "success": True,
                "message": f"Successfully assigned {success_count} daily quests",
                "quests_assigned": success_count,
                "quest_ids": assigned_quest_ids,
                "deleted_old_quests": deleted_count
            }

        except Exception as e:
            self.logger.error(f"Error during daily quest assignment: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"Failed to assign daily quests: {str(e)}",
                "quests_assigned": 0,
                "quest_ids": []
            }

    async def get_daily_quests_for_user(self, user_id: str) -> List[dict]:
        """
        Retrieves all daily quests available to a specific user.

        Returns both global quests and personalized quests for the user.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            List of daily quests available to the user.
        """
        try:
            self.logger.info(f"Retrieving daily quests for user: {user_id}")

            daily_quests = await self.daily_quest_repo.find_all_daily_quests_for_user(user_id)

            self.logger.info(f"Found {len(daily_quests)} daily quests for user: {user_id}")

            return daily_quests

        except Exception as e:
            self.logger.error(
                f"Error retrieving daily quests for user {user_id}: {str(e)}",
                exc_info=True
            )
            return []

    async def create_personalized_quest(
        self,
        user_id: str,
        quest_definition_id: str
    ) -> Optional[dict]:
        """
        Creates a personalized daily quest for a specific user.

        Args:
            user_id: The unique identifier of the user.
            quest_definition_id: The quest definition to assign.

        Returns:
            The created personalized daily quest, or None if failed.
        """
        try:
            self.logger.info(
                f"Creating personalized quest for user {user_id}, quest: {quest_definition_id}"
            )

            # Verify quest definition exists and is active
            quest_def = await self.quest_definition_repo.find_quest_by_id(quest_definition_id)

            if not quest_def:
                self.logger.error(f"Quest definition not found: {quest_definition_id}")
                return None

            if not quest_def.get('is_active'):
                self.logger.error(f"Quest definition is not active: {quest_definition_id}")
                return None

            # Create personalized daily quest
            daily_quest = await self.daily_quest_repo.create_personalized_daily_quest(
                quest_definition_id=quest_definition_id,
                target_user_id=user_id
            )

            if daily_quest:
                self.logger.info(
                    f"Created personalized quest {daily_quest.get('daily_quest_id')} for user {user_id}"
                )
            else:
                self.logger.error(f"Failed to create personalized quest for user {user_id}")

            return daily_quest

        except Exception as e:
            self.logger.error(
                f"Error creating personalized quest for user {user_id}: {str(e)}",
                exc_info=True
            )
            return None

