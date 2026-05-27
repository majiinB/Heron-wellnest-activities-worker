# app/controller/quests_controller.py
"""
Controller for handling quest-related HTTP requests.

Responsible for:
- Handling cron job requests for daily quest assignment
- Retrieving daily quests for users
- Creating personalized quests
- Processing Pub/Sub messages for quest completion
- Request validation and error handling
"""

import base64
import json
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

    async def handle_quest_completion_check(self, request) -> tuple[Dict[str, Any], int]:
        """
        Handle incoming Pub/Sub message for quest completion checking.

        Validates the Pub/Sub message format, extracts the payload,
        and delegates to QuestService for processing quest completion.

        Expected Pub/Sub envelope structure:
        {
            "message": {
                "data": "base64-encoded-json-payload",
                "messageId": "...",
                "publishTime": "..."
            },
            "subscription": "..."
        }

        Expected decoded payload:
        {
            "eventType": "JOURNAL_ENTRY_CREATED",
            "userId": "uuid",
            "journalId": "uuid",
            "timestamp": "2026-02-17T12:00:00Z"
        }

        Args:
            request: The HTTP request object (should have .json() method)

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            # Parse request body
            envelope = await request.json()

            # Validate envelope structure
            if not envelope or "message" not in envelope:
                self.logger.error("Invalid Pub/Sub message format")
                return {"error": "Bad Request"}, 400

            pubsub_message = envelope["message"]

            # Validate message data field
            if "data" not in pubsub_message:
                self.logger.error("No data field in Pub/Sub message")
                return {"error": "Bad Request"}, 400

            # Decode the Pub/Sub message data
            try:
                data_str = base64.b64decode(pubsub_message["data"]).decode("utf-8")
                payload = json.loads(data_str)
                self.logger.info(f"Successfully decoded Pub/Sub payload: {payload}")
            except (ValueError, UnicodeDecodeError) as e:
                self.logger.error(f"Failed to decode base64 data: {str(e)}")
                return {"error": "Invalid base64 encoding"}, 400
            except json.JSONDecodeError as e:
                self.logger.error(f"Failed to parse JSON payload: {str(e)}")
                return {"error": "Invalid JSON payload"}, 400

            # Validate payload structure
            event_type = payload.get("eventType")
            user_id = payload.get("userId")

            if not event_type:
                self.logger.error("Missing eventType in payload")
                return {"error": "eventType is required"}, 400

            if not user_id:
                self.logger.error("Missing userId in payload")
                return {"error": "userId is required"}, 400

            # Prepare event data (remove eventType and userId from event_data)
            event_data = {
                key: value for key, value in payload.items()
                if key not in ["eventType", "userId"]
            }

            self.logger.info(
                f"Processing quest completion check - Event: {event_type}, User: {user_id}"
            )

            # Delegate to service for processing
            result = await self.quest_service.check_quest_completion(
                event_type=event_type,
                user_id=user_id,
                event_data=event_data
            )

            # Return appropriate response based on result
            if result.get("success"):
                if result.get("quest_completed"):
                    self.logger.info(
                        f"Quest completed: {result.get('quest_details')}"
                    )
                    return {
                        "status": "completed",
                        "message": result.get("message"),
                        "quest_details": result.get("quest_details")
                    }, 200
                else:
                    self.logger.info(
                        f"Quest completion check processed but not completed: {result.get('message')}"
                    )
                    return {
                        "status": "processed",
                        "message": result.get("message")
                    }, 200
            else:
                error_msg = result.get("message", "Unknown error")
                self.logger.error(f"Quest completion check failed: {error_msg}")
                return {"error": error_msg}, 500

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_quest_completion_check: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500

    async def handle_initialize_user_quests(self, request, user_id: str) -> tuple[Dict[str, Any], int]:
        """
        Handle request to initialize user daily quests.

        Creates user_quest records for all available daily quests for the user.
        This should be called when a user first accesses their daily quests page.

        Args:
            request: The HTTP request object
            user_id: The unique identifier of the user

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            self.logger.info(f"Received request to initialize daily quests for user: {user_id}")

            # Validate user_id
            if not user_id or not user_id.strip():
                self.logger.error("Missing or invalid user_id")
                return {"error": "user_id is required"}, 400

            # Delegate to service
            result = await self.quest_service.initialize_user_daily_quests(user_id)

            if result.get("success"):
                self.logger.info(
                    f"Initialized {result.get('quests_initialized')} quests for user: {user_id}"
                )
                return {
                    "status": "success",
                    "message": result.get("message"),
                    "quests_initialized": result.get("quests_initialized")
                }, 200
            else:
                error_msg = result.get("message", "Failed to initialize user quests")
                self.logger.error(f"Quest initialization failed: {error_msg}")
                return {"error": error_msg}, 500

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_initialize_user_quests: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500

    async def handle_get_user_quests_with_details(self, request, user_id: str) -> tuple[Dict[str, Any], int]:
        """
        Handle request to retrieve user quests with full quest details.

        Returns user quest progress along with quest definitions including
        rewards, descriptions, and other metadata.

        Args:
            request: The HTTP request object
            user_id: The unique identifier of the user

        Returns:
            Tuple of (response_dict, status_code)
        """
        try:
            self.logger.info(f"Received request to get user quests with details for: {user_id}")

            # Validate user_id
            if not user_id or not user_id.strip():
                self.logger.error("Missing or invalid user_id")
                return {"error": "user_id is required"}, 400

            # Delegate to service
            user_quests = await self.quest_service.get_user_daily_quests_with_details(user_id)

            self.logger.info(
                f"Retrieved {len(user_quests)} user quests with details for: {user_id}"
            )

            return {
                "status": "success",
                "data": user_quests,
                "count": len(user_quests)
            }, 200

        except Exception as e:
            self.logger.error(
                f"Unexpected error in handle_get_user_quests_with_details: {str(e)}",
                exc_info=True
            )
            return {"error": "Internal server error"}, 500
