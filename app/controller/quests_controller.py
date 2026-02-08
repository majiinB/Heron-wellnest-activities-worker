# app/controller/quests_controller.py
"""
Controller for handling quest-related HTTP requests.

Responsible for:
- Handling cron job requests for daily quest assignment
- Retrieving daily quests for users
- Creating personalized quests
- Request validation and error handling
"""

from typing import Dict, Any
from app.service.quests_service import QuestService
from app.utils.logger_util import LoggerUtil


class QuestController:
    """
    Controller for handling quest-related HTTP requests.

    Delegates business logic to QuestService and handles HTTP concerns.
    """

    def __init__(self):
        """Initialize controller with service and logger."""
        self.quest_service = QuestService()
        self.logger = LoggerUtil().logger

    async def handle_daily_quest_assignment(self, request) -> tuple[Dict[str, Any], int]:
        """
        Handle daily quest assignment triggered by cron job (Google Cloud Scheduler).

        This endpoint should be called once per day to assign global daily quests
        to all users. It validates the request and delegates to QuestService.

        Args:
            request: The HTTP request object (typically from Cloud Scheduler)

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            self.logger.info("Received daily quest assignment request from cron job")

            # Delegate to service for processing
            result = await self.quest_service.assign_daily_quests()

            # Return appropriate response based on result
            if result.get("success"):
                self.logger.info(
                    f"Daily quest assignment successful: {result.get('quests_assigned')} quests assigned"
                )
                return {
                    "status": "success",
                    "message": result.get("message"),
                    "quests_assigned": result.get("quests_assigned"),
                    "quest_ids": result.get("quest_ids"),
                    "deleted_old_quests": result.get("deleted_old_quests", 0)
                }, 200
            else:
                # Check if it's a "already assigned" case (not an error)
                if "already been assigned" in result.get("message", ""):
                    self.logger.info(f"Daily quests already assigned: {result.get('message')}")
                    return {
                        "status": "skipped",
                        "message": result.get("message"),
                        "existing_count": result.get("existing_count", 0)
                    }, 200
                else:
                    error_msg = result.get("message", "Failed to assign daily quests")
                    self.logger.error(f"Daily quest assignment failed: {error_msg}")
                    return {"error": error_msg}, 500

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_daily_quest_assignment: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500

    async def handle_get_daily_quests(self, request, user_id: str) -> tuple[Dict[str, Any], int]:
        """
        Handle request to retrieve daily quests for a specific user.

        Args:
            request: The HTTP request object
            user_id: The unique identifier of the user

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            self.logger.info(f"Received request to get daily quests for user: {user_id}")

            # Validate user_id
            if not user_id or not user_id.strip():
                self.logger.error("Missing or invalid user_id")
                return {"error": "user_id is required"}, 400

            # Delegate to service
            daily_quests = await self.quest_service.get_daily_quests_for_user(user_id)

            self.logger.info(f"Retrieved {len(daily_quests)} daily quests for user: {user_id}")

            return {
                "status": "success",
                "data": daily_quests,
                "count": len(daily_quests)
            }, 200

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_get_daily_quests: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500

    async def handle_create_personalized_quest(self, request) -> tuple[Dict[str, Any], int]:
        """
        Handle request to create a personalized quest for a user.

        Expected request body:
        {
            "user_id": "uuid",
            "quest_definition_id": "uuid"
        }

        Args:
            request: The HTTP request object (should have .json() method)

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            # Parse request body
            body = await request.json()

            # Validate required fields
            user_id = body.get("user_id")
            quest_definition_id = body.get("quest_definition_id")

            if not user_id or not user_id.strip():
                self.logger.error("Missing or invalid user_id in request")
                return {"error": "user_id is required"}, 400

            if not quest_definition_id or not quest_definition_id.strip():
                self.logger.error("Missing or invalid quest_definition_id in request")
                return {"error": "quest_definition_id is required"}, 400

            self.logger.info(
                f"Creating personalized quest for user {user_id}, quest: {quest_definition_id}"
            )

            # Delegate to service
            personalized_quest = await self.quest_service.create_personalized_quest(
                user_id=user_id,
                quest_definition_id=quest_definition_id
            )

            if personalized_quest:
                self.logger.info(f"Personalized quest created successfully: {personalized_quest.get('daily_quest_id')}")
                return {
                    "status": "success",
                    "message": "Personalized quest created successfully",
                    "data": personalized_quest
                }, 201
            else:
                self.logger.error("Failed to create personalized quest")
                return {
                    "error": "Failed to create personalized quest. Quest definition may not exist or is inactive."
                }, 400

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_create_personalized_quest: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500