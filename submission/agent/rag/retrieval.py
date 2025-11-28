"""
Simple TF-IDF/BM25 retrieval over markdown docs.
Chunks documents and provides semantic search.
"""
import os
import re
from typing import List, Dict, Tuple
from dataclasses import dataclass
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    from rank_bm25 import BM25Okapi
    HAS_BM25 = True
except ImportError:
    HAS_BM25 = False
    BM25Okapi = None


@dataclass
class Chunk:
    """Represents a document chunk with metadata."""
    id: str
    content: str
    source: str
    score: float = 0.0


class DocumentRetriever:
    """Retrieves relevant document chunks using BM25 or TF-IDF."""
    
    def __init__(self, docs_dir: str = "docs", use_bm25: bool = True):
        self.docs_dir = docs_dir
        # Fallback to TF-IDF if BM25 not available
        self.use_bm25 = use_bm25 and HAS_BM25
        if use_bm25 and not HAS_BM25:
            print("Warning: rank_bm25 not installed, falling back to TF-IDF")
        self.chunks: List[Chunk] = []
        self.bm25 = None
        self.tfidf_vectorizer = None
        self.tfidf_matrix = None
        
        self._load_and_chunk_documents()
        self._build_index()
    
    def _load_and_chunk_documents(self):
        """Load markdown files and split into chunks."""
        for filename in os.listdir(self.docs_dir):
            if not filename.endswith('.md'):
                continue
            
            filepath = os.path.join(self.docs_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Split by paragraphs and headers
            # Each header + following paragraph becomes a chunk
            chunks_text = self._split_markdown(content)
            
            source_name = filename.replace('.md', '')
            for idx, chunk_text in enumerate(chunks_text):
                if chunk_text.strip():
                    chunk_id = f"{source_name}::chunk{idx}"
                    self.chunks.append(Chunk(
                        id=chunk_id,
                        content=chunk_text.strip(),
                        source=filename,
                        score=0.0
                    ))
    
    def _split_markdown(self, content: str) -> List[str]:
        """Split markdown content into logical chunks."""
        # Split by double newlines (paragraphs) or headers
        lines = content.split('\n')
        chunks = []
        current_chunk = []
        
        for line in lines:
            if line.startswith('#') or line.strip() == '':
                if current_chunk:
                    chunks.append('\n'.join(current_chunk))
                    current_chunk = []
                if line.startswith('#'):
                    current_chunk.append(line)
            else:
                current_chunk.append(line)
        
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks
    
    def _build_index(self):
        """Build BM25 or TF-IDF index over chunks."""
        if not self.chunks:
            return
        
        corpus = [chunk.content for chunk in self.chunks]
        
        if self.use_bm25:
            # Tokenize for BM25
            tokenized_corpus = [doc.lower().split() for doc in corpus]
            self.bm25 = BM25Okapi(tokenized_corpus)
        else:
            # Build TF-IDF index
            self.tfidf_vectorizer = TfidfVectorizer(
                max_features=1000,
                stop_words='english',
                ngram_range=(1, 2)
            )
            self.tfidf_matrix = self.tfidf_vectorizer.fit_transform(corpus)
    
    def retrieve(self, query: str, top_k: int = 5) -> List[Chunk]:
        """Retrieve top-k most relevant chunks for the query."""
        if not self.chunks:
            return []
        
        if self.use_bm25:
            return self._retrieve_bm25(query, top_k)
        else:
            return self._retrieve_tfidf(query, top_k)
    
    def _retrieve_bm25(self, query: str, top_k: int) -> List[Chunk]:
        """Retrieve using BM25."""
        tokenized_query = query.lower().split()
        scores = self.bm25.get_scores(tokenized_query)
        
        # Get top-k indices
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            chunk = self.chunks[idx]
            chunk.score = float(scores[idx])
            results.append(chunk)
        
        return results
    
    def _retrieve_tfidf(self, query: str, top_k: int) -> List[Chunk]:
        """Retrieve using TF-IDF cosine similarity."""
        query_vec = self.tfidf_vectorizer.transform([query])
        
        # Compute cosine similarity
        from sklearn.metrics.pairwise import cosine_similarity
        scores = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        
        # Get top-k indices
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            chunk = self.chunks[idx]
            chunk.score = float(scores[idx])
            results.append(chunk)
        
        return results
    
    def get_all_chunks(self) -> List[Chunk]:
        """Return all chunks (useful for debugging)."""
        return self.chunks


# Singleton instance for easy access
_retriever_instance = None

def get_retriever(docs_dir: str = "docs", use_bm25: bool = True) -> DocumentRetriever:
    """Get or create a retriever instance."""
    global _retriever_instance
    if _retriever_instance is None:
        _retriever_instance = DocumentRetriever(docs_dir, use_bm25)
    return _retriever_instance

