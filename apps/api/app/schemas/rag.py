from pydantic import BaseModel, Field


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)


class RagCitation(BaseModel):
    title: str
    document_id: int
    version: int
    chunk_id: int


class RagSearchResult(BaseModel):
    chunk_id: int
    document_id: int
    document_version: int
    source_id: int
    source_type: str
    title: str
    content: str
    chunk_index: int
    metadata: dict = Field(default_factory=dict)
    citation: RagCitation
    rrf_score: float
    reranker_score: float


class RagSearchResponse(BaseModel):
    query: str
    tenant_id: int
    retrieval: str
    embedding_model: str
    reranker_model: str
    candidate_count: int
    result_count: int
    results: list[RagSearchResult]


class RagAnswerRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=3, ge=1, le=5)


class RagAnswerCitation(BaseModel):
    title: str
    document_id: int
    version: int
    chunk_id: int


class RagAnswerResponse(BaseModel):
    query: str
    answer: str
    provider: str
    model: str
    latency_ms: int
    tenant_id: int
    citations: list[RagAnswerCitation]
