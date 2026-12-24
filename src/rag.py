import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import RULES_PATH, COURSES_PATH


def load_documents():
    documents = []

    for path in [RULES_PATH, COURSES_PATH]:
        text = path.read_text(encoding="utf-8")

        sections = re.split(
            r"(?m)(?=^#{1,6}\s+)",
            text
        )

        for section in sections:
            section = section.strip()

            if not section:
                continue

            documents.append({
                "source": path.name,
                "text": section
            })

    return documents


class KnowledgeBase:

    def __init__(self):
        self.documents = load_documents()

        self.vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            lowercase=True
        )

        self.matrix = self.vectorizer.fit_transform(
            [doc["text"] for doc in self.documents]
        )

    def search(self, query: str, top_k: int = 3):
        if not query or not query.strip():
            return []

        if top_k <= 0:
            return []

        query_vector = self.vectorizer.transform(
            [query]
        )

        scores = cosine_similarity(
            query_vector,
            self.matrix
        ).flatten()

        indices = scores.argsort()[::-1][:top_k]

        results = []

        for idx in indices:
            if scores[idx] <= 0:
                continue

            results.append({
                "source": self.documents[idx]["source"],
                "text": self.documents[idx]["text"],
                "score": round(float(scores[idx]), 4)
            })

        return results


@lru_cache(maxsize=1)
def get_knowledge_base():
    return KnowledgeBase()


def search_documents(query: str, top_k: int = 3):
    results = get_knowledge_base().search(
        query, top_k
    )

    return {
        "success": True,
        "query": query,
        "results": results,
        "count": len(results)
    }