# app/repository/activities/journal_repository.py
"""
Repository class for JournalEntry database operations.

Handles CRUD operations and business logic for journal entries.
"""

from typing import Optional, List
from sqlalchemy import text
from app.utils.db_utils import fetch_one, fetch_all
from app.config.datasource_config import SessionLocal


class JournalRepository:
    """
    Repository class for JournalEntry database operations.

    Handles CRUD operations for journal entries including
    retrieval, creation, update, and soft deletion of journal entries.
    """

    async def find_journal_by_id(
        self,
        journal_id: str,
        user_id: str
    ) -> Optional[dict]:
        """
        Retrieves a journal entry by its unique identifier.

        Args:
            journal_id: The unique identifier of the journal entry to retrieve.
            user_id: The unique identifier of the user who owns the journal entry.

        Returns:
            The journal entry as a dict if found, otherwise None.
        """
        query = """
            SELECT * FROM journal_entries
            WHERE journal_id = :journal_id 
              AND user_id = :user_id 
              AND is_deleted = false
        """
        result = await fetch_one(query, {"journal_id": journal_id, "user_id": user_id})
        return dict(result) if result else None

    async def find_all_journals_by_user(
        self,
        user_id: str,
        include_deleted: bool = False
    ) -> List[dict]:
        """
        Retrieves all journal entries for a specific user.

        Args:
            user_id: The unique identifier of the user.
            include_deleted: Whether to include soft-deleted entries. Defaults to False.

        Returns:
            A list of journal entries as dicts.
        """
        if include_deleted:
            query = """
                SELECT * FROM journal_entries
                WHERE user_id = :user_id
                ORDER BY created_at DESC
            """
        else:
            query = """
                SELECT * FROM journal_entries
                WHERE user_id = :user_id 
                  AND is_deleted = false
                ORDER BY created_at DESC
            """

        results = await fetch_all(query, {"user_id": user_id})
        return [dict(row) for row in results] if results else []

    async def find_journals_by_user_paginated(
        self,
        user_id: str,
        limit: int = 10,
        offset: int = 0,
        include_deleted: bool = False
    ) -> List[dict]:
        """
        Retrieves journal entries for a user with pagination.

        Args:
            user_id: The unique identifier of the user.
            limit: Maximum number of entries to return.
            offset: Number of entries to skip.
            include_deleted: Whether to include soft-deleted entries. Defaults to False.

        Returns:
            A list of journal entries as dicts.
        """
        if include_deleted:
            query = """
                SELECT * FROM journal_entries
                WHERE user_id = :user_id
                ORDER BY created_at DESC
                LIMIT :limit OFFSET :offset
            """
        else:
            query = """
                SELECT * FROM journal_entries
                WHERE user_id = :user_id 
                  AND is_deleted = false
                ORDER BY created_at DESC
                LIMIT :limit OFFSET :offset
            """

        params = {"user_id": user_id, "limit": limit, "offset": offset}
        results = await fetch_all(query, params)
        return [dict(row) for row in results] if results else []

    async def create_journal(
        self,
        user_id: str,
        title_encrypted: dict,
        content_encrypted: dict,
        wellness_state: Optional[dict] = None
    ) -> Optional[dict]:
        """
        Creates a new journal entry.

        Args:
            user_id: The UUID of the user creating the journal.
            title_encrypted: The encrypted title as a JSONB dict.
            content_encrypted: The encrypted content as a JSONB dict.
            wellness_state: Optional wellness state data as a dict.

        Returns:
            The created journal entry as a dict if successful, otherwise None.
        """
        query = """
            INSERT INTO journal_entries (
                user_id, title_encrypted, content_encrypted, wellness_state
            )
            VALUES (
                :user_id, :title_encrypted, :content_encrypted, :wellness_state
            )
            RETURNING *
        """

        params = {
            "user_id": user_id,
            "title_encrypted": title_encrypted,
            "content_encrypted": content_encrypted,
            "wellness_state": wellness_state
        }

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            created_journal = result.mappings().first()
            return dict(created_journal) if created_journal else None

    async def update_journal(
        self,
        journal_id: str,
        user_id: str,
        **updates
    ) -> Optional[dict]:
        """
        Updates a journal entry with new values.

        Args:
            journal_id: The unique identifier of the journal entry.
            user_id: The unique identifier of the user who owns the journal.
            **updates: Key-value pairs of fields to update (e.g., title_encrypted={...}).

        Returns:
            The updated journal entry if found, otherwise None.

        Remarks:
            Updates the updated_at timestamp automatically.
        """
        if not updates:
            return await self.find_journal_by_id(journal_id, user_id)

        # Build SET clause dynamically
        set_clauses = [f"{key} = :{key}" for key in updates.keys()]
        set_clauses.append("updated_at = NOW()")
        set_clause = ", ".join(set_clauses)

        query = f"""
            UPDATE journal_entries
            SET {set_clause}
            WHERE journal_id = :journal_id 
              AND user_id = :user_id 
              AND is_deleted = false
            RETURNING *
        """

        params = {**updates, "journal_id": journal_id, "user_id": user_id}

        async with SessionLocal() as session:
            result = await session.execute(text(query), params)
            await session.commit()
            updated_journal = result.mappings().first()
            return dict(updated_journal) if updated_journal else None

    async def soft_delete_journal(
        self,
        journal_id: str,
        user_id: str
    ) -> bool:
        """
        Soft deletes a journal entry by setting is_deleted to true.

        Args:
            journal_id: The unique identifier of the journal entry to delete.
            user_id: The unique identifier of the user who owns the journal.

        Returns:
            True if the journal was soft deleted, False otherwise.
        """
        query = """
            UPDATE journal_entries
            SET is_deleted = true, updated_at = NOW()
            WHERE journal_id = :journal_id 
              AND user_id = :user_id 
              AND is_deleted = false
        """

        async with SessionLocal() as session:
            result = await session.execute(
                text(query),
                {"journal_id": journal_id, "user_id": user_id}
            )
            await session.commit()
            return result.rowcount > 0

    async def restore_journal(
        self,
        journal_id: str,
        user_id: str
    ) -> bool:
        """
        Restores a soft-deleted journal entry.

        Args:
            journal_id: The unique identifier of the journal entry to restore.
            user_id: The unique identifier of the user who owns the journal.

        Returns:
            True if the journal was restored, False otherwise.
        """
        query = """
            UPDATE journal_entries
            SET is_deleted = false, updated_at = NOW()
            WHERE journal_id = :journal_id 
              AND user_id = :user_id 
              AND is_deleted = true
        """

        async with SessionLocal() as session:
            result = await session.execute(
                text(query),
                {"journal_id": journal_id, "user_id": user_id}
            )
            await session.commit()
            return result.rowcount > 0

    async def hard_delete_journal(
        self,
        journal_id: str,
        user_id: str
    ) -> bool:
        """
        Permanently deletes a journal entry from the database.

        Args:
            journal_id: The unique identifier of the journal entry to delete.
            user_id: The unique identifier of the user who owns the journal.

        Returns:
            True if the journal was deleted, False otherwise.
        """
        query = """
            DELETE FROM journal_entries
            WHERE journal_id = :journal_id AND user_id = :user_id
        """

        async with SessionLocal() as session:
            result = await session.execute(
                text(query),
                {"journal_id": journal_id, "user_id": user_id}
            )
            await session.commit()
            return result.rowcount > 0

    async def count_user_journals(
        self,
        user_id: str,
        include_deleted: bool = False
    ) -> int:
        """
        Counts the number of journal entries for a specific user.

        Args:
            user_id: The unique identifier of the user whose journals are to be counted.
            include_deleted: Whether to include soft-deleted entries. Defaults to False.

        Returns:
            The count of journal entries for the specified user.
        """
        if include_deleted:
            query = """
                SELECT COUNT(*) as count FROM journal_entries
                WHERE user_id = :user_id
            """
        else:
            query = """
                SELECT COUNT(*) as count FROM journal_entries
                WHERE user_id = :user_id AND is_deleted = false
            """

        result = await fetch_one(query, {"user_id": user_id})
        return result["count"] if result else 0

    async def find_recent_journals(
        self,
        user_id: str,
        days: int = 7
    ) -> List[dict]:
        """
        Retrieves journal entries created within the last N days for a user.

        Args:
            user_id: The unique identifier of the user.
            days: Number of days to look back. Defaults to 7.

        Returns:
            A list of recent journal entries as dicts.
        """
        query = """
            SELECT * FROM journal_entries
            WHERE user_id = :user_id 
              AND is_deleted = false
              AND created_at >= NOW() - INTERVAL ':days days'
            ORDER BY created_at DESC
        """

        results = await fetch_all(query, {"user_id": user_id, "days": days})
        return [dict(row) for row in results] if results else []

