import logging
from typing import List

import numpy as np
from config.settings import get_settings
from models.paper import CleanPaper
from services.embedding_service import embed_texts

logger = logging.getLogger(__name__)


async def filter_by_relevance(
    papers: List[CleanPaper],
    embeddings: np.ndarray,
    query: str,
) -> tuple[List[CleanPaper], np.ndarray]:
    """Drop papers whose embedding is too distant from the query embedding.

    Computes cosine similarity between each paper embedding and the query
    embedding. Papers below RELEVANCE_THRESHOLD are dropped before clustering.
    This prevents thematically unrelated papers from polluting clusters and
    generating false-positive NLI conflicts.

    Args:
        papers: Cleaned papers with embeddings already computed.
        embeddings: Shape (N, 1024) float32 array aligned with papers.
        query: Original user query string.

    Returns:
        Tuple of (filtered_papers, filtered_embeddings).
    """
    if embeddings is None:
        logger.warning("Embeddings are None, falling back to Lexical Mode ranking.")
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
            
            texts = [f"{p.title} {p.abstract}" for p in papers]
            vectorizer = TfidfVectorizer(stop_words="english")
            tfidf_matrix = vectorizer.fit_transform(texts + [query])
            
            paper_vectors = tfidf_matrix[:-1]
            query_vector = tfidf_matrix[-1]
            
            similarities = cosine_similarity(paper_vectors, query_vector).flatten()
            
            # Lexical threshold is typically lower than dense cosine similarity
            lexical_threshold = 0.02
            kept_indices = np.where(similarities >= lexical_threshold)[0]
            dropped = len(papers) - len(kept_indices)
            
            if dropped > 0:
                logger.warning(f"Lexical filter dropped {dropped}/{len(papers)} papers below threshold {lexical_threshold}")
                
            filtered_papers = [papers[i] for i in kept_indices]
            
            # Prevent pipeline collapse if threshold drops everything
            if not filtered_papers:
                logger.warning("Lexical filter dropped ALL papers. Reverting to unfiltered list.")
                filtered_papers = papers
                kept_indices = np.arange(len(papers))
            
            # Sort by highest similarity
            sorted_indices = np.argsort(similarities[kept_indices])[::-1]
            ranked_papers = [filtered_papers[i] for i in sorted_indices]
            
            return ranked_papers, None
            
        except Exception as exc:
            logger.error("Lexical ranking failed: %s. Returning unranked papers.", exc)
            return papers, None

    # Embed the user query
    query_embedding = await embed_texts([query])  # shape (1, dim)
    if query_embedding is None:
        logger.warning("Query embedding failed, skipping relevance filter.")
        return papers, embeddings

    query_vec = query_embedding[0]  # shape (dim,)

    # Cosine similarity: dot product of normalized vectors
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    normalized = embeddings / np.clip(norms, 1e-10, None)
    query_norm = query_vec / np.linalg.norm(query_vec)

    similarities = normalized @ query_norm  # shape (N,)

    # Log individual similarity scores for tuning
    for i, p in enumerate(papers):
        logger.info(f"Similarity {similarities[i]:.3f} | {p.paper_id}")

    logger.info(
        f"Similarity score distribution | "
        f"min={similarities.min():.3f} | "
        f"max={similarities.max():.3f} | "
        f"mean={similarities.mean():.3f} | "
        f"median={float(np.median(similarities)):.3f}"
    )

    threshold = get_settings().relevance_threshold
    kept_indices = np.where(similarities >= threshold)[0]
    dropped_indices = np.where(similarities < threshold)[0]
    dropped = len(dropped_indices)

    if dropped > 0:
        logger.warning(
            f"Relevance filter dropped {dropped}/{len(papers)} papers "
            f"below threshold {threshold}"
        )
        for i in dropped_indices:
            logger.warning(f"Dropped | score={similarities[i]:.3f} | title='{papers[i].title[:60]}'")

    filtered_papers = [papers[i] for i in kept_indices]
    filtered_embeddings = embeddings[kept_indices]

    return filtered_papers, filtered_embeddings
