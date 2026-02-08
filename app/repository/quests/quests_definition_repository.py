# app/repository/quests/quests_definition_repository.py
"""
Repository class for QuestDefinition database operations.

Handles CRUD operations and business logic for quest definitions.
"""

from typing import Optional, List
from sqlalchemy import text
from app.utils.db_utils import fetch_one, fetch_all
from app.config.datasource_config import SessionLocal


class QuestDefinitionRepository:
    """
    Repository class for QuestDefinition database operations.

    Handles CRUD operations for quest definitions including
    retrieval, creation, updates, and status management.
    """

    async def find_quest_by_id(
        self,
        quest_definition_id: str
    ) -> Optional[dict]:
        """
        Retrieves a quest definition by its unique identifier.

        Args:
            quest_definition_id: The unique identifier of the quest definition to retrieve.

        Returns:
            The quest definition as a dict if found, otherwise None.
        """
        query = """
            SELECT * FROM quest_definitions
            WHERE quest_definition_id = :quest_definition_id
        """
        result = await fetch_one(query, {"quest_definition_id": quest_definition_id})
        return dict(result) if result else None

    async def find_quest_by_name(
        self,
        name: str
    ) -> Optional[dict]:
        """
        Retrieves a quest definition by its unique name.

        Args:
            name: The unique name of the quest definition to retrieve.

        Returns:
            The quest definition as a dict if found, otherwise None.
        """
        query = """
            SELECT * FROM quest_definitions
            WHERE name = :name
        """
        result = await fetch_one(query, {"name": name})
        return dict(result) if result else None

    async def find_all_active_quests(self) -> List[dict]:
        """
        Retrieves all active quest definitions.

        Returns:
            A list of active quest definitions as dicts.
        """
        query = """
            SELECT * FROM quest_definitions
            WHERE is_active = true
            ORDER BY created_at DESC
        """
        results = await fetch_all(query)
        return [dict(row) for row in results] if results else []

    async def find_all_quests(self) -> List[dict]:
        """
        Retrieves all quest definitions.

        Returns:
            A list of all quest definitions as dicts.
        """
        query = """
            SELECT * FROM quest_definitions
            ORDER BY created_at DESC
        """
        results = await fetch_all(query)
        return [dict(row) for row in results] if results else []

    async def create_quest(
        self,
        name: str,
        reward_food_id: str,
        description: Optional[str] = None,
        reward_money: int = 1,
        reward_experience: int = 10,
        hunger_recovery: int = 5,
        is_active: bool = True
    ) -> Optional[dict]:
        """
        Creates a new quest definition.

        Args:
            name: The unique name of the quest.
            reward_food_id: The UUID of the reward food item.
            description: Optional description of the quest.
            reward_money: Amount of money rewarded (default: 1).
            reward_experience: Amount of experience rewarded (default: 10).
            hunger_recovery: Amount of hunger recovered (default: 5).
            is_active: Whether the quest is active (default: True).

        Returns:
            The created quest definition as a dict if successful, otherwise None.
        """
        query = """
            INSERT INTO quest_definitions (
                name, description, reward_money, reward_experience,
                hunger_recovery, reward_food_id, is_active
            )
            VALUES (
                :name, :description, :reward_money, :reward_experience,
                :hunger_recovery, :reward_food_id, :is_active
            )
            RETURNING *
        """

        params = {
            "name": name,
            "description": description,
            "reward_money": reward_money,
            "reward_experience": reward_experience,
            "hunger_recovery": hunger_recovery,
            "reward_food_id": reward_food_id,
            "is_active": is_active
        }

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            created_quest = result.mappings().first()
            return dict(created_quest) if created_quest else None

    async def update_quest(
        self,
        quest_definition_id: str,
        **updates
    ) -> Optional[dict]:
        """
        Updates a quest definition with new values.

        Args:
            quest_definition_id: The unique identifier of the quest definition.
            **updates: Key-value pairs of fields to update (e.g., is_active=False).

        Returns:
            The updated quest definition if found, otherwise None.
        """
        if not updates:
            return await self.find_quest_by_id(quest_definition_id)

        # Build SET clause dynamically
        set_clauses = [f"{key} = :{key}" for key in updates.keys()]
        set_clause = ", ".join(set_clauses)

        query = f"""
            UPDATE quest_definitions
            SET {set_clause}
            WHERE quest_definition_id = :quest_definition_id
            RETURNING *
        """

        params = {**updates, "quest_definition_id": quest_definition_id}

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            updated_quest = result.mappings().first()
            return dict(updated_quest) if updated_quest else None

    async def deactivate_quest(
        self,
        quest_definition_id: str
    ) -> Optional[dict]:
        """
        Deactivates a quest definition by setting is_active to False.

        Args:
            quest_definition_id: The unique identifier of the quest definition.

        Returns:
            The updated quest definition if found, otherwise None.
        """
        return await self.update_quest(quest_definition_id, is_active=False)

    async def activate_quest(
        self,
        quest_definition_id: str
    ) -> Optional[dict]:
        """
        Activates a quest definition by setting is_active to True.

        Args:
            quest_definition_id: The unique identifier of the quest definition.

        Returns:
            The updated quest definition if found, otherwise None.
        """
        return await self.update_quest(quest_definition_id, is_active=True)

    async def count_active_quests(self) -> int:
        """
        Counts the number of active quest definitions.

        Returns:
            The count of active quest definitions.
        """
        query = """
            SELECT COUNT(*) as count FROM quest_definitions
            WHERE is_active = true
        """
        result = await fetch_one(query)
        return result["count"] if result else 0

    async def count_all_quests(self) -> int:
        """
        Counts the total number of quest definitions.

        Returns:
            The count of all quest definitions.
        """
        query = """
            SELECT COUNT(*) as count FROM quest_definitions
        """
        result = await fetch_one(query)
        return result["count"] if result else 0

