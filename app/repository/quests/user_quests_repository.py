# app/repository/quests/user_quests_repository.py
"""
Repository class for UserQuest database operations.

Handles CRUD operations and business logic for user quests.
"""

from typing import Optional, List
from datetime import datetime
from sqlalchemy import text
from app.utils.db_utils import fetch_one, fetch_all
from app.config.datasource_config import SessionLocal


class UserQuestRepository:
    """
    Repository class for UserQuest database operations.

    Handles CRUD operations for user quests including
    retrieval, creation, status updates, and completion tracking.
    """

    async def find_user_quest_by_id(
        self,
        user_quest_id: str
    ) -> Optional[dict]:
        """
        Retrieves a user quest by its unique identifier.

        Args:
            user_quest_id: The unique identifier of the user quest to retrieve.

        Returns:
            The user quest as a dict if found, otherwise None.
        """
        query = """
            SELECT * FROM user_quests
            WHERE user_quest_id = :user_quest_id
        """
        result = await fetch_one(query, {"user_quest_id": user_quest_id})
        return dict(result) if result else None

    async def find_user_quest_by_owner_and_daily_quest(
        self,
        owner_id: str,
        daily_quest_id: str
    ) -> Optional[dict]:
        """
        Retrieves a user quest by owner and daily quest ID.

        Args:
            owner_id: The unique identifier of the quest owner.
            daily_quest_id: The unique identifier of the daily quest.

        Returns:
            The user quest as a dict if found, otherwise None.
        """
        query = """
            SELECT * FROM user_quests
            WHERE owner_id = :owner_id AND daily_quest_id = :daily_quest_id
        """
        result = await fetch_one(query, {"owner_id": owner_id, "daily_quest_id": daily_quest_id})
        return dict(result) if result else None

    async def find_user_quests_by_owner(
        self,
        owner_id: str
    ) -> List[dict]:
        """
        Retrieves all user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            A list of user quests as dicts.
        """
        query = """
            SELECT * FROM user_quests
            WHERE owner_id = :owner_id
            ORDER BY created_at DESC
        """
        results = await fetch_all(query, {"owner_id": owner_id})
        return [dict(row) for row in results] if results else []

    async def find_user_quests_by_status(
        self,
        owner_id: str,
        status: str
    ) -> List[dict]:
        """
        Retrieves all user quests for a specific owner filtered by status.

        Args:
            owner_id: The unique identifier of the quest owner.
            status: The status to filter by (pending, complete, claimed, expired).

        Returns:
            A list of user quests matching the status as dicts.
        """
        query = """
            SELECT * FROM user_quests
            WHERE owner_id = :owner_id AND status = :status
            ORDER BY created_at DESC
        """
        results = await fetch_all(query, {"owner_id": owner_id, "status": status})
        return [dict(row) for row in results] if results else []

    async def find_pending_user_quests(
        self,
        owner_id: str
    ) -> List[dict]:
        """
        Retrieves all pending user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            A list of pending user quests as dicts.
        """
        return await self.find_user_quests_by_status(owner_id, "pending")

    async def find_complete_user_quests(
        self,
        owner_id: str
    ) -> List[dict]:
        """
        Retrieves all complete (but not yet claimed) user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            A list of complete user quests as dicts.
        """
        return await self.find_user_quests_by_status(owner_id, "complete")

    async def find_claimed_user_quests(
        self,
        owner_id: str
    ) -> List[dict]:
        """
        Retrieves all claimed user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            A list of claimed user quests as dicts.
        """
        return await self.find_user_quests_by_status(owner_id, "claimed")

    async def find_expired_user_quests(
        self,
        owner_id: str
    ) -> List[dict]:
        """
        Retrieves all expired user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            A list of expired user quests as dicts.
        """
        return await self.find_user_quests_by_status(owner_id, "expired")

    async def create_user_quest(
        self,
        owner_id: str,
        daily_quest_id: str,
        status: str = "pending",
        expires_at: Optional[datetime] = None
    ) -> Optional[dict]:
        """
        Creates a new user quest.

        Args:
            owner_id: The UUID of the quest owner.
            daily_quest_id: The UUID of the daily quest.
            status: The initial status of the quest (default: "pending").
            expires_at: Optional expiration timestamp for the quest.

        Returns:
            The created user quest as a dict if successful, otherwise None.
        """
        query = """
            INSERT INTO user_quests (
                owner_id, daily_quest_id, status, expires_at
            )
            VALUES (
                :owner_id, :daily_quest_id, :status, :expires_at
            )
            RETURNING *
        """

        params = {
            "owner_id": owner_id,
            "daily_quest_id": daily_quest_id,
            "status": status,
            "expires_at": expires_at
        }

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            created_quest = result.mappings().first()
            return dict(created_quest) if created_quest else None

    async def update_user_quest(
        self,
        user_quest_id: str,
        **updates
    ) -> Optional[dict]:
        """
        Updates a user quest with new values.

        Args:
            user_quest_id: The unique identifier of the user quest.
            **updates: Key-value pairs of fields to update (e.g., status='complete').

        Returns:
            The updated user quest if found, otherwise None.
        """
        if not updates:
            return await self.find_user_quest_by_id(user_quest_id)

        # Build SET clause dynamically
        set_clauses = [f"{key} = :{key}" for key in updates.keys()]
        set_clause = ", ".join(set_clauses)

        query = f"""
            UPDATE user_quests
            SET {set_clause}
            WHERE user_quest_id = :user_quest_id
            RETURNING *
        """

        params = {**updates, "user_quest_id": user_quest_id}

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            updated_quest = result.mappings().first()
            return dict(updated_quest) if updated_quest else None

    async def complete_user_quest(
        self,
        user_quest_id: str,
        completed_at: Optional[datetime] = None
    ) -> Optional[dict]:
        """
        Marks a user quest as complete and sets the completion timestamp.

        Args:
            user_quest_id: The unique identifier of the user quest.
            completed_at: The completion timestamp (default: current time).

        Returns:
            The updated user quest if found, otherwise None.
        """
        if completed_at is None:
            # Use database NOW() function for consistency
            query = """
                UPDATE user_quests
                SET status = 'complete', completed_at = NOW()
                WHERE user_quest_id = :user_quest_id
                RETURNING *
            """
            params = {"user_quest_id": user_quest_id}
        else:
            query = """
                UPDATE user_quests
                SET status = 'complete', completed_at = :completed_at
                WHERE user_quest_id = :user_quest_id
                RETURNING *
            """
            params = {"user_quest_id": user_quest_id, "completed_at": completed_at}

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            updated_quest = result.mappings().first()
            return dict(updated_quest) if updated_quest else None

    async def claim_user_quest(
        self,
        user_quest_id: str
    ) -> Optional[dict]:
        """
        Marks a user quest as claimed (rewards have been given to user).

        Args:
            user_quest_id: The unique identifier of the user quest.

        Returns:
            The updated user quest if found, otherwise None.
        """
        return await self.update_user_quest(user_quest_id, status="claimed")

    async def expire_user_quest(
        self,
        user_quest_id: str
    ) -> Optional[dict]:
        """
        Marks a user quest as expired.

        Args:
            user_quest_id: The unique identifier of the user quest.

        Returns:
            The updated user quest if found, otherwise None.
        """
        return await self.update_user_quest(user_quest_id, status="expired")

    async def expire_pending_quests_by_owner(
        self,
        owner_id: str
    ) -> int:
        """
        Marks all pending user quests for an owner as expired.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            The number of quests expired.
        """
        query = """
            UPDATE user_quests
            SET status = 'expired'
            WHERE owner_id = :owner_id AND status = 'pending'
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query), {"owner_id": owner_id})
            await session.commit()
            return result.rowcount if hasattr(result, 'rowcount') else 0

    async def delete_user_quest(
        self,
        user_quest_id: str
    ) -> bool:
        """
        Deletes a user quest by its unique identifier.

        Args:
            user_quest_id: The unique identifier of the user quest to delete.

        Returns:
            True if the quest was deleted, False otherwise.
        """
        query = """
            DELETE FROM user_quests
            WHERE user_quest_id = :user_quest_id
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query), {"user_quest_id": user_quest_id})
            await session.commit()
            return result.rowcount > 0 if hasattr(result, 'rowcount') else False

    async def delete_user_quests_by_owner(
        self,
        owner_id: str
    ) -> int:
        """
        Deletes all user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            The number of quests deleted.
        """
        query = """
            DELETE FROM user_quests
            WHERE owner_id = :owner_id
        """

        async with SessionLocal() as session:
            result = await session.execute(text(query), {"owner_id": owner_id})
            await session.commit()
            return result.rowcount if hasattr(result, 'rowcount') else 0

    async def count_user_quests_by_owner(
        self,
        owner_id: str
    ) -> int:
        """
        Counts the number of user quests for a specific owner.

        Args:
            owner_id: The unique identifier of the quest owner.

        Returns:
            The count of user quests for the owner.
        """
        query = """
            SELECT COUNT(*) as count FROM user_quests
            WHERE owner_id = :owner_id
        """
        result = await fetch_one(query, {"owner_id": owner_id})
        return result["count"] if result else 0

    async def count_user_quests_by_status(
        self,
        owner_id: str,
        status: str
    ) -> int:
        """
        Counts the number of user quests for a specific owner by status.

        Args:
            owner_id: The unique identifier of the quest owner.
            status: The status to filter by (pending, complete, claimed, expired).

        Returns:
            The count of user quests matching the status.
        """
        query = """
            SELECT COUNT(*) as count FROM user_quests
            WHERE owner_id = :owner_id AND status = :status
        """
        result = await fetch_one(query, {"owner_id": owner_id, "status": status})
        return result["count"] if result else 0

    async def count_all_user_quests(self) -> int:
        """
        Counts the total number of user quests.

        Returns:
            The count of all user quests.
        """
        query = """
            SELECT COUNT(*) as count FROM user_quests
        """
        result = await fetch_one(query)
        return result["count"] if result else 0

