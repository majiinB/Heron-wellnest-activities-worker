from fastapi import APIRouter, Request
from app.controller.quests_controller import QuestController

router = APIRouter()
quest_controller = QuestController()


@router.post("/cron/assign-daily-quests")
async def assign_daily_quests(request: Request):
    """
    Endpoint to assign daily quests, triggered by cron job (Google Cloud Scheduler).

    This endpoint should be called once per day to randomly select and assign
    global daily quests for all users.

    Args:
        request: The FastAPI Request object from the cron job

    Returns:
        JSON response with status, message, and assigned quest details
    """
    response_dict, status_code = await quest_controller.handle_daily_quest_assignment(request)
    return response_dict, status_code


@router.get("/quests/daily/{user_id}")
async def get_daily_quests(request: Request, user_id: str):
    """
    Endpoint to retrieve daily quests for a specific user.

    Returns both global quests and personalized quests available to the user.

    Args:
        request: The FastAPI Request object
        user_id: The unique identifier of the user

    Returns:
        JSON response with list of daily quests
    """
    response_dict, status_code = await quest_controller.handle_get_daily_quests(request, user_id)
    return response_dict, status_code


@router.post("/quests/personalized")
async def create_personalized_quest(request: Request):
    """
    Endpoint to create a personalized quest for a specific user.

    Expected request body:
    {
        "user_id": "uuid",
        "quest_definition_id": "uuid"
    }

    Args:
        request: The FastAPI Request object containing user_id and quest_definition_id

    Returns:
        JSON response with created personalized quest details
    """
    response_dict, status_code = await quest_controller.handle_create_personalized_quest(request)
    return response_dict, status_code


@router.post("/pubsub/quest-completion")
async def check_quest_completion(request: Request):
    """
    Endpoint to receive Pub/Sub messages for quest completion checking.

    This endpoint receives activity events (e.g., journal created, gratitude added)
    and checks if the user completed any related daily quests.

    Expected Pub/Sub message format:
    {
        "message": {
            "data": "base64-encoded-json",
            "messageId": "...",
            "publishTime": "..."
        }
    }

    Expected decoded payload:
    {
        "eventType": "JOURNAL_ENTRY_CREATED",
        "userId": "uuid",
        "journalId": "uuid",
        "timestamp": "ISO-8601 timestamp"
    }

    Args:
        request: The FastAPI Request object containing the Pub/Sub message

    Returns:
        JSON response with quest completion status
    """
    response_dict, status_code = await quest_controller.handle_quest_completion_check(request)
    return response_dict, status_code


@router.post("/quests/initialize/{user_id}")
async def initialize_user_quests(request: Request, user_id: str):
    """
    Endpoint to initialize user quest records for daily quests.

    Creates user_quest entries for all available daily quests for the user.
    Should be called when a user first accesses their daily quests page.

    Args:
        request: The FastAPI Request object
        user_id: The unique identifier of the user

    Returns:
        JSON response with initialization status and count
    """
    response_dict, status_code = await quest_controller.handle_initialize_user_quests(request, user_id)
    return response_dict, status_code


@router.get("/quests/user/{user_id}/details")
async def get_user_quests_with_details(request: Request, user_id: str):
    """
    Endpoint to retrieve user quests with complete quest definition details.

    Returns user quest progress along with quest definitions including
    rewards, descriptions, system messages, and other metadata.

    Args:
        request: The FastAPI Request object
        user_id: The unique identifier of the user

    Returns:
        JSON response with user quests and enriched quest details
    """
    response_dict, status_code = await quest_controller.handle_get_user_quests_with_details(request, user_id)
    return response_dict, status_code

