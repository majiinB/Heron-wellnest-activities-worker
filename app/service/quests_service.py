# app/service/quests_service.py
"""
Service class for Quest-related business logic.

Handles quest assignment, management, and business operations.
"""

import random
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from app.repository.quests.quests_definition_repository import QuestDefinitionRepository
from app.repository.quests.daily_quests_repository import DailyQuestRepository
from app.repository.quests.user_quests_repository import UserQuestRepository
from app.service.activities_service import ActivitiesService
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
        self.activities_service = ActivitiesService()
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

            # Step 4: Create global daily quests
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
                "quest_ids": assigned_quest_ids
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

    async def get_user_daily_quests_with_details(self, user_id: str) -> List[dict]:
        """
        Retrieves user's daily quests with complete quest definition details.

        Returns user quest progress along with quest definitions including
        rewards, descriptions, and other metadata.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            List of user quests with nested quest definition details.
        """
        try:
            self.logger.info(f"Retrieving user daily quests with details for: {user_id}")

            # Get all user quests for the user
            user_quests = await self.user_quest_repo.find_user_quests_by_owner(user_id)

            if not user_quests:
                self.logger.info(f"No user quests found for user: {user_id}")
                return []

            # Enrich with quest details
            enriched_quests = []
            for user_quest in user_quests:
                daily_quest_id = user_quest.get('daily_quest_id')

                # Get daily quest
                daily_quest = await self.daily_quest_repo.find_daily_quest_by_id(daily_quest_id)

                if daily_quest:
                    quest_def_id = daily_quest.get('quest_definition_id')

                    # Get quest definition
                    quest_def = await self.quest_definition_repo.find_quest_by_id(quest_def_id)

                    if quest_def:
                        # Combine all data
                        enriched_quest = {
                            **user_quest,
                            "daily_quest": daily_quest,
                            "quest_definition": quest_def
                        }
                        enriched_quests.append(enriched_quest)

            self.logger.info(
                f"Retrieved {len(enriched_quests)} user quests with details for: {user_id}"
            )

            return enriched_quests

        except Exception as e:
            self.logger.error(
                f"Error retrieving user quests with details for {user_id}: {str(e)}",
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

    async def initialize_user_daily_quests(self, user_id: str) -> Dict[str, Any]:
        """
        Initializes user quest records for all today's daily quests.

        This should be called when a user first accesses their daily quests
        to create pending user_quest records for all available daily quests.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            dict: Summary of the initialization including count of quests created.
        """
        try:
            self.logger.info(f"Initializing daily quests for user: {user_id}")

            # Get today's daily quests (both global and personalized for this user)
            daily_quests = await self.daily_quest_repo.find_all_daily_quests_for_user(user_id)

            if not daily_quests:
                self.logger.info("No daily quests available to initialize")
                return {
                    "success": True,
                    "message": "No daily quests available",
                    "quests_initialized": 0
                }

            # Set expiration to end of today
            end_of_day = datetime.now(timezone.utc).replace(
                hour=23, minute=59, second=59, microsecond=999999
            )

            initialized_count = 0
            for daily_quest in daily_quests:
                daily_quest_id = daily_quest.get('daily_quest_id')

                # Check if user quest already exists
                existing = await self.user_quest_repo.find_user_quest_by_owner_and_daily_quest(
                    owner_id=user_id,
                    daily_quest_id=daily_quest_id
                )

                if not existing:
                    # Create new user quest
                    user_quest = await self.user_quest_repo.create_user_quest(
                        owner_id=user_id,
                        daily_quest_id=daily_quest_id,
                        status="pending",
                        expires_at=end_of_day
                    )

                    if user_quest:
                        initialized_count += 1
                        self.logger.info(
                            f"Initialized user quest for daily_quest: {daily_quest_id}"
                        )

            self.logger.info(
                f"Initialized {initialized_count} user quests for user: {user_id}"
            )

            return {
                "success": True,
                "message": f"Initialized {initialized_count} daily quests",
                "quests_initialized": initialized_count
            }

        except Exception as e:
            self.logger.error(
                f"Error initializing user daily quests for {user_id}: {str(e)}",
                exc_info=True
            )
            return {
                "success": False,
                "message": f"Failed to initialize daily quests: {str(e)}",
                "quests_initialized": 0
            }

    async def check_quest_completion(
        self,
        event_type: str,
        user_id: str,
        event_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Checks and processes quest completion based on activity events.

        This method handles various event types (JOURNAL_ENTRY_CREATED, GRATITUDE_ENTRY_CREATED, etc.)
        and validates if the user has completed any associated daily quests.

        Process:
        1. Retrieve today's daily quests
        2. Identify the relevant quest based on event type
        3. Check if user has a user_quest record for this quest
        4. Create user_quest if it doesn't exist
        5. If user_quest is in 'pending' status, validate completion
        6. Update status to 'complete' if validation passes

        Args:
            event_type: The type of event (e.g., 'JOURNAL_ENTRY_CREATED', 'GRATITUDE_ENTRY_CREATED')
            user_id: The unique identifier of the user
            event_data: Additional event data (e.g., journalId, checkInId, timestamp)

        Returns:
            dict: Result of the quest completion check including:
                - success: bool indicating if operation succeeded
                - quest_completed: bool indicating if a quest was marked complete
                - message: str describing the result
                - quest_details: dict with quest information if completed

        Example event_data:
            {
                "journalId": "uuid",
                "timestamp": "2026-02-17T12:00:00Z"
            }
        """
        try:
            self.logger.info(
                f"Checking quest completion for user {user_id}, event: {event_type}"
            )

            # Step 1: Get today's daily quests
            today_daily_quests = await self.daily_quest_repo.find_global_daily_quests()

            if not today_daily_quests:
                self.logger.info("No daily quests found for today")
                return {
                    "success": True,
                    "quest_completed": False,
                    "message": "No daily quests available for today",
                    "quest_details": None
                }

            # Step 2: Map event type to quest name
            quest_name_mapping = {
                "JOURNAL_ENTRY_CREATED": "Create Journal Entry",
                "GRATITUDE_ENTRY_CREATED": "Add Gratitude Entry",
                "FLIP_FEEL_ENTRY_CREATED": "Play Flip and Feel",
                # Add more mappings as needed
                # "PET_FED": "Feed Your Pet",
                # "PET_CLEANED": "Clean your pet",
                # "PET_PLAYED": "Show your pet some love",
            }

            quest_name = quest_name_mapping.get(event_type)

            if not quest_name:
                self.logger.warning(f"Unknown event type: {event_type}")
                return {
                    "success": True,
                    "quest_completed": False,
                    "message": f"Event type '{event_type}' is not mapped to any quest",
                    "quest_details": None
                }

            # Find the relevant daily quest
            relevant_quest = None
            for daily_quest in today_daily_quests:
                # Get quest definition to check the name
                quest_def_id = daily_quest.get('quest_definition_id')
                if quest_def_id:
                    quest_def = await self.quest_definition_repo.find_quest_by_id(quest_def_id)
                    if quest_def and quest_def.get('name') == quest_name:
                        relevant_quest = daily_quest
                        break

            if not relevant_quest:
                self.logger.info(f"No daily quest found for event type: {event_type}")
                return {
                    "success": True,
                    "quest_completed": False,
                    "message": f"No daily quest available for '{quest_name}'",
                    "quest_details": None
                }

            daily_quest_id = relevant_quest.get('daily_quest_id')
            quest_timestamp = relevant_quest.get('timestamp')

            # Step 3: Check if user has a user_quest record for this daily quest
            user_quest = await self.user_quest_repo.find_user_quest_by_owner_and_daily_quest(
                owner_id=user_id,
                daily_quest_id=daily_quest_id
            )

            # Step 4: Create user_quest if it doesn't exist
            if not user_quest:
                self.logger.info(
                    f"No user_quest record found. Creating new record for user {user_id}"
                )

                # Set expiration to end of today (23:59:59)
                end_of_day = datetime.now(timezone.utc).replace(
                    hour=23, minute=59, second=59, microsecond=999999
                )

                user_quest = await self.user_quest_repo.create_user_quest(
                    owner_id=user_id,
                    daily_quest_id=daily_quest_id,
                    status="pending",
                    expires_at=end_of_day
                )

                if not user_quest:
                    self.logger.error(f"Failed to create user_quest for user {user_id}")
                    return {
                        "success": False,
                        "quest_completed": False,
                        "message": "Failed to create user quest record",
                        "quest_details": None
                    }

            # Step 5: Check if quest is in pending status
            quest_status = user_quest.get('status')

            if quest_status != 'pending':
                self.logger.info(
                    f"Quest already in '{quest_status}' status, skipping completion check"
                )
                return {
                    "success": True,
                    "quest_completed": False,
                    "message": f"Quest already in '{quest_status}' status",
                    "quest_details": {
                        "user_quest_id": user_quest.get('user_quest_id'),
                        "status": quest_status
                    }
                }

            # Step 6: Validate completion based on event type
            validation_result = await self._validate_quest_completion(
                event_type=event_type,
                user_id=user_id,
                event_data=event_data
            )

            if not validation_result.get('valid'):
                self.logger.info(
                    f"Quest validation failed: {validation_result.get('reason')}"
                )
                return {
                    "success": True,
                    "quest_completed": False,
                    "message": validation_result.get('reason'),
                    "quest_details": None
                }

            # Step 7: Update quest status to complete
            updated_quest = await self.user_quest_repo.update_user_quest(
                user_quest_id=user_quest.get('user_quest_id'),
                owner_id=user_id,
                status="complete",
                completed_at=datetime.now(timezone.utc)
            )

            if updated_quest:
                self.logger.info(
                    f"Quest completed successfully for user {user_id}, quest: {quest_name}"
                )
                return {
                    "success": True,
                    "quest_completed": True,
                    "message": f"Quest '{quest_name}' marked as complete",
                    "quest_details": {
                        "user_quest_id": updated_quest.get('user_quest_id'),
                        "quest_name": quest_name,
                        "completed_at": updated_quest.get('completed_at')
                    }
                }
            else:
                self.logger.error(f"Failed to update quest status for user {user_id}")
                return {
                    "success": False,
                    "quest_completed": False,
                    "message": "Failed to update quest status",
                    "quest_details": None
                }

        except Exception as e:
            self.logger.error(
                f"Error checking quest completion for user {user_id}: {str(e)}",
                exc_info=True
            )
            return {
                "success": False,
                "quest_completed": False,
                "message": f"Error processing quest completion: {str(e)}",
                "quest_details": None
            }

    async def _validate_quest_completion(
        self,
        event_type: str,
        user_id: str,
        event_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validates whether the quest completion criteria are met.

        This is a flexible validation method that calls appropriate validation
        functions based on the event type.

        Args:
            event_type: The type of event to validate
            user_id: The unique identifier of the user
            event_data: Additional event data needed for validation

        Returns:
            dict: Validation result with 'valid' bool and optional 'reason' str
        """
        try:
            # Journal entry validation
            if event_type == "JOURNAL_ENTRY_CREATED":
                journal_id = event_data.get('journalId')
                if not journal_id:
                    return {
                        "valid": False,
                        "reason": "Missing journalId in event data"
                    }

                journal_exists = await self.activities_service.check_journal_exists(
                    journal_id=journal_id,
                    user_id=user_id
                )

                if journal_exists:
                    return {"valid": True, "reason": None}
                else:
                    return {
                        "valid": False,
                        "reason": "Journal entry not found or does not belong to user"
                    }

            # Gratitude entry validation
            elif event_type == "GRATITUDE_ENTRY_CREATED":
                check_in_id = event_data.get('checkInId')
                if not check_in_id:
                    return {
                        "valid": False,
                        "reason": "Missing checkInId in event data"
                    }

                # TODO: Add gratitude validation when gratitude service is implemented
                # For now, assume valid
                self.logger.warning(
                    "Gratitude validation not yet implemented, assuming valid"
                )
                return {"valid": True, "reason": None}

            # Flip and Feel validation
            elif event_type == "FLIP_FEEL_ENTRY_CREATED":
                check_in_id = event_data.get('checkInId')
                if not check_in_id:
                    return {
                        "valid": False,
                        "reason": "Missing checkInId in event data"
                    }

                # TODO: Add flip and feel validation when service is implemented
                # For now, assume valid
                self.logger.warning(
                    "Flip and Feel validation not yet implemented, assuming valid"
                )
                return {"valid": True, "reason": None}

            # Add more validation types as needed
            else:
                return {
                    "valid": False,
                    "reason": f"No validation handler for event type: {event_type}"
                }

        except Exception as e:
            self.logger.error(
                f"Error validating quest completion: {str(e)}",
                exc_info=True
            )
            return {
                "valid": False,
                "reason": f"Validation error: {str(e)}"
            }


