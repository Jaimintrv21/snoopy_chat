from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from ...domain.interfaces.memory_store import MemoryStore

log = logging.getLogger(__name__)


class Neo4jMemoryStore(MemoryStore):
    def __init__(self, uri: str, user: str, password: str):
        self._uri = uri
        self._user = user
        self._password = password
        self._driver = None

    async def connect(self) -> bool:
        try:
            from neo4j import AsyncGraphDatabase
            self._driver = AsyncGraphDatabase.driver(
                self._uri, auth=(self._user, self._password),
            )
            await self._ensure_schema()
            log.info("Neo4j connected at %s", self._uri,
                     extra={"component": "memory", "event": "connected"})
            return True
        except Exception as e:
            log.warning("Neo4j not available: %s", e,
                        extra={"component": "memory", "event": "connect_failed"})
            self._driver = None
            return False

    async def close(self) -> None:
        if self._driver:
            await self._driver.close()

    async def _ensure_schema(self) -> None:
        if not self._driver:
            return
        async with self._driver.session() as session:
            constraints = [
                "CREATE CONSTRAINT memory_id IF NOT EXISTS FOR (m:Memory) REQUIRE m.id IS UNIQUE",
                "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
                "CREATE CONSTRAINT chat_summary_id IF NOT EXISTS FOR (s:ChatSummary) REQUIRE s.id IS UNIQUE",
            ]
            indexes = [
                "CREATE INDEX memory_user IF NOT EXISTS FOR (m:Memory) ON (m.userId)",
                "CREATE INDEX entity_user IF NOT EXISTS FOR (e:Entity) ON (e.userId)",
                "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)",
                "CREATE INDEX summary_user IF NOT EXISTS FOR (s:ChatSummary) ON (s.userId)",
                "CREATE INDEX summary_chat IF NOT EXISTS FOR (s:ChatSummary) ON (s.chatId)",
                "CREATE INDEX memory_source IF NOT EXISTS FOR (m:Memory) ON (m.sourceChatId)",
            ]
            for stmt in constraints + indexes:
                try:
                    await session.run(stmt)
                except Exception:
                    pass

            try:
                await session.run(
                    "CREATE FULLTEXT INDEX memory_content IF NOT EXISTS "
                    "FOR (m:Memory) ON EACH [m.content]"
                )
            except Exception:
                pass

    async def is_available(self) -> bool:
        if not self._driver:
            return False
        try:
            async with self._driver.session() as session:
                result = await session.run("RETURN 1")
                await result.consume()
            return True
        except Exception:
            return False

    async def store_memory(self, user_id: str, content: str, source_chat_id: str = "",
                           source_message_id: str = "", metadata: dict | None = None) -> str:
        if not self._driver:
            raise RuntimeError("Neo4j not available")

        memory_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        async with self._driver.session() as session:
            await session.run(
                """
                CREATE (m:Memory {
                    id: $id, userId: $userId, content: $content,
                    sourceChatId: $sourceChatId, sourceMessageId: $sourceMessageId,
                    createdAt: $createdAt, updatedAt: $createdAt
                })
                """,
                id=memory_id, userId=user_id, content=content,
                sourceChatId=source_chat_id, sourceMessageId=source_message_id,
                createdAt=now,
            )

        log.info("Stored memory %s for user %s", memory_id, user_id,
                 extra={"component": "memory", "event": "store"})
        return memory_id

    async def search(self, user_id: str, query: str, limit: int = 10) -> list[dict]:
        if not self._driver:
            return []

        results = []
        async with self._driver.session() as session:
            try:
                cursor = await session.run(
                    """
                    CALL db.index.fulltext.queryNodes('memory_content', $query)
                    YIELD node, score
                    WHERE node.userId = $userId
                    RETURN node, score
                    ORDER BY score DESC
                    LIMIT $limit
                    """,
                    query=query, userId=user_id, limit=limit,
                )
                async for record in cursor:
                    node = record["node"]
                    results.append({
                        "id": node["id"],
                        "content": node["content"],
                        "source_chat_id": node.get("sourceChatId", ""),
                        "source_message_id": node.get("sourceMessageId", ""),
                        "created_at": node.get("createdAt", ""),
                        "score": record["score"],
                    })
            except Exception:
                cursor = await session.run(
                    """
                    MATCH (m:Memory)
                    WHERE m.userId = $userId AND toLower(m.content) CONTAINS toLower($query)
                    RETURN m
                    ORDER BY m.createdAt DESC
                    LIMIT $limit
                    """,
                    userId=user_id, query=query, limit=limit,
                )
                async for record in cursor:
                    node = record["m"]
                    results.append({
                        "id": node["id"],
                        "content": node["content"],
                        "source_chat_id": node.get("sourceChatId", ""),
                        "created_at": node.get("createdAt", ""),
                        "score": 1.0,
                    })

        return results

    async def get_memory(self, memory_id: str, user_id: str) -> Optional[dict]:
        if not self._driver:
            return None

        async with self._driver.session() as session:
            result = await session.run(
                "MATCH (m:Memory {id: $id, userId: $userId}) RETURN m",
                id=memory_id, userId=user_id,
            )
            record = await result.single()
            if not record:
                return None
            node = record["m"]
            return {
                "id": node["id"],
                "content": node["content"],
                "source_chat_id": node.get("sourceChatId", ""),
                "source_message_id": node.get("sourceMessageId", ""),
                "created_at": node.get("createdAt", ""),
                "updated_at": node.get("updatedAt", ""),
            }

    async def update_memory(self, memory_id: str, user_id: str, content: str) -> bool:
        if not self._driver:
            return False

        now = datetime.now(timezone.utc).isoformat()
        async with self._driver.session() as session:
            result = await session.run(
                """
                MATCH (m:Memory {id: $id, userId: $userId})
                SET m.content = $content, m.updatedAt = $updatedAt
                RETURN m.id
                """,
                id=memory_id, userId=user_id, content=content, updatedAt=now,
            )
            record = await result.single()
            return record is not None

    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        if not self._driver:
            return False

        async with self._driver.session() as session:
            result = await session.run(
                "MATCH (m:Memory {id: $id, userId: $userId}) DETACH DELETE m RETURN count(m) as c",
                id=memory_id, userId=user_id,
            )
            record = await result.single()
            return record and record["c"] > 0

    async def delete_chat_memories(self, chat_id: str, user_id: str) -> int:
        if not self._driver:
            return 0

        async with self._driver.session() as session:
            result = await session.run(
                """
                MATCH (m:Memory {sourceChatId: $chatId, userId: $userId})
                WHERE NOT EXISTS {
                    MATCH (m)<-[:DERIVED_FROM]-(:Memory)
                    WHERE NOT (m)<-[:DERIVED_FROM]-(:Memory {sourceChatId: $chatId})
                }
                DETACH DELETE m
                RETURN count(m) as deleted
                """,
                chatId=chat_id, userId=user_id,
            )
            record = await result.single()
            return record["deleted"] if record else 0

    async def store_entity(self, user_id: str, name: str, entity_type: str,
                           properties: dict | None = None) -> str:
        if not self._driver:
            raise RuntimeError("Neo4j not available")

        async with self._driver.session() as session:
            result = await session.run(
                """
                MERGE (e:Entity {name: $name, userId: $userId, entityType: $entityType})
                ON CREATE SET e.id = $id, e.createdAt = $now
                RETURN e.id as id
                """,
                name=name, userId=user_id, entityType=entity_type,
                id=str(uuid.uuid4()), now=datetime.now(timezone.utc).isoformat(),
            )
            record = await result.single()
            return record["id"]

    async def link_nodes(self, source_id: str, target_id: str, rel_type: str,
                         user_id: str, properties: dict | None = None) -> bool:
        if not self._driver:
            return False

        valid_types = {"OWNS", "IN_PROJECT", "HAS_MESSAGE", "MENTIONS",
                       "DERIVED_FROM", "RELATED_TO"}
        if rel_type not in valid_types:
            return False

        async with self._driver.session() as session:
            query = f"""
                MATCH (a {{id: $sourceId, userId: $userId}})
                MATCH (b {{id: $targetId, userId: $userId}})
                MERGE (a)-[r:{rel_type}]->(b)
                RETURN type(r) as t
            """
            result = await session.run(
                query, sourceId=source_id, targetId=target_id, userId=user_id,
            )
            record = await result.single()
            return record is not None

    async def get_related(self, node_id: str, user_id: str, hops: int = 2) -> list[dict]:
        if not self._driver:
            return []

        hops = min(hops, 2)
        async with self._driver.session() as session:
            result = await session.run(
                f"""
                MATCH (start {{id: $nodeId, userId: $userId}})
                CALL apoc.path.subgraphNodes(start, {{maxLevel: {hops}}})
                YIELD node
                WHERE node.userId = $userId AND node.id <> $nodeId
                RETURN node, labels(node) as labels
                LIMIT 20
                """,
                nodeId=node_id, userId=user_id,
            )
            related = []
            async for record in result:
                node = record["node"]
                related.append({
                    "id": node.get("id", ""),
                    "labels": record["labels"],
                    "name": node.get("name", node.get("content", "")[:80]),
                    "type": node.get("entityType", ""),
                })
            if not related:
                result = await session.run(
                    """
                    MATCH (start {id: $nodeId, userId: $userId})-[*1..2]-(related)
                    WHERE related.userId = $userId AND related.id <> $nodeId
                    RETURN DISTINCT related, labels(related) as labels
                    LIMIT 20
                    """,
                    nodeId=node_id, userId=user_id,
                )
                async for record in result:
                    node = record["related"]
                    related.append({
                        "id": node.get("id", ""),
                        "labels": record["labels"],
                        "name": node.get("name", node.get("content", "")[:80]),
                        "type": node.get("entityType", ""),
                    })
            return related

    async def store_chat_summary(self, user_id: str, chat_id: str,
                                  project_id: str, summary: str,
                                  message_count: int) -> bool:
        if not self._driver:
            return False

        now = datetime.now(timezone.utc).isoformat()
        async with self._driver.session() as session:
            await session.run(
                """
                MERGE (s:ChatSummary {chatId: $chatId, userId: $userId})
                ON CREATE SET s.id = $id
                SET s.projectId = $projectId, s.summary = $summary,
                    s.messageCount = $messageCount, s.updatedAt = $updatedAt
                """,
                chatId=chat_id, userId=user_id, id=str(uuid.uuid4()),
                projectId=project_id, summary=summary,
                messageCount=message_count, updatedAt=now,
            )
        return True

    async def get_recent_summaries(self, user_id: str, exclude_chat_id: str = "",
                                    project_id: str = "", limit: int = 4) -> list[dict]:
        if not self._driver:
            return []

        conditions = ["s.userId = $userId"]
        params: dict = {"userId": user_id, "limit": limit}
        if exclude_chat_id:
            conditions.append("s.chatId <> $excludeId")
            params["excludeId"] = exclude_chat_id
        if project_id:
            conditions.append("s.projectId = $projectId")
            params["projectId"] = project_id

        where = " AND ".join(conditions)
        async with self._driver.session() as session:
            result = await session.run(
                f"""
                MATCH (s:ChatSummary)
                WHERE {where}
                RETURN s
                ORDER BY s.updatedAt DESC
                LIMIT $limit
                """,
                **params,
            )
            summaries = []
            async for record in result:
                node = record["s"]
                summaries.append({
                    "chat_id": node["chatId"],
                    "summary": node["summary"],
                    "project_id": node.get("projectId", ""),
                    "message_count": node.get("messageCount", 0),
                    "updated_at": node.get("updatedAt", ""),
                })
            return summaries

    async def export_user_memories(self, user_id: str) -> dict:
        if not self._driver:
            return {"memories": [], "entities": [], "relationships": [], "chat_summaries": []}

        export: dict = {
            "version": "1.0",
            "user_id": user_id,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "memories": [],
            "entities": [],
            "relationships": [],
            "chat_summaries": [],
        }

        async with self._driver.session() as session:
            result = await session.run(
                "MATCH (m:Memory {userId: $userId}) RETURN m", userId=user_id,
            )
            async for record in result:
                n = record["m"]
                export["memories"].append({
                    "id": n["id"], "content": n["content"],
                    "source_chat_id": n.get("sourceChatId", ""),
                    "source_message_id": n.get("sourceMessageId", ""),
                    "created_at": n.get("createdAt", ""),
                })

            result = await session.run(
                "MATCH (e:Entity {userId: $userId}) RETURN e", userId=user_id,
            )
            async for record in result:
                n = record["e"]
                export["entities"].append({
                    "id": n["id"], "name": n["name"],
                    "entity_type": n.get("entityType", ""),
                    "created_at": n.get("createdAt", ""),
                })

            result = await session.run(
                """
                MATCH (a {userId: $userId})-[r]->(b {userId: $userId})
                RETURN a.id as source, b.id as target, type(r) as rel_type
                """,
                userId=user_id,
            )
            async for record in result:
                export["relationships"].append({
                    "source_id": record["source"],
                    "target_id": record["target"],
                    "rel_type": record["rel_type"],
                })

            result = await session.run(
                "MATCH (s:ChatSummary {userId: $userId}) RETURN s", userId=user_id,
            )
            async for record in result:
                n = record["s"]
                export["chat_summaries"].append({
                    "chat_id": n["chatId"], "summary": n["summary"],
                    "project_id": n.get("projectId", ""),
                    "message_count": n.get("messageCount", 0),
                })

        return export

    async def import_user_memories(self, user_id: str, data: dict,
                                    mode: str = "merge") -> dict:
        if not self._driver:
            return {"error": "Neo4j not available"}

        if data.get("version") != "1.0":
            return {"error": "Unsupported export version"}

        stats = {"memories_imported": 0, "entities_imported": 0,
                 "relationships_imported": 0, "summaries_imported": 0,
                 "skipped_duplicates": 0}

        async with self._driver.session() as session:
            if mode == "replace":
                await session.run(
                    "MATCH (m:Memory {userId: $userId}) DETACH DELETE m",
                    userId=user_id,
                )
                await session.run(
                    "MATCH (e:Entity {userId: $userId}) DETACH DELETE e",
                    userId=user_id,
                )
                await session.run(
                    "MATCH (s:ChatSummary {userId: $userId}) DETACH DELETE s",
                    userId=user_id,
                )

            now = datetime.now(timezone.utc).isoformat()
            id_map: dict[str, str] = {}

            for mem in data.get("memories", []):
                old_id = mem.get("id", "")
                new_id = str(uuid.uuid4())
                id_map[old_id] = new_id

                if mode == "merge":
                    result = await session.run(
                        "MATCH (m:Memory {userId: $userId}) WHERE m.content = $content RETURN m.id",
                        userId=user_id, content=mem["content"],
                    )
                    existing = await result.single()
                    if existing:
                        id_map[old_id] = existing["m.id"]
                        stats["skipped_duplicates"] += 1
                        continue

                await session.run(
                    """
                    CREATE (m:Memory {
                        id: $id, userId: $userId, content: $content,
                        sourceChatId: $sourceChatId, sourceMessageId: $sourceMessageId,
                        createdAt: $createdAt, updatedAt: $now
                    })
                    """,
                    id=new_id, userId=user_id, content=mem["content"],
                    sourceChatId=mem.get("source_chat_id", ""),
                    sourceMessageId=mem.get("source_message_id", ""),
                    createdAt=mem.get("created_at", now), now=now,
                )
                stats["memories_imported"] += 1

            for ent in data.get("entities", []):
                old_id = ent.get("id", "")
                new_id = str(uuid.uuid4())
                id_map[old_id] = new_id

                result = await session.run(
                    """
                    MERGE (e:Entity {name: $name, userId: $userId, entityType: $entityType})
                    ON CREATE SET e.id = $id, e.createdAt = $now
                    RETURN e.id as id
                    """,
                    name=ent["name"], userId=user_id,
                    entityType=ent.get("entity_type", ""),
                    id=new_id, now=now,
                )
                record = await result.single()
                if record:
                    id_map[old_id] = record["id"]
                stats["entities_imported"] += 1

            valid_types = {"OWNS", "IN_PROJECT", "HAS_MESSAGE", "MENTIONS",
                           "DERIVED_FROM", "RELATED_TO"}
            for rel in data.get("relationships", []):
                rel_type = rel.get("rel_type", "")
                if rel_type not in valid_types:
                    continue
                src = id_map.get(rel.get("source_id", ""), "")
                tgt = id_map.get(rel.get("target_id", ""), "")
                if not src or not tgt:
                    continue
                await session.run(
                    f"""
                    MATCH (a {{id: $src, userId: $userId}})
                    MATCH (b {{id: $tgt, userId: $userId}})
                    MERGE (a)-[:{rel_type}]->(b)
                    """,
                    src=src, tgt=tgt, userId=user_id,
                )
                stats["relationships_imported"] += 1

            for summ in data.get("chat_summaries", []):
                await session.run(
                    """
                    MERGE (s:ChatSummary {chatId: $chatId, userId: $userId})
                    ON CREATE SET s.id = $id
                    SET s.summary = $summary, s.projectId = $projectId,
                        s.messageCount = $messageCount, s.updatedAt = $now
                    """,
                    chatId=summ["chat_id"], userId=user_id,
                    id=str(uuid.uuid4()), summary=summ["summary"],
                    projectId=summ.get("project_id", ""),
                    messageCount=summ.get("message_count", 0), now=now,
                )
                stats["summaries_imported"] += 1

        return stats

    async def rebuild_graph(self, user_id: str) -> int:
        if not self._driver:
            return 0

        async with self._driver.session() as session:
            await session.run(
                "MATCH (n {userId: $userId}) DETACH DELETE n",
                userId=user_id,
            )

        return 0
