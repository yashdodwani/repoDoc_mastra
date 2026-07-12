"""Qdrant vector database service for RepoDoc.

Manages three collections:
- org_guardrails: Per-org pattern/semantic guardrail rules
- codebase_embeddings: Vectorized repository files (chunked by function/class)
- fix_memory: Successful historical bug-fix pairs for RAG lookup
"""
import os
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, FieldCondition,
    MatchValue, SearchParams
)

from llm import get_embedding

logger = logging.getLogger(__name__)

COLLECTION_GUARDRAILS = "org_guardrails"
COLLECTION_CODEBASE = "codebase_embeddings"
COLLECTION_FIX_MEMORY = "fix_memory"

EMBEDDING_DIM = 1536  # text-embedding-3-small

QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.environ.get("QDRANT_API_KEY")

_client: Optional[AsyncQdrantClient] = None


async def get_client() -> AsyncQdrantClient:
    """Get or create the async Qdrant client."""
    global _client
    if _client is None:
        _client = AsyncQdrantClient(
            url=QDRANT_URL,
            api_key=QDRANT_API_KEY,
        )
    return _client


async def init_collections():
    """Initialize all three collections if they don't exist."""
    client = await get_client()
    
    for name in [COLLECTION_GUARDRAILS, COLLECTION_CODEBASE, COLLECTION_FIX_MEMORY]:
        exists = await client.collection_exists(name)
        if not exists:
            await client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
            )
            logger.info(f"Created Qdrant collection: {name}")


# ── Org Guardrails ────────────────────────────────────────────────────────────

async def upsert_guardrails(org_id: str, rules: List[Dict[str, Any]]):
    """Store org's guardrail rules as vectors for semantic search."""
    client = await get_client()
    points = []
    
    for i, rule in enumerate(rules):
        text = f"{rule.get('name', '')}: {rule.get('description', '')} {rule.get('pattern', '')}"
        embedding = await get_embedding(text)
        
        points.append(PointStruct(
            id=f"{org_id}-{rule.get('id', i)}",
            vector=embedding,
            payload={
                "org_id": org_id,
                "rule_id": rule.get('id'),
                "name": rule.get('name'),
                "description": rule.get('description'),
                "category": rule.get('category', 'quality'),
                "type": rule.get('type', 'pattern'),
                "pattern": rule.get('pattern'),
                "llm_prompt": rule.get('llm_prompt'),
                "severity": rule.get('severity', 'warning'),
                "enabled": rule.get('enabled', True),
            }
        ))
    
    if points:
        await client.upsert(collection_name=COLLECTION_GUARDRAILS, points=points)
        logger.info(f"Upserted {len(points)} guardrails for org {org_id}")


async def get_guardrails(org_id: str) -> List[Dict[str, Any]]:
    """Retrieve all guardrail rules for an org."""
    client = await get_client()
    
    scroll_filter = Filter(
        must=[FieldCondition(key="org_id", match=MatchValue(value=org_id))]
    )
    
    points, _ = await client.scroll(
        collection_name=COLLECTION_GUARDRAILS,
        scroll_filter=scroll_filter,
        limit=1000,
        with_payload=True,
        with_vectors=False,
    )
    
    return [p.payload for p in points]


# ── Codebase Embeddings ──────────────────────────────────────────────────────

def _chunk_file(file_path: str, content: str) -> List[Dict[str, Any]]:
    """Chunk a file by function/class definitions rather than lines."""
    chunks = []
    lines = content.split('\n')
    
    if file_path.endswith('.py'):
        chunks.extend(_chunk_python(file_path, lines))
    elif file_path.endswith(('.js', '.jsx', '.ts', '.tsx')):
        chunks.extend(_chunk_javascript(file_path, lines))
    else:
        # Fallback: chunk by ~50 lines
        chunks.extend(_chunk_generic(file_path, lines))
    
    return chunks


def _chunk_python(file_path: str, lines: List[str]) -> List[Dict[str, Any]]:
    """Extract functions and classes from Python file."""
    import ast
    chunks = []
    
    try:
        tree = ast.parse('\n'.join(lines))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = node.lineno - 1
                end = node.end_lineno if hasattr(node, 'end_lineno') else start + 50
                chunk_text = '\n'.join(lines[start:min(end, len(lines))])
                if len(chunk_text.strip()) > 20:
                    chunks.append({
                        "file": file_path,
                        "type": "function" if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else "class",
                        "name": node.name,
                        "start_line": start + 1,
                        "end_line": min(end, len(lines)),
                        "content": chunk_text,
                    })
    except SyntaxError:
        pass
    
    return chunks


def _chunk_javascript(file_path: str, lines: List[str]) -> List[Dict[str, Any]]:
    """Extract functions and classes from JS/TS file using simple regex."""
    import re
    chunks = []
    content = '\n'.join(lines)
    
    # Match function declarations, arrow functions, class declarations
    patterns = [
        r'(export\s+)?(async\s+)?function\s+(\w+)',  # function name()
        r'(export\s+)?const\s+(\w+)\s*=\s*(async\s+)?\(',  # const name = async ()
        r'(export\s+)?class\s+(\w+)',  # class Name
    ]
    
    for pattern in patterns:
        for match in re.finditer(pattern, content):
            start = content[:match.start()].count('\n')
            # Find end by brace matching (simplified)
            end = min(start + 100, len(lines))
            chunk_text = '\n'.join(lines[start:end])
            name = match.group(3) if match.lastindex >= 3 else match.group(2)
            chunks.append({
                "file": file_path,
                "type": "function",
                "name": name,
                "start_line": start + 1,
                "end_line": end,
                "content": chunk_text,
            })
    
    return chunks


def _chunk_generic(file_path: str, lines: List[str]) -> List[Dict[str, Any]]:
    """Generic chunking by ~50 lines."""
    chunks = []
    chunk_size = 50
    for i in range(0, len(lines), chunk_size):
        chunk_text = '\n'.join(lines[i:min(i + chunk_size, len(lines))])
        if chunk_text.strip():
            chunks.append({
                "file": file_path,
                "type": "block",
                "name": f"block_{i // chunk_size}",
                "start_line": i + 1,
                "end_line": min(i + chunk_size, len(lines)),
                "content": chunk_text,
            })
    return chunks


async def index_repository(repo_path: str, org_id: str) -> int:
    """Walk repo, embed files, store in Qdrant. Returns number of chunks indexed."""
    client = await get_client()
    repo_path = Path(repo_path)
    points = []
    
    for file_path in repo_path.rglob("*"):
        if file_path.is_file() and not _should_skip(file_path):
            try:
                content = file_path.read_text(encoding='utf-8', errors='replace')
                rel_path = str(file_path.relative_to(repo_path))
                chunks = _chunk_file(rel_path, content)
                
                for chunk in chunks:
                    embedding = await get_embedding(chunk["content"])
                    point_id = f"{org_id}-{rel_path}-{chunk['name']}-{chunk['start_line']}"
                    
                    points.append(PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload={
                            "org_id": org_id,
                            "file": chunk["file"],
                            "type": chunk["type"],
                            "name": chunk["name"],
                            "start_line": chunk["start_line"],
                            "end_line": chunk["end_line"],
                            "content": chunk["content"],
                        }
                    ))
            except Exception as e:
                logger.warning(f"Failed to index {file_path}: {e}")
    
    if points:
        await client.upsert(collection_name=COLLECTION_CODEBASE, points=points)
        logger.info(f"Indexed {len(points)} chunks for org {org_id}")
    
    return len(points)


def _should_skip(path: Path) -> bool:
    skip_dirs = {'.git', 'node_modules', '__pycache__', 'venv', 'env', 'dist', 'build', '.next', '.vercel'}
    skip_exts = {'.pyc', '.pyo', '.pyd', '.so', '.dll', '.exe', '.bin', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.svg', '.woff', '.woff2', '.ttf', '.eot', '.map', '.lock'}
    
    if any(part in skip_dirs for part in path.parts):
        return True
    if path.suffix in skip_exts:
        return True
    if path.name.startswith('.'):
        return True
    return False


async def search_codebase(org_id: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Search codebase embeddings for relevant context."""
    client = await get_client()
    embedding = await get_embedding(query)
    
    results = await client.search(
        collection_name=COLLECTION_CODEBASE,
        query_vector=embedding,
        query_filter=Filter(
            must=[FieldCondition(key="org_id", match=MatchValue(value=org_id))]
        ),
        limit=top_k,
        with_payload=True,
    )
    
    return [{"score": r.score, **r.payload} for r in results]


# ── Fix Memory ────────────────────────────────────────────────────────────────

async def store_fix(bug_context: str, fix_code: str, org_id: str, metadata: Optional[Dict] = None):
    """Save successful bug-fix pair to fix memory."""
    client = await get_client()
    
    bug_embedding = await get_embedding(bug_context)
    fix_embedding = await get_embedding(fix_code)
    
    import uuid
    fix_id = str(uuid.uuid4())
    
    # Store bug vector with fix as payload
    await client.upsert(
        collection_name=COLLECTION_FIX_MEMORY,
        points=[
            PointStruct(
                id=fix_id,
                vector=bug_embedding,
                payload={
                    "org_id": org_id,
                    "fix_id": fix_id,
                    "bug_context": bug_context,
                    "fix_code": fix_code,
                    "metadata": metadata or {},
                }
            )
        ]
    )
    logger.info(f"Stored fix memory {fix_id} for org {org_id}")


async def search_fix_memory(bug_context: str, org_id: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """RAG lookup for similar past fixes."""
    client = await get_client()
    embedding = await get_embedding(bug_context)
    
    results = await client.search(
        collection_name=COLLECTION_FIX_MEMORY,
        query_vector=embedding,
        query_filter=Filter(
            must=[FieldCondition(key="org_id", match=MatchValue(value=org_id))]
        ),
        limit=top_k,
        with_payload=True,
    )
    
    return [{
        "score": r.score,
        "bug_context": r.payload.get("bug_context"),
        "fix_code": r.payload.get("fix_code"),
        "metadata": r.payload.get("metadata", {}),
    } for r in results]


# ── CLI Helper ────────────────────────────────────────────────────────────────

async def get_rules_for_cli(org_id: str) -> List[Dict[str, Any]]:
    """Fetch guardrails formatted for CLI consumption."""
    return await get_guardrails(org_id)