"""Semantic search settings."""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    # Feature flag – set to True to enable the semantic (vector) search path.
    SEARCH_SEMANTIC_ENABLED=(bool, False),
    # HuggingFace model ID used for generating embeddings.
    # Must produce vectors whose dimension matches SEMANTIC_EMBEDDING_DIMENSION.
    # Default: intfloat/multilingual-e5-small (384-dim, multilingual, lightweight)
    SEMANTIC_EMBEDDING_MODEL=(str, "intfloat/multilingual-e5-small"),
    # Vector dimension – must match the chosen model's output size.
    SEMANTIC_EMBEDDING_DIMENSION=(int, 384),
    # Maximum number of ANN candidates fetched per provider during semantic retrieval.
    SEMANTIC_CANDIDATE_LIMIT=(int, 100),
    # Score blending weights (must sum to 1.0 for clean normalization).
    SEMANTIC_LEXICAL_WEIGHT=(float, 0.65),
    SEMANTIC_SEMANTIC_WEIGHT=(float, 0.35),
    # Optional local path to a pre-downloaded sentence-transformer model directory.
    SEMANTIC_MODEL_LOCAL_PATH=(str, ""),
    # Optional MinIO source for model artifact (tar.gz) if local path is absent.
    SEMANTIC_MODEL_MINIO_ENABLED=(bool, False),
    SEMANTIC_MODEL_MINIO_ENDPOINT=(str, ""),
    SEMANTIC_MODEL_MINIO_ACCESS_KEY=(str, ""),
    SEMANTIC_MODEL_MINIO_SECRET_KEY=(str, ""),
    SEMANTIC_MODEL_MINIO_BUCKET=(str, ""),
    SEMANTIC_MODEL_MINIO_OBJECT_KEY=(str, ""),
    SEMANTIC_MODEL_MINIO_USE_SSL=(bool, False),
    # Local cache directory where downloaded artifact is extracted.
    SEMANTIC_MODEL_CACHE_DIR=(str, "/tmp/semantic-model"),
)

SEARCH_SEMANTIC_ENABLED = env("SEARCH_SEMANTIC_ENABLED")
SEMANTIC_EMBEDDING_MODEL = env("SEMANTIC_EMBEDDING_MODEL")
SEMANTIC_EMBEDDING_DIMENSION = env("SEMANTIC_EMBEDDING_DIMENSION")
SEMANTIC_CANDIDATE_LIMIT = env("SEMANTIC_CANDIDATE_LIMIT")
SEMANTIC_LEXICAL_WEIGHT = env("SEMANTIC_LEXICAL_WEIGHT")
SEMANTIC_SEMANTIC_WEIGHT = env("SEMANTIC_SEMANTIC_WEIGHT")
SEMANTIC_MODEL_LOCAL_PATH = env("SEMANTIC_MODEL_LOCAL_PATH")
SEMANTIC_MODEL_MINIO_ENABLED = env("SEMANTIC_MODEL_MINIO_ENABLED")
SEMANTIC_MODEL_MINIO_ENDPOINT = env("SEMANTIC_MODEL_MINIO_ENDPOINT")
SEMANTIC_MODEL_MINIO_ACCESS_KEY = env("SEMANTIC_MODEL_MINIO_ACCESS_KEY")
SEMANTIC_MODEL_MINIO_SECRET_KEY = env("SEMANTIC_MODEL_MINIO_SECRET_KEY")
SEMANTIC_MODEL_MINIO_BUCKET = env("SEMANTIC_MODEL_MINIO_BUCKET")
SEMANTIC_MODEL_MINIO_OBJECT_KEY = env("SEMANTIC_MODEL_MINIO_OBJECT_KEY")
SEMANTIC_MODEL_MINIO_USE_SSL = env("SEMANTIC_MODEL_MINIO_USE_SSL")
SEMANTIC_MODEL_CACHE_DIR = env("SEMANTIC_MODEL_CACHE_DIR")
