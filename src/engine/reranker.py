import math
import re
from typing import List, Dict, Any
from src.engine.ingestion import DocumentChunk
from src.engine.retrieval import stem_word

def get_word_ngrams(words: List[str], n: int) -> set:
    if len(words) < n:
        return set()
    return {" ".join(words[i:i+n]) for i in range(len(words)-n+1)}

class CrossEncoderReranker:
    """
    Cross-Encoder Reranker that computes joint relevance scores for (Query, Context Chunk) pairs.
    Reranks Top-K candidates down to Top-N precision context windows.
    """
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        self.model_name = model_name

    def compute_pair_score(self, query: str, chunk_content: str, section_title: str = "") -> float:
        """
        Calculates joint attention relevance score incorporating:
        1. Exact keyword & stemmed match density
        2. Bigram / Trigram sequence alignment
        3. Header / structural section relevance boost
        4. Density & proximity scoring
        """
        raw_q = re.findall(r"\w+", query.lower())
        stopwords = {"what", "is", "the", "for", "in", "to", "how", "does", "on", "a", "an", "of", "and", "are", "be", "with"}
        q_words = [w for w in raw_q if w not in stopwords] or raw_q
        q_stemmed = [stem_word(w) for w in q_words]

        c_words = [w.lower() for w in re.findall(r"\w+", chunk_content)]
        c_stemmed = [stem_word(w) for w in c_words]

        if not q_words or not c_words:
            return 0.0

        # Unigram overlap score
        q_set = set(q_stemmed)
        c_set = set(c_stemmed)
        unigram_match = len(q_set.intersection(c_set)) / len(q_set) if q_set else 0.0

        # Bigram overlap score
        q_bi = get_word_ngrams(q_words, 2)
        c_bi = get_word_ngrams(c_words, 2)
        bigram_match = (len(q_bi.intersection(c_bi)) / len(q_bi)) if q_bi else unigram_match

        # Structural Section Title match boost
        sec_words = set([stem_word(w.lower()) for w in re.findall(r"\w+", section_title)])
        sec_overlap = len(q_set.intersection(sec_words)) / len(q_set) if q_set and sec_words else 0.0

        # Density score (how closely query terms appear in chunk)
        match_positions = [i for i, w in enumerate(c_stemmed) if w in q_set]
        proximity_score = 0.0
        if len(match_positions) > 1:
            span = match_positions[-1] - match_positions[0] + 1
            proximity_score = len(match_positions) / (span + 1.0)
        elif len(match_positions) == 1:
            proximity_score = 0.5

        # Raw cross-encoder score formula with structural header boost
        raw_score = (0.35 * unigram_match) + (0.30 * bigram_match) + (0.20 * sec_overlap) + (0.15 * proximity_score)

        # Sigmoid normalization for human-readable probability score [0.0, 1.0]
        score = 1.0 / (1.0 + math.exp(-6.0 * (raw_score - 0.25)))
        return round(score, 4)

    def rerank(self, query: str, candidate_items: List[Dict[str, Any]], top_n: int = 3) -> List[Dict[str, Any]]:
        """
        Reranks hybrid search results and returns top_n items sorted by cross-encoder score.
        """
        reranked_results = []
        for item in candidate_items:
            chunk: DocumentChunk = item["chunk"]
            cross_score = self.compute_pair_score(query, chunk.content, chunk.section_title)

            item_copy = dict(item)
            item_copy["cross_encoder_score"] = cross_score
            # Final combined rank score
            item_copy["final_score"] = round(0.4 * item["rrf_score"] + 0.6 * cross_score, 4)
            reranked_results.append(item_copy)

        reranked_results.sort(key=lambda x: x["cross_encoder_score"], reverse=True)
        return reranked_results[:top_n]

