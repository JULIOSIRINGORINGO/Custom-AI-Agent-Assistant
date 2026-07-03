from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String, nullable=False)
    total_qty = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")
    canvas_outputs = relationship("CanvasOutput", back_populates="session", cascade="all, delete-orphan")
    user = relationship("User", back_populates="sessions")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    google_id = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=True)
    picture = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    sender = Column(String, nullable=False)  # 'admin' or 'assistant'
    message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("Session", back_populates="messages")


class CanvasOutput(Base):
    __tablename__ = "canvas_outputs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    raw_text = Column(String, nullable=False)
    clean_output = Column(String, nullable=False)
    brand = Column(String, nullable=True)
    brand_source = Column(String, nullable=True)  # 'detected', 'suggested', 'user_confirmed', 'unknown'
    brand_confidence = Column(Float, nullable=True)
    color = Column(String, nullable=True)
    product_type = Column(String, nullable=True)
    total_qty = Column(Integer, nullable=True)
    requires_confirmation = Column(Boolean, default=False)
    # New ML fields
    ml_confidence = Column(Float, nullable=True)
    classifier_result = Column(String, nullable=True)  # JSON string of classifier scores
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("Session", back_populates="canvas_outputs")
    parsed_items = relationship("ParsedItem", back_populates="canvas_output", cascade="all, delete-orphan")


class BrandHistory(Base):
    __tablename__ = "brand_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    brand_name = Column(String, nullable=False)
    product_type = Column(String, nullable=True)
    color = Column(String, nullable=True)
    usage_count = Column(Integer, default=1)
    last_used_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CorrectionFeedback(Base):
    __tablename__ = "correction_feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    raw_text = Column(String, nullable=False)
    previous_brand = Column(String, nullable=True)
    corrected_brand = Column(String, nullable=True)
    previous_color = Column(String, nullable=True)
    corrected_color = Column(String, nullable=True)
    previous_output = Column(String, nullable=True)
    corrected_output = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DictionaryTerm(Base):
    __tablename__ = "dictionary_terms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    term = Column(String, nullable=False, unique=True)
    normalized_value = Column(String, nullable=False)
    category = Column(String, nullable=False)  # 'color', 'size', 'noise'
    created_at = Column(DateTime, default=datetime.utcnow)


class ParsedItem(Base):
    __tablename__ = "parsed_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    canvas_output_id = Column(Integer, ForeignKey("canvas_outputs.id"), nullable=False)
    brand = Column(String, nullable=True)
    color = Column(String, nullable=True)
    size = Column(String, nullable=False)
    qty = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    canvas_output = relationship("CanvasOutput", back_populates="parsed_items")


class MLMetrics(Base):
    """Tracks ML model performance metrics over time."""
    __tablename__ = "ml_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String, nullable=False)  # YYYY-MM-DD
    total_predictions = Column(Integer, default=0)
    total_corrections = Column(Integer, default=0)
    accuracy_rate = Column(Float, default=1.0)
    details_json = Column(Text, nullable=True)  # JSON for additional breakdowns
    created_at = Column(DateTime, default=datetime.utcnow)


class AIMemory(Base):
    """
    Stores high-quality Q&A pairs from cloud AI (Gemini/OpenRouter) responses.
    Used as few-shot context examples to teach local Ollama LLM
    how to respond in the same style without requiring fine-tuning.
    """
    __tablename__ = "ai_memories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_query = Column(Text, nullable=False)
    ai_response = Column(Text, nullable=False)
    source_model = Column(String(50), nullable=True)  # 'gemini', 'openrouter', etc.
    created_at = Column(DateTime, default=datetime.utcnow)

