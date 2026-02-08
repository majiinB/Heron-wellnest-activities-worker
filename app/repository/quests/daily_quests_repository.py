# app/repository/quests/daily_quests_repository.py
"""
Repository class for DailyQuest database operations.

Handles CRUD operations and business logic for daily quests.
"""

from typing import Optional, List
from sqlalchemy import text
from app.utils.db_utils import fetch_one, fetch_all
from app.config.datasource_config import SessionLocal


class DailyQuestRepository:
    """
    Repository class for DailyQuest database operations.

    Handles CRUD operations for daily quests including
    retrieval, creation, and management of both global and personalized quests.
    """

    async def find_daily_quest_by_id(
        self,
        daily_quest_id: str
    ) -> Optional[dict]:
        """
        Retrieves a daily quest by its unique identifier.

        Args:
            daily_quest_id: The unique identifier of the daily quest to retrieve.

        Returns:
            The daily quest as a dict if found, otherwise None.
        """
        query = """
            SELECT dq.*, qd.name as quest_name, qd.description as quest_description,
                   qd.reward_money, qd.reward_experience, qd.hunger_recovery, qd.reward_food_id
            FROM daily_quests dq
            LEFT JOIN quest_definitions qd ON dq.quest_definition_id = qd.quest_definition_id
            WHERE dq.daily_quest_id = :daily_quest_id
        """
        result = await fetch_one(query, {"daily_quest_id": daily_quest_id})
        return dict(result) if result else None

    async def find_global_daily_quests(self) -> List[dict]:
        """
        Retrieves all global daily quests (not personalized to specific users).

        Returns:
            A list of global daily quests as dicts.
        """
        query = """
            SELECT dq.*, qd.name as quest_name, qd.description as quest_description,
                   qd.reward_money, qd.reward_experience, qd.hunger_recovery, qd.reward_food_id
            FROM daily_quests dq
            LEFT JOIN quest_definitions qd ON dq.quest_definition_id = qd.quest_definition_id
            WHERE dq.scope = 'global'
            ORDER BY dq.timestamp DESC
        """
        results = await fetch_all(query)
        return [dict(row) for row in results] if results else []

    async def find_personalized_daily_quests(
        self,
        user_id: str
    ) -> List[dict]:
        """
        Retrieves all personalized daily quests for a specific user.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            A list of personalized daily quests for the user as dicts.
        """
        query = """
            SELECT dq.*, qd.name as quest_name, qd.description as quest_description,
                   qd.reward_money, qd.reward_experience, qd.hunger_recovery, qd.reward_food_id
            FROM daily_quests dq
            LEFT JOIN quest_definitions qd ON dq.quest_definition_id = qd.quest_definition_id
            WHERE dq.scope = 'personalized' AND dq.target_user_id = :user_id
            ORDER BY dq.timestamp DESC
        """
        result = await fetch_all(query, {"user_id": user_id})
        return [dict(row) for row in result] if result else []

    async def find_all_daily_quests_for_user(
        self,
        user_id: str
    ) -> List[dict]:
        """
        Retrieves all daily quests available to a user (both global and personalized).

        Args:
            user_id: The unique identifier of the user.

        Returns:
            A list of all daily quests available to the user as dicts.
        """
        query = """
            SELECT dq.*, qd.name as quest_name, qd.description as quest_description,
                   qd.reward_money, qd.reward_experience, qd.hunger_recovery, qd.reward_food_id
            FROM daily_quests dq
            LEFT JOIN quest_definitions qd ON dq.quest_definition_id = qd.quest_definition_id
            WHERE dq.scope = 'global' 
               OR (dq.scope = 'personalized' AND dq.target_user_id = :user_id)
            ORDER BY dq.timestamp DESC
        """
        result = await fetch_all(query, {"user_id": user_id})
        return [dict(row) for row in result] if result else []

    async def find_daily_quests_by_definition(
        self,
        quest_definition_id: str
    ) -> List[dict]:
        """
        Retrieves all daily quests for a specific quest definition.

        Args:
            quest_definition_id: The unique identifier of the quest definition.

        Returns:
            A list of daily quests for the specified quest definition as dicts.
        """
        query = """
            SELECT dq.*, qd.name as quest_name, qd.description as quest_description,
                   qd.reward_money, qd.reward_experience, qd.hunger_recovery, qd.reward_food_id
            FROM daily_quests dq
            LEFT JOIN quest_definitions qd ON dq.quest_definition_id = qd.quest_definition_id
            WHERE dq.quest_definition_id = :quest_definition_id
            ORDER BY dq.timestamp DESC
        """
        result = await fetch_all(query, {"quest_definition_id": quest_definition_id})
        return [dict(row) for row in result] if result else []

    async def create_global_daily_quest(
        self,
        quest_definition_id: str
    ) -> Optional[dict]:
        """
        Creates a new global daily quest.

        Args:
            quest_definition_id: The UUID of the quest definition to use.

        Returns:
            The created daily quest as a dict if successful, otherwise None.
        """
        query = """
            INSERT INTO daily_quests (
                quest_definition_id, scope, target_user_id
            )
            VALUES (
                :quest_definition_id, 'global', NULL
            )
            RETURNING *
        """

        params = {
            "quest_definition_id": quest_definition_id
        }

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            created_quest = result.mappings().first()
            return dict(created_quest) if created_quest else None

    async def create_personalized_daily_quest(
        self,
        quest_definition_id: str,
        target_user_id: str
    ) -> Optional[dict]:
        """
        Creates a new personalized daily quest for a specific user.

        Args:
            quest_definition_id: The UUID of the quest definition to use.
            target_user_id: The UUID of the target user.

        Returns:
            The created daily quest as a dict if successful, otherwise None.
        """
        query = """
            INSERT INTO daily_quests (
                quest_definition_id, scope, target_user_id
            )
            VALUES (
                :quest_definition_id, 'personalized', :target_user_id
            )
            RETURNING *
        """

        params = {
            "quest_definition_id": quest_definition_id,
            "target_user_id": target_user_id
        }

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            created_quest = result.mappings().first()
            return dict(created_quest) if created_quest else None

    async def delete_daily_quest(
        self,
        daily_quest_id: str
    ) -> bool:
        """
        Deletes a daily quest by its unique identifier.

        Args:
            daily_quest_id: The unique identifier of the daily quest to delete.

        Returns:
            True if the quest was deleted, False otherwise.
        """
        query = """
            DELETE FROM daily_quests
            WHERE daily_quest_id = :daily_quest_id
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query), {"daily_quest_id": daily_quest_id})
            await session.commit()
            return result.rowcount > 0

    async def delete_all_global_daily_quests(self) -> int:
        """
        Deletes all global daily quests.

        Returns:
            The number of quests deleted.
        """
        query = """
            DELETE FROM daily_quests
            WHERE scope = 'global'
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query))
            await session.commit()
            return result.rowcount

    async def delete_personalized_daily_quests_for_user(
        self,
        user_id: str
    ) -> int:
        """
        Deletes all personalized daily quests for a specific user.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            The number of quests deleted.
        """
        query = """
            DELETE FROM daily_quests
            WHERE scope = 'personalized' AND target_user_id = :user_id
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query), {"user_id": user_id})
            await session.commit()
            return result.rowcount

    async def count_global_daily_quests(self) -> int:
        """
        Counts the number of global daily quests.

        Returns:
            The count of global daily quests.
        """
        query = """
            SELECT COUNT(*) as count FROM daily_quests
            WHERE scope = 'global'
        """
        result = await fetch_one(query)
        return result["count"] if result else 0

    async def count_personalized_daily_quests_for_user(
        self,
        user_id: str
    ) -> int:
        """
        Counts the number of personalized daily quests for a specific user.

        Args:
            user_id: The unique identifier of the user.

        Returns:
            The count of personalized daily quests for the user.
        """
        query = """
            SELECT COUNT(*) as count FROM daily_quests
            WHERE scope = 'personalized' AND target_user_id = :user_id
        """
        result = await fetch_one(query, {"user_id": user_id})
        return result["count"] if result else 0

    async def count_all_daily_quests(self) -> int:
        """
        Counts the total number of daily quests.

        Returns:
            The count of all daily quests.
        """
        query = """
            SELECT COUNT(*) as count FROM daily_quests
        """
        result = await fetch_one(query)
        return result["count"] if result else 0

