"""
main.py — Arunika API v4.0
===========================
FastAPI backend with integrated ML Engine, smart confidence scoring,
and enriched AI responses.
"""

import json
import os
import re
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def parse_and_strip_suggestions(text: str):
    """
    Parses suggestions from text in format: [SUGGESTIONS: option1, option2]
    Returns (cleaned_text, suggestions_list).
    """
    if not text:
        return "", []
    suggestions = []
    cleaned_text = text
    
    # Match [SUGGESTIONS: option1, option2]
    match = re.search(r"\[SUGGESTIONS:\s*(.*?)\]", text, re.IGNORECASE | re.DOTALL)
    if match:
        raw_suggestions = match.group(1)
        suggestions = [s.strip() for s in raw_suggestions.split(",") if s.strip()]
        cleaned_text = re.sub(r"\[SUGGESTIONS:\s*(.*?)\]", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        
    return cleaned_text, suggestions

from database import get_db, init_db
from models import (
    Session as DbSession,
    ChatMessage,
    CanvasOutput,
    ParsedItem,
    BrandHistory,
    CorrectionFeedback,
    DictionaryTerm,
    MLMetrics,
)
from parser import OrderParser, format_plain_text
from generator import generate_assistant_reply, generate_correction_reply
from classifier import NaiveBayesClassifier
from ml_engine import MLEngine

# Initialize DB
init_db()

app = FastAPI(title="Arunika API", version="4.0")

# Allow CORS for easy testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize ML components
ml_engine = MLEngine()
classifier = NaiveBayesClassifier()


def _init_ml(db: Session):
    """Initialize ML engine and classifier with DB data."""
    ml_engine.initialize(db)
    
    # Train classifier from chat history
    messages = db.query(ChatMessage).filter(ChatMessage.sender == "admin").all()
    if messages:
        classifier.train([m.message for m in messages])


# Pydantic Schemas
class ParseOrderRequest(BaseModel):
    raw_text: str
    session_id: Optional[int] = None

class SizeQtyItem(BaseModel):
    size: str
    qty: int

class SaveCorrectionRequest(BaseModel):
    session_id: int
    raw_text: str
    previous_brand: Optional[str] = None
    corrected_brand: Optional[str] = None
    previous_color: Optional[str] = None
    corrected_color: Optional[str] = None
    previous_output: Optional[str] = None
    corrected_output: str
    sizes: List[SizeQtyItem]

class SuggestBrandRequest(BaseModel):
    product_type: Optional[str] = None
    color: Optional[str] = None

class DictionaryTermRequest(BaseModel):
    term: str
    normalized_value: str
    category: str


# Root Route
@app.get("/")
def read_root():
    return {
        "status": "success",
        "message": "Arunika AI v4.0 — Garment Order Intelligence Engine",
        "version": "4.0",
        "features": ["ML Classification", "Adaptive Learning", "Smart Confidence", "AI Insights"]
    }


@app.post("/api/parse-order")
def parse_order(payload: ParseOrderRequest, db: Session = Depends(get_db)):
    raw_text = payload.raw_text.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Raw text cannot be empty")
    
    # Initialize ML components
    _init_ml(db)
    
    # 1. Classify the input using ML classifier
    classification, class_confidence = classifier.get_top_class_confidence(raw_text)
    classifier_scores = classifier.get_confidence_scores(raw_text)
    
    # 2. Parse the order
    parser = OrderParser(db_session=db)
    parsed_results = parser.parse(raw_text)
    
    # Check if we parsed any sizes/quantities
    has_sizes = False
    if parsed_results:
        has_sizes = any(len(res.get("sizes", [])) > 0 for res in parsed_results)
        
    is_conversational = not has_sizes
    
    # 3. Handle Session
    session_id = payload.session_id
    if session_id:
        db_sess = db.query(DbSession).filter(DbSession.id == session_id).first()
        if not db_sess:
            db_sess = DbSession(title=raw_text[:30] + "...")
            db.add(db_sess)
            db.commit()
            db.refresh(db_sess)
            session_id = db_sess.id
    else:
        db_sess = DbSession(title=raw_text.split('\n')[0][:30] + "...")
        db.add(db_sess)
        db.commit()
        db.refresh(db_sess)
        session_id = db_sess.id
        
    if is_conversational:
        # Check if it's a database or system question/query
        from question_answering import answer_question
        qa_reply = answer_question(raw_text, db, session_id=session_id)
        
        if qa_reply is not None:
            cleaned_reply, suggestions = parse_and_strip_suggestions(qa_reply)
            # Save chat messages
            admin_msg = ChatMessage(session_id=session_id, sender="admin", message=raw_text)
            assistant_msg = ChatMessage(session_id=session_id, sender="assistant", message=cleaned_reply)
            db.add(admin_msg)
            db.add(assistant_msg)
            db.commit()
            
            return {
                "session_id": session_id,
                "brand": None,
                "brand_source": None,
                "brand_confidence": None,
                "color": None,
                "sizes": [],
                "total_qty": 0,
                "plain_text": None,
                "requires_confirmation": False,
                "suggested_brands": [],
                "assistant_message": cleaned_reply,
                "suggestions": suggestions,
                "is_conversational": True,
                "feedback": None,
                # ML enrichments
                "ml_classification": "CHAT",
                "ml_class_confidence": 1.0,
                "ml_confidence": None,
                "ai_insight": None
            }
            
        # Use classifier result for response type
        assistant_reply_text = generate_assistant_reply(
            raw_text, {}, [], 
            is_conversational=True,
            classification=classification
        )
        cleaned_reply, suggestions = parse_and_strip_suggestions(assistant_reply_text)
        
        # Save chat messages
        admin_msg = ChatMessage(session_id=session_id, sender="admin", message=raw_text)
        assistant_msg = ChatMessage(session_id=session_id, sender="assistant", message=cleaned_reply)
        db.add(admin_msg)
        db.add(assistant_msg)
        db.commit()
        
        return {
            "session_id": session_id,
            "brand": None,
            "brand_source": None,
            "brand_confidence": None,
            "color": None,
            "sizes": [],
            "total_qty": 0,
            "plain_text": None,
            "requires_confirmation": False,
            "suggested_brands": [],
            "assistant_message": cleaned_reply,
            "suggestions": suggestions,
            "is_conversational": True,
            "feedback": None,
            # ML enrichments
            "ml_classification": classification,
            "ml_class_confidence": round(class_confidence, 2),
            "ml_confidence": None,
            "ai_insight": None
        }

    # 4. Process order results
    plain_text_output = format_plain_text(parsed_results)
    total_qty = sum(item["total_qty"] for item in parsed_results)
    db_sess.total_qty = total_qty
    db.commit()
    
    first_res = parsed_results[0]
    
    # 5. ML Brand prediction
    suggested_brands_data = []
    if first_res["requires_confirmation"]:
        suggested_brands_data = ml_engine.get_top_brands(
            first_res["product_type"], first_res["color"]
        )
        # Update brand with ML prediction if not detected
        if not first_res["brand"]:
            predicted_brand, pred_conf = ml_engine.predict_brand(
                first_res["product_type"], first_res["color"]
            )
            first_res["brand"] = predicted_brand
            first_res["brand_confidence"] = pred_conf
    
    # 6. Calculate ML confidence
    ml_confidence = ml_engine.calculate_confidence(
        parser_has_brand=first_res["brand_source"] == "detected",
        parser_has_color=first_res["color"] is not None,
        parser_has_sizes=len(first_res["sizes"]) > 0,
        classifier_confidence=class_confidence,
        brand_confidence=first_res["brand_confidence"],
        brand_source=first_res["brand_source"]
    )
    
    # 7. Generate AI insight
    ai_insight = ml_engine.generate_ai_insight(
        first_res["product_type"] or "BAJU",
        first_res["color"] or "BLACK",
        first_res["brand"] or ""
    )
    
    # 8. Record prediction in metrics
    ml_engine.record_prediction()
    
    # 9. Generate assistant reply with ML data
    # Format suggested_brands for backward compatibility
    suggested_brand_names = [
        b["brand"] if isinstance(b, dict) else b 
        for b in suggested_brands_data
    ]
    
    generator_input = {
        "brand": first_res["brand"],
        "color": first_res["color"],
        "total_qty": total_qty,
        "plain_text": plain_text_output,
        "requires_confirmation": first_res["requires_confirmation"]
    }
    
    assistant_reply_text = generate_assistant_reply(
        raw_text, generator_input, suggested_brands_data,
        is_conversational=False,
        classification=classification,
        ml_confidence=ml_confidence,
        ai_insight=ai_insight
    )
    cleaned_reply, suggestions = parse_and_strip_suggestions(assistant_reply_text)
    
    # 10. Save chat messages
    admin_msg = ChatMessage(session_id=session_id, sender="admin", message=raw_text)
    assistant_msg = ChatMessage(session_id=session_id, sender="assistant", message=cleaned_reply)
    db.add(admin_msg)
    db.add(assistant_msg)
    db.commit()
    
    # 11. Save to canvas_outputs with ML data
    canvas = CanvasOutput(
        session_id=session_id,
        raw_text=raw_text,
        clean_output=plain_text_output,
        brand=first_res["brand"],
        brand_source=first_res["brand_source"],
        brand_confidence=first_res["brand_confidence"],
        color=first_res["color"],
        product_type=first_res["product_type"],
        total_qty=total_qty,
        requires_confirmation=first_res["requires_confirmation"],
        ml_confidence=ml_confidence["overall"],
        classifier_result=json.dumps(classifier_scores)
    )
    db.add(canvas)
    db.commit()
    db.refresh(canvas)
    
    # 12. Save parsed items
    for res in parsed_results:
        for size_item in res["sizes"]:
            parsed_item = ParsedItem(
                canvas_output_id=canvas.id,
                brand=res["brand"],
                color=res["color"],
                size=size_item["size"],
                qty=size_item["qty"]
            )
            db.add(parsed_item)
            
        # Update brand_history
        if res["brand_source"] == "detected" and res["brand"]:
            hist = db.query(BrandHistory).filter(
                BrandHistory.brand_name == res["brand"],
                BrandHistory.product_type == res["product_type"],
                BrandHistory.color == res["color"]
            ).first()
            if hist:
                hist.usage_count += 1
            else:
                new_hist = BrandHistory(
                    brand_name=res["brand"],
                    product_type=res["product_type"],
                    color=res["color"],
                    usage_count=1
                )
                db.add(new_hist)
                
    db.commit()
    
    # Build enriched response
    return {
        "session_id": session_id,
        "brand": first_res["brand"],
        "brand_source": first_res["brand_source"],
        "brand_confidence": first_res["brand_confidence"],
        "color": first_res["color"],
        "sizes": first_res["sizes"],
        "total_qty": total_qty,
        "plain_text": plain_text_output,
        "requires_confirmation": first_res["requires_confirmation"],
        "suggested_brands": suggested_brands_data,
        "assistant_message": cleaned_reply,
        "suggestions": suggestions,
        "is_conversational": False,
        "feedback": None,
        # ML enrichments
        "ml_classification": classification,
        "ml_class_confidence": round(class_confidence, 2),
        "ml_confidence": ml_confidence,
        "ai_insight": ai_insight
    }


@app.post("/api/save-correction")
def save_correction(payload: SaveCorrectionRequest, db: Session = Depends(get_db)):
    # Initialize ML
    _init_ml(db)
    
    # Save correction feedback
    feedback = CorrectionFeedback(
        raw_text=payload.raw_text,
        previous_brand=payload.previous_brand,
        corrected_brand=payload.corrected_brand,
        previous_color=payload.previous_color,
        corrected_color=payload.corrected_color,
        previous_output=payload.previous_output,
        corrected_output=payload.corrected_output
    )
    db.add(feedback)
    
    # Update active canvas output
    last_canvas = db.query(CanvasOutput).filter(
        CanvasOutput.session_id == payload.session_id
    ).order_by(CanvasOutput.id.desc()).first()
    
    if last_canvas:
        last_canvas.brand = payload.corrected_brand
        last_canvas.brand_source = "user_confirmed"
        last_canvas.brand_confidence = 1.0
        last_canvas.clean_output = payload.corrected_output
        last_canvas.requires_confirmation = False
        
        new_total_qty = sum(item.qty for item in payload.sizes)
        last_canvas.total_qty = new_total_qty
        
        # Delete old parsed_items and insert new ones
        db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).delete()
        for s in payload.sizes:
            parsed_item = ParsedItem(
                canvas_output_id=last_canvas.id,
                brand=payload.corrected_brand,
                color=payload.corrected_color or last_canvas.color,
                size=s.size,
                qty=s.qty
            )
            db.add(parsed_item)
            
        # Update session total_qty
        session = db.query(DbSession).filter(DbSession.id == payload.session_id).first()
        if session:
            session.total_qty = new_total_qty
            
    # Update brand history
    if payload.corrected_brand:
        product_type = last_canvas.product_type if last_canvas else "BAJU"
        color = payload.corrected_color or (last_canvas.color if last_canvas else "BLACK")
        
        hist = db.query(BrandHistory).filter(
            BrandHistory.brand_name == payload.corrected_brand,
            BrandHistory.product_type == product_type,
            BrandHistory.color == color
        ).first()
        if hist:
            hist.usage_count += 2
        else:
            new_hist = BrandHistory(
                brand_name=payload.corrected_brand,
                product_type=product_type,
                color=color,
                usage_count=2
            )
            db.add(new_hist)
            
    db.commit()
    
    # Record correction in ML engine and generate feedback
    ml_engine.record_correction(db, payload.previous_brand, payload.corrected_brand)
    learning_feedback = ml_engine.generate_learning_feedback(
        payload.previous_brand or "", payload.corrected_brand or ""
    )
    ml_stats = ml_engine.get_ml_stats()
    
    # Generate correction reply
    correction_reply = generate_correction_reply(
        learning_feedback, payload.corrected_brand or "", ml_stats
    )
    
    # Save correction reply as assistant message
    assistant_msg = ChatMessage(
        session_id=payload.session_id,
        sender="assistant",
        message=correction_reply
    )
    db.add(assistant_msg)
    db.commit()
    
    return {
        "status": "success",
        "message": "Feedback saved and learned successfully",
        "learning_feedback": learning_feedback,
        "ml_stats": {
            "accuracy_percentage": ml_stats["accuracy_percentage"],
            "total_predictions": ml_stats["total_predictions"],
            "total_corrections": ml_stats["total_corrections"]
        }
    }


@app.get("/api/sessions")
def list_sessions(db: Session = Depends(get_db)):
    sessions = db.query(DbSession).order_by(DbSession.updated_at.desc()).all()
    return [
        {
            "id": s.id,
            "title": s.title,
            "total_qty": s.total_qty,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat()
        }
        for s in sessions
    ]


@app.get("/api/sessions/{session_id}")
def get_session_details(session_id: int, db: Session = Depends(get_db)):
    session = db.query(DbSession).filter(DbSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    _init_ml(db)
        
    messages = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.asc()).all()
    last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
    
    canvas_data = None
    if last_canvas:
        items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
        
        # Get ML brand suggestions if needed
        suggested_brands = []
        if last_canvas.requires_confirmation:
            suggested_brands = ml_engine.get_top_brands(
                last_canvas.product_type or "BAJU",
                last_canvas.color or "BLACK"
            )
        
        canvas_data = {
            "id": last_canvas.id,
            "raw_text": last_canvas.raw_text,
            "clean_output": last_canvas.clean_output,
            "brand": last_canvas.brand,
            "brand_source": last_canvas.brand_source,
            "brand_confidence": last_canvas.brand_confidence,
            "color": last_canvas.color,
            "product_type": last_canvas.product_type,
            "total_qty": last_canvas.total_qty,
            "requires_confirmation": last_canvas.requires_confirmation,
            "suggested_brands": suggested_brands,
            "sizes": [{"size": it.size, "qty": it.qty} for it in items],
            "ml_confidence": last_canvas.ml_confidence
        }
        
    return {
        "id": session.id,
        "title": session.title,
        "total_qty": session.total_qty,
        "messages": [
            {
                "sender": m.sender,
                "message": m.message,
                "created_at": m.created_at.isoformat()
            }
            for m in messages
        ],
        "canvas_output": canvas_data
    }


@app.get("/api/ml-stats")
def get_ml_stats(db: Session = Depends(get_db)):
    """Get ML performance metrics for AI Insights dashboard."""
    _init_ml(db)
    stats = ml_engine.get_ml_stats()
    return stats


@app.get("/api/ml-insights/{session_id}")
def get_ml_insights(session_id: int, db: Session = Depends(get_db)):
    """Get ML insights for a specific session."""
    _init_ml(db)
    
    last_canvas = db.query(CanvasOutput).filter(
        CanvasOutput.session_id == session_id
    ).order_by(CanvasOutput.id.desc()).first()
    
    if not last_canvas:
        return {"insight": None, "ml_confidence": None}
    
    insight = ml_engine.generate_ai_insight(
        last_canvas.product_type or "BAJU",
        last_canvas.color or "BLACK",
        last_canvas.brand or ""
    )
    
    return {
        "insight": insight,
        "ml_confidence": last_canvas.ml_confidence,
        "classifier_result": json.loads(last_canvas.classifier_result) if last_canvas.classifier_result else None
    }


@app.post("/api/suggest-brand")
def suggest_brand(payload: SuggestBrandRequest, db: Session = Depends(get_db)):
    _init_ml(db)
    brand, conf = ml_engine.predict_brand(
        payload.product_type or "BAJU",
        payload.color or "BLACK"
    )
    top_brands = ml_engine.get_top_brands(
        payload.product_type or "BAJU",
        payload.color or "BLACK"
    )
    return {"brand": brand, "confidence": conf, "top_brands": top_brands}


@app.get("/api/dictionary")
def get_dictionary(db: Session = Depends(get_db)):
    terms = db.query(DictionaryTerm).order_by(DictionaryTerm.category.asc(), DictionaryTerm.term.asc()).all()
    return [
        {
            "id": t.id,
            "term": t.term,
            "normalized_value": t.normalized_value,
            "category": t.category
        }
        for t in terms
    ]


@app.post("/api/dictionary")
def add_dictionary_term(payload: DictionaryTermRequest, db: Session = Depends(get_db)):
    term_upper = payload.term.strip().upper()
    norm_upper = payload.normalized_value.strip().upper()
    cat = payload.category.strip().lower()
    
    if not term_upper or not norm_upper:
        raise HTTPException(status_code=400, detail="Term and normalized value cannot be empty")
        
    exists = db.query(DictionaryTerm).filter(DictionaryTerm.term == term_upper).first()
    if exists:
        exists.normalized_value = norm_upper
        exists.category = cat
    else:
        new_term = DictionaryTerm(term=term_upper, normalized_value=norm_upper, category=cat)
        db.add(new_term)
        
    db.commit()
    return {"status": "success", "message": f"Kata '{term_upper}' berhasil disimpan"}


@app.delete("/api/sessions")
def clear_sessions(db: Session = Depends(get_db)):
    db.query(ParsedItem).delete()
    db.query(CanvasOutput).delete()
    db.query(ChatMessage).delete()
    db.query(DbSession).delete()
    db.commit()
    return {"status": "success", "message": "Semua riwayat pesanan berhasil dihapus"}
