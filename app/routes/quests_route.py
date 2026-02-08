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

