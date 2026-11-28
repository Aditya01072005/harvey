
"""SQLite storage for local multi-product sales intelligence."""

import json
import uuid
from contextlib import asynccontextmanager
import aiosqlite

from sellbird.state import StateManager


class LocalStore:

    def __init__(self, db_path: str | None = None):
        self.state = StateManager(db_path=db_path)

    async def init_db(self):
        await self.state.init_db()

    @asynccontextmanager
    async def _connect(self):
        async with self.state._connect() as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON")
            yield db

    @staticmethod
    def _new_id():
        return str(uuid.uuid4())

    @staticmethod
    def _decode(row):
        if row is None:
            return None

        data = dict(row)

        for key in list(data):
            if key.endswith("_json"):
                data[key[:-5]] = json.loads(data.pop(key))

        return data

    async def _fetch_one(self, query, params=()):
        async with self._connect() as db:
            async with db.execute(query, params) as cursor:
                return self._decode(await cursor.fetchone())

    async def _fetch_all(self, query, params=()):
        async with self._connect() as db:
            async with db.execute(query, params) as cursor:
                return [
                    self._decode(row)
                    for row in await cursor.fetchall()
                ]

    async def _write(self, query, params=()):
        async with self._connect() as db:
            cursor = await db.execute(query, params)
            await db.commit()
            return cursor.rowcount

    # ----------------------------------
    # Business operations
    # ----------------------------------

    async def create_business(
        self,
        name: str,
        website: str = "",
        description: str = "",
        industry: str = "",
    ):
        if not name.strip():
            raise ValueError("Business name is required")

        business_id = self._new_id()

        await self._write(
            """
            INSERT INTO local_businesses
            (id, name, website, description, industry)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                business_id,
                name.strip(),
                website,
                description,
                industry,
            ),
        )

        return await self.get_business(business_id)

    async def get_business(self, business_id: str):
        return await self._fetch_one(
            "SELECT * FROM local_businesses WHERE id = ?",
            (business_id,),
        )

    async def list_businesses(self):
        return await self._fetch_all(
            """
            SELECT * FROM local_businesses
            ORDER BY created_at DESC
            """
        )

    async def update_business_profile(
        self, business_id: str, profile: dict
    ):
        await self._write(
            """
            UPDATE local_businesses
            SET profile_json = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (json.dumps(profile), business_id),
        )

        return await self.get_business(business_id)

    # ----------------------------------
    # Product operations
    # ----------------------------------

    async def create_product(
        self,
        business_id: str,
        name: str,
        description: str,
        pricing: str = "",
        benefits: list | None = None,
    ):
        if not name.strip() or not description.strip():
            raise ValueError(
                "Product name and description are required"
            )

        product_id = self._new_id()

        await self._write(
            """
            INSERT INTO local_products
            (id, business_id, name, description,
             pricing, benefits_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                business_id,
                name.strip(),
                description,
                pricing,
                json.dumps(benefits or []),
            ),
        )

        return await self.get_product(product_id)

    async def get_product(self, product_id: str):
        return await self._fetch_one(
            "SELECT * FROM local_products WHERE id = ?",
            (product_id,),
        )

    async def list_products(self, business_id: str):
        return await self._fetch_all(
            """
            SELECT * FROM local_products
            WHERE business_id = ?
            ORDER BY created_at DESC
            """,
            (business_id,),
        )

    # ----------------------------------
    # Product-specific ICP operations
    # ----------------------------------

    async def save_icp(self, product_id: str, profile: dict):
        await self._write(
            """
            INSERT INTO local_product_icps
            (id, product_id, profile_json)
            VALUES (?, ?, ?)
            ON CONFLICT(product_id) DO UPDATE SET
                profile_json = excluded.profile_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                self._new_id(),
                product_id,
                json.dumps(profile),
            ),
        )

        return await self.get_icp(product_id)

    async def get_icp(self, product_id: str):
        return await self._fetch_one(
            """
            SELECT * FROM local_product_icps
            WHERE product_id = ?
            """,
            (product_id,),
        )

    # ----------------------------------
    # Product-specific prospect operations
    # ----------------------------------

    async def create_prospect(
        self,
        product_id: str,
        company_name: str,
        website: str = "",
        contact_name: str = "",
        contact_title: str = "",
        contact_email: str = "",
        source_text: str = "",
        source_url: str = "",
    ):
        if not company_name.strip():
            raise ValueError("Company name is required")

        prospect_id = self._new_id()

        await self._write(
            """
            INSERT INTO local_product_prospects
            (id, product_id, company_name, website,
             contact_name, contact_title, contact_email,
             source_text, source_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prospect_id,
                product_id,
                company_name.strip(),
                website,
                contact_name,
                contact_title,
                contact_email,
                source_text,
                source_url,
            ),
        )

        return await self.get_prospect(
            product_id, prospect_id
        )

    async def get_prospect(
        self, product_id: str, prospect_id: str
    ):
        return await self._fetch_one(
            """
            SELECT * FROM local_product_prospects
            WHERE id = ? AND product_id = ?
            """,
            (prospect_id, product_id),
        )

    async def list_prospects(self, product_id: str):
        return await self._fetch_all(
            """
            SELECT * FROM local_product_prospects
            WHERE product_id = ?
            ORDER BY score DESC, created_at DESC
            """,
            (product_id,),
        )

    async def update_prospect(
        self,
        product_id: str,
        prospect_id: str,
        **fields,
    ):
        allowed = {
            "company_name",
            "website",
            "contact_name",
            "contact_title",
            "contact_email",
            "source_text",
            "source_url",
            "research_json",
            "signals_json",
            "problem_statement",
            "score",
            "score_reason",
            "outreach_json",
            "reply_text",
            "reply_classification_json",
            "status",
        }

        if not fields:
            raise ValueError("No update fields provided")

        invalid = set(fields) - allowed

        if invalid:
            raise ValueError(
                f"Invalid update fields: {sorted(invalid)}"
            )

        if "score" in fields:
            score = fields["score"]

            if (
                type(score) is not int
                or not 0 <= score <= 100
            ):
                raise ValueError(
                    "Score must be an integer between 0 and 100"
                )

        values = []

        for key, value in fields.items():
            if key.endswith("_json"):
                value = json.dumps(value)

            values.append(value)

        assignments = ", ".join(
            f"{key} = ?" for key in fields
        )

        await self._write(
            f"""
            UPDATE local_product_prospects
            SET {assignments},
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND product_id = ?
            """,
            (*values, prospect_id, product_id),
        )

        return await self.get_prospect(
            product_id, prospect_id
        )

    # ----------------------------------
    # Delete operations
    # ----------------------------------

    async def _safe_delete(
        self, table, field, value, conditions, params
    ):
        allowed = {
            "local_businesses": "business_id",
            "local_products": "product_id",
            "local_product_prospects": "prospect_id",
        }

        if allowed.get(table) != field:
            raise ValueError("Invalid deletion scope")

        async with self._connect() as db:
            await db.execute("BEGIN IMMEDIATE")

            try:
                async with db.execute(
                    f"""
                    SELECT COUNT(*) FROM local_ai_jobs
                    WHERE {field} = ?
                    AND status IN ('queued', 'running')
                    """,
                    (value,),
                ) as cursor:
                    row = await cursor.fetchone()

                if row[0] > 0:
                    raise ValueError(
                        "Related AI jobs are queued or running. "
                        "Wait for them to finish before deleting."
                    )

                cursor = await db.execute(
                    f"DELETE FROM {table} WHERE {conditions}",
                    params,
                )

                deleted = cursor.rowcount > 0

                await db.commit()
                return deleted

            except BaseException:
                await db.rollback()
                raise

    async def delete_prospect(
        self, product_id: str, prospect_id: str
    ):
        return await self._safe_delete(
            "local_product_prospects",
            "prospect_id",
            prospect_id,
            "id = ? AND product_id = ?",
            (prospect_id, product_id),
        )

    async def delete_product(
        self, business_id: str, product_id: str
    ):
        return await self._safe_delete(
            "local_products",
            "product_id",
            product_id,
            "id = ? AND business_id = ?",
            (product_id, business_id),
        )

    async def delete_business(self, business_id: str):
        return await self._safe_delete(
            "local_businesses",
            "business_id",
            business_id,
            "id = ?",
            (business_id,),
        )


    async def delete_product(
        self, business_id: str, product_id: str
    ):
        return await self._write(
            """
            DELETE FROM local_products
            WHERE id = ? AND business_id = ?
            """,
            (product_id, business_id),
        ) > 0

    async def delete_business(self, business_id: str):
        return await self._write(
            "DELETE FROM local_businesses WHERE id = ?",
            (business_id,),
        ) > 0
