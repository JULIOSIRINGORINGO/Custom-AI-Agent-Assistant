import re
import math
from typing import Dict, List, Set, Tuple
from collections import defaultdict


class NaiveBayesClassifier:
    """
    Enhanced Naive Bayes Classifier with TF-IDF weighting
    for Garment AI Assistant v4.0.
    
    Classes: ORDER, EXPLANATION, CHAT, OUT_OF_CONTEXT
    """
    
    def __init__(self):
        self.classes = ["ORDER", "EXPLANATION", "CHAT", "OUT_OF_CONTEXT"]
        # Vocabulary set
        self.vocabulary: Set[str] = set()
        # Prior counts of documents in each class
        self.class_counts: Dict[str, int] = {c: 0 for c in self.classes}
        # Word counts for each class: {class: {word: count}}
        self.word_counts: Dict[str, Dict[str, int]] = {c: {} for c in self.classes}
        # Total words in each class
        self.class_total_words: Dict[str, int] = {c: 0 for c in self.classes}
        # Document frequency for TF-IDF: {word: number_of_docs_containing_word}
        self.doc_frequency: Dict[str, int] = defaultdict(int)
        # Total documents trained on
        self.total_documents: int = 0
        # IDF cache
        self._idf_cache: Dict[str, float] = {}
        
    def _tokenize(self, text: str) -> List[str]:
        """
        Tokenizes the input text by converting to lowercase, 
        and splitting into alphanumeric words.
        """
        text = text.lower()
        # Remove non-alphanumeric characters except spaces
        text = re.sub(r"[^\w\s]", " ", text)
        return [w for w in text.split() if w]

    def _auto_label(self, text: str) -> str:
        """
        Heuristic rule-based auto-labeler used to bootstrap the training dataset
        from raw database chat messages.
        """
        text_upper = text.upper()
        
        # 1. Order Context (contains size + quantity pattern or partial change intent)
        size_pattern = r"\b(S|M|L|XL|XXL|2XL|3XL|4XL|5XL)\b"
        has_size_qty = re.search(r"\b(S|M|L|XL|XXL|2XL|3XL|4XL|5XL)\s*[-:=/x]?\s*\d+\b", text_upper) or \
                       re.search(r"\b\d+\s*(?:PCS)?\s*(S|M|L|XL|XXL|2XL|3XL|4XL|5XL)\b", text_upper) or \
                       re.search(r"\b(S|M|L|XL|XXL|2XL|3XL|4XL|5XL)\s*SEBANYAK\s*\d+", text_upper)
                       
        has_order_change = any(k in text_upper for k in [
            "GANTI WARNA", "GANTI MEREK", "GANTI UKURAN", "WARNA NYA", "WARNA JADI", "MEREK NYA", "MEREK JADI",
            "UKURAN NYA", "UKURAN JADI", "GANTI BRAND", "BRAND NYA"
        ])
        
        # If it matches size/qty pattern or specifically asks to modify order color/brand
        if has_size_qty or has_order_change:
            return "ORDER"
            
        # 2. Explanation / Help Context
        explanation_keywords = [
            "APLIKASI APA", "BUAT APA", "KEGUNAAN", "FUNGSI", "FITUR", "BANTUAN", "HELP", "PANDUAN", 
            "CARA PAKAI", "CARA KERJA", "CARA MENGGUNAKAN", "BISA APA", "TUTORIAL", "MANFAAT"
        ]
        if any(k in text_upper for k in explanation_keywords):
            return "EXPLANATION"
            
        # 3. Chat / Greetings Context
        chat_keywords = [
            "HALO", "HELO", "HI", "HEI", "PAGI", "SIANG", "SORE", "MALAM", "PING", "P", 
            "ASSALAMU", "APA KABAR", "WELCOME", "TANYA"
        ]
        if any(k in text_upper for k in chat_keywords) and len(text_upper.split()) <= 4:
            return "CHAT"
            
        # 4. Out of Context
        return "OUT_OF_CONTEXT"

    def _compute_idf(self, word: str) -> float:
        """Compute Inverse Document Frequency for a word."""
        if word in self._idf_cache:
            return self._idf_cache[word]
        
        df = self.doc_frequency.get(word, 0)
        if df == 0:
            idf = 0.0
        else:
            idf = math.log((self.total_documents + 1) / (df + 1)) + 1  # smoothed IDF
        
        self._idf_cache[word] = idf
        return idf

    def train(self, messages: List[str]):
        """
        Dynamically trains the Naive Bayes model on a list of raw user messages.
        Each message is auto-labeled first to form the training set.
        Uses TF-IDF weighting for improved accuracy.
        """
        # Reset counts for training
        self.vocabulary.clear()
        self.class_counts = {c: 0 for c in self.classes}
        self.word_counts = {c: {} for c in self.classes}
        self.class_total_words = {c: 0 for c in self.classes}
        self.doc_frequency = defaultdict(int)
        self._idf_cache = {}
        self.total_documents = 0
        
        # Populate training data
        training_data: List[Tuple[str, List[str]]] = []
        for msg in messages:
            label = self._auto_label(msg)
            tokens = self._tokenize(msg)
            if tokens:
                training_data.append((label, tokens))
                self.class_counts[label] += 1
                self.total_documents += 1
                
                # Track document frequency
                unique_tokens = set(tokens)
                for t in unique_tokens:
                    self.doc_frequency[t] += 1
                
        # Count words with TF-IDF weighting
        for label, tokens in training_data:
            # Calculate term frequency for this document
            tf_counts = defaultdict(int)
            for word in tokens:
                tf_counts[word] += 1
            
            max_tf = max(tf_counts.values()) if tf_counts else 1
            
            for word, count in tf_counts.items():
                self.vocabulary.add(word)
                # Augmented TF to prevent bias towards long documents
                tf = 0.5 + 0.5 * (count / max_tf)
                idf = self._compute_idf(word)
                tfidf_weight = tf * idf
                
                self.word_counts[label][word] = self.word_counts[label].get(word, 0) + tfidf_weight
                self.class_total_words[label] += tfidf_weight

    def classify(self, text: str) -> str:
        """
        Classifies the input text using Naive Bayes with TF-IDF weighting
        and Laplace smoothing. Returns the predicted class label.
        """
        scores = self.get_confidence_scores(text)
        return max(scores, key=scores.get)

    def get_confidence_scores(self, text: str) -> Dict[str, float]:
        """
        Returns normalized probability scores for all classes.
        Scores sum to 1.0 approximately.
        """
        tokens = self._tokenize(text)
        if not tokens:
            # Fallback based on auto-labeling
            label = self._auto_label(text)
            return {c: (0.85 if c == label else 0.05) for c in self.classes}
            
        total_docs = sum(self.class_counts.values())
        if total_docs == 0:
            # Fallback to auto-label rules
            label = self._auto_label(text)
            return {c: (0.85 if c == label else 0.05) for c in self.classes}
        
        log_probs: Dict[str, float] = {}
        vocab_size = len(self.vocabulary)
        
        for c in self.classes:
            # Calculate prior P(C) with Laplace smoothing
            prior = (self.class_counts[c] + 1) / (total_docs + len(self.classes))
            log_prob = math.log(prior)
            
            # Calculate TF for input tokens
            tf_counts = defaultdict(int)
            for t in tokens:
                tf_counts[t] += 1
            max_tf = max(tf_counts.values()) if tf_counts else 1
            
            # Sum log P(W|C) for each token with TF-IDF
            for token in set(tokens):  # Use set to avoid double counting
                word_weight = self.word_counts[c].get(token, 0)
                word_prob = (word_weight + 1) / (self.class_total_words[c] + vocab_size + 1)
                
                # Apply TF weight from input
                tf = 0.5 + 0.5 * (tf_counts[token] / max_tf)
                idf = self._compute_idf(token)
                
                log_prob += tf * idf * math.log(word_prob)
                
            log_probs[c] = log_prob
        
        # Convert log-probabilities to normalized probabilities
        max_log = max(log_probs.values())
        exp_probs = {c: math.exp(log_probs[c] - max_log) for c in self.classes}
        total = sum(exp_probs.values())
        
        if total == 0:
            label = self._auto_label(text)
            return {c: (0.85 if c == label else 0.05) for c in self.classes}
        
        normalized = {c: round(exp_probs[c] / total, 4) for c in self.classes}
        return normalized

    def get_top_class_confidence(self, text: str) -> Tuple[str, float]:
        """Returns (class_label, confidence_score) for the top prediction."""
        scores = self.get_confidence_scores(text)
        top_class = max(scores, key=scores.get)
        return top_class, scores[top_class]

    def online_learn(self, text: str, correct_label: str):
        """
        Online learning: incrementally update the model with a single
        correctly-labeled example without full retraining.
        """
        tokens = self._tokenize(text)
        if not tokens or correct_label not in self.classes:
            return
        
        self.class_counts[correct_label] += 1
        self.total_documents += 1
        
        # Update document frequency
        unique_tokens = set(tokens)
        for t in unique_tokens:
            self.doc_frequency[t] += 1
        
        # Update word counts with TF-IDF
        tf_counts = defaultdict(int)
        for word in tokens:
            tf_counts[word] += 1
        max_tf = max(tf_counts.values()) if tf_counts else 1
        
        for word, count in tf_counts.items():
            self.vocabulary.add(word)
            tf = 0.5 + 0.5 * (count / max_tf)
            idf = self._compute_idf(word)
            tfidf_weight = tf * idf
            
            self.word_counts[correct_label][word] = (
                self.word_counts[correct_label].get(word, 0) + tfidf_weight
            )
            self.class_total_words[correct_label] += tfidf_weight
        
        # Clear IDF cache since doc frequencies changed
        self._idf_cache = {}
