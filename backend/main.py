"""
main.py — Arunika API v4.0
===========================
FastAPI backend with integrated ML Engine, smart confidence scoring,
and enriched AI responses.
"""

import json
import os
import re
import base64
import uuid
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from ocr_reader import HandwritingOCRReader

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
    User,
)
from parser import OrderParser, format_plain_text
from generator import generate_assistant_reply, generate_correction_reply
from classifier import NaiveBayesClassifier
from ml_engine import MLEngine

# Security & Google Auth Imports
import jwt
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Security

security = HTTPBearer(auto_error=False)
JWT_SECRET = os.getenv("JWT_SECRET", "arunika_secret_jwt_key_2026")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "493277419506-bvuq0hracr12pt28oclnh6262j9mriqv.apps.googleusercontent.com")

def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Security(security), db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        email: str = payload.get("email")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
        
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def get_current_user_optional(credentials: Optional[HTTPAuthorizationCredentials] = Security(security), db: Session = Depends(get_db)):
    if not credentials:
        return None
    
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        email: str = payload.get("email")
        if email is None:
            return None
    except Exception:
        return None
        
    return db.query(User).filter(User.email == email).first()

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
    raw_text: str = ""
    session_id: Optional[int] = None
    image_data: Optional[str] = None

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


class GoogleLoginPayload(BaseModel):
    credential: str

@app.post("/api/auth/google")
def google_auth(payload: GoogleLoginPayload, db: Session = Depends(get_db)):
    token = payload.credential
    try:
        # Verify the Google ID Token
        idinfo = id_token.verify_oauth2_token(token, google_requests.Request(), GOOGLE_CLIENT_ID)
        
        # Verify issuer
        if idinfo['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
            raise ValueError('Wrong issuer.')
            
        google_id = idinfo['sub']
        email = idinfo['email']
        name = idinfo.get('name')
        picture = idinfo.get('picture')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid Google token: {str(e)}")
        
    # Check if user exists
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # Create user
        user = User(
            google_id=google_id,
            email=email,
            name=name,
            picture=picture
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        # Update user profile info from Google
        user.name = name
        user.picture = picture
        user.google_id = google_id
        db.commit()
        db.refresh(user)
        
    # Generate local JWT token
    token_payload = {
        "user_id": user.id,
        "email": user.email,
        "name": user.name
    }
    local_jwt = jwt.encode(token_payload, JWT_SECRET, algorithm="HS256")
    
    return {
        "status": "success",
        "token": local_jwt,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "picture": user.picture
        }
    }



@app.post("/api/chat-stream")
async def chat_stream(
    payload: ParseOrderRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Streaming chat endpoint returning Server-Sent Events (SSE).
    Uses a hybrid intent router:
    - ORDER: parses, saves to canvas, and Gemini streams order confirmation.
    - MIXED: parses, saves to canvas, and Gemini streams answers to user questions while confirming.
    - CORRECTION: Gemini uses update_session_order tool to modify DB and streams confirmation.
    - CHAT: Gemini streams answers (with tool support if needed).
    Logs all completed user-assistant chat turns to DB for local training datasets.
    """
    from fastapi.responses import StreamingResponse
    from question_answering import chat_stream_generator, SIZE_QTY_PATTERN
    
    raw_text = payload.raw_text.strip()
    session_id = payload.session_id
    user_id = current_user.id if current_user else None
    
    # 1. Handle Session
    if session_id:
        if current_user:
            db_sess = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id == current_user.id).first()
        else:
            db_sess = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id.is_(None)).first()
            
        if not db_sess:
            db_sess = DbSession(title=raw_text.split('\n')[0][:30] + "...", user_id=user_id)
            db.add(db_sess)
            db.commit()
            db.refresh(db_sess)
            session_id = db_sess.id
    else:
        db_sess = DbSession(title=raw_text.split('\n')[0][:30] + "...", user_id=user_id)
        db.add(db_sess)
        db.commit()
        db.refresh(db_sess)
        session_id = db_sess.id

    # 2. Hybrid Intent Router
    raw_upper = raw_text.upper().strip()
    has_size_qty = SIZE_QTY_PATTERN.search(raw_upper) is not None
    
    _init_ml(db)
    classification, class_confidence = classifier.get_top_class_confidence(raw_text)
    
    is_question = "?" in raw_text or any(k in raw_upper for k in ["BERAPA", "BISA", "KIRIM", "TANYA", "APA", "BANTU", "MIN", "ADMIN", "HALO", "HELO", "HI"])
    
    intent = "CHAT"
    if has_size_qty:
        if is_question:
            intent = "MIXED"
        else:
            intent = "ORDER"
    else:
        correction_keywords = ["GANTI", "HARUSNYA", "UBAH", "SALAH", "REVISI", "WARNA JADI", "MEREK JADI", "UKURAN JADI"]
        is_correction = any(k in raw_upper for k in correction_keywords) or classification == "ORDER"
        if is_correction and session_id:
            last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
            if last_canvas:
                intent = "CORRECTION"
            else:
                intent = "CHAT"
        else:
            intent = "CHAT"

    async def sse_generator():
        nonlocal intent
        accumulated_text = ""
        canvas_output_to_send = None
        
        # A. Pre-process if ORDER or MIXED
        if intent in ["ORDER", "MIXED"]:
            parser = OrderParser(db_session=db)
            parsed_results = parser.parse(raw_text)
            
            if parsed_results:
                plain_text_output = format_plain_text(parsed_results)
                total_qty = sum(item["total_qty"] for item in parsed_results)
                db_sess.total_qty = total_qty
                db.commit()
                
                first_res = parsed_results[0]
                
                suggested_brands_data = []
                if first_res["requires_confirmation"]:
                    suggested_brands_data = ml_engine.get_top_brands(
                        first_res["product_type"], first_res["color"]
                    )
                    if not first_res["brand"]:
                        predicted_brand, pred_conf = ml_engine.predict_brand(
                            first_res["product_type"], first_res["color"]
                        )
                        first_res["brand"] = predicted_brand
                        first_res["brand_confidence"] = pred_conf
                
                ml_confidence = ml_engine.calculate_confidence(
                    parser_has_brand=first_res["brand_source"] == "detected",
                    parser_has_color=first_res["color"] is not None,
                    parser_has_sizes=len(first_res["sizes"]) > 0,
                    classifier_confidence=class_confidence,
                    brand_confidence=first_res["brand_confidence"],
                    brand_source=first_res["brand_source"]
                )
                
                ai_insight = ml_engine.generate_ai_insight(
                    first_res["product_type"] or "BAJU",
                    first_res["color"] or "BLACK",
                    first_res["brand"] or "",
                    db_session=db,
                    user_id=user_id
                )
                
                ml_engine.record_prediction()
                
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
                    classifier_result=json.dumps(classifier.get_confidence_scores(raw_text))
                )
                db.add(canvas)
                db.commit()
                db.refresh(canvas)
                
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
                
                canvas_output_to_send = {
                    "id": canvas.id,
                    "raw_text": raw_text,
                    "clean_output": plain_text_output,
                    "brand": first_res["brand"],
                    "brand_source": first_res["brand_source"],
                    "brand_confidence": first_res["brand_confidence"],
                    "color": first_res["color"],
                    "product_type": first_res["product_type"],
                    "total_qty": total_qty,
                    "requires_confirmation": first_res["requires_confirmation"],
                    "suggested_brands": suggested_brands_data,
                    "sizes": [{"size": it["size"], "qty": it["qty"]} for it in first_res["sizes"]],
                    "ml_confidence": ml_confidence
                }
        
        # B. Call Gemini Chat Stream Generator
        current_source_model = "gemini"  # Default fallback
        try:
            async for chunk in chat_stream_generator(raw_text, db, session_id=session_id, current_user=current_user):
                if "token" in chunk:
                    accumulated_text += chunk["token"]
                if "source_model" in chunk:
                    current_source_model = chunk["source_model"]
                yield f"data: {json.dumps(chunk)}\n\n"
        except Exception as stream_err:
            print(f"Error during sse streaming: {stream_err}")
            yield f"data: {json.dumps({'token': '⚠️ Maaf Kak, terjadi gangguan pada jaringan atau server stream AI. Silakan coba kirim ulang.'})}\n\n"
            
        # Process tag updates
        from question_answering import parse_and_execute_update_tag
        cleaned_accumulated = parse_and_execute_update_tag(accumulated_text, session_id, db)
        if len(cleaned_accumulated) < len(accumulated_text):
            accumulated_text = cleaned_accumulated
            # Force fetching updated canvas and sending to client
            intent = "CORRECTION"

        # C. Post-process CORRECTION: fetch updated canvas if modified
        if intent == "CORRECTION" or canvas_output_to_send is None:
            db.expire_all()
            last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
            if last_canvas:
                items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
                canvas_output_to_send = {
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
                    "suggested_brands": [],
                    "sizes": [{"size": it.size, "qty": it.qty} for it in items],
                    "ml_confidence": {"overall": last_canvas.ml_confidence, "level": "high"} if last_canvas.ml_confidence else None
                }
        
        # D. Yield canvas output
        if canvas_output_to_send:
            yield f"data: {json.dumps({'canvas': canvas_output_to_send})}\n\n"
            
        # E. Process suggestions
        cleaned_reply, suggestions = parse_and_strip_suggestions(accumulated_text)
        if suggestions:
            yield f"data: {json.dumps({'suggestions': suggestions})}\n\n"
            
        # F. Save Chat messages and AI memory for Qwen training dataset
        if accumulated_text.strip():
            cleaned_message, _ = parse_and_strip_suggestions(accumulated_text)
            
            yield f"data: {json.dumps({'cleaned_text': cleaned_message})}\n\n"
            
            user_msg = ChatMessage(session_id=session_id, sender="admin", message=raw_text)
            assistant_msg = ChatMessage(session_id=session_id, sender="assistant", message=cleaned_message)
            db.add(user_msg)
            db.add(assistant_msg)
            db.commit()
            
            # Only save memory if generated by cloud models (gemini or openrouter)
            if current_source_model in ["gemini", "openrouter"]:
                from question_answering import save_ai_memory
                save_ai_memory(db, raw_text, cleaned_message, current_source_model)
            
        # G. Yield session_id
        yield f"data: {json.dumps({'session_id': session_id})}\n\n"
        
    return StreamingResponse(sse_generator(), media_type="text/event-stream")


@app.post("/api/parse-order")
def parse_order(payload: ParseOrderRequest, db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user_optional)):
    raw_text = payload.raw_text.strip()
    image_data = payload.image_data
    
    # Process image if provided
    if image_data:
        try:
            # Handle base64 prefix if present (e.g., "data:image/png;base64,...")
            if "," in image_data:
                header, encoded = image_data.split(",", 1)
            else:
                encoded = image_data
                
            img_bytes = base64.b64decode(encoded)
            file_ext = ".png"
            if "jpeg" in image_data.lower() or "jpg" in image_data.lower():
                file_ext = ".jpg"
                
            uploads_dir = os.path.join(os.path.dirname(__file__), "uploads")
            os.makedirs(uploads_dir, exist_ok=True)
            
            file_name = f"upload_{uuid.uuid4().hex}{file_ext}"
            file_path = os.path.join(uploads_dir, file_name)
            
            with open(file_path, "wb") as f:
                f.write(img_bytes)
                
            # Use OCR reader
            ocr_reader = HandwritingOCRReader()
            extracted_text = ocr_reader.read_image_text(file_path)
            
            # Combine text
            if extracted_text:
                if raw_text:
                    raw_text = f"{raw_text}\n[Teks dari Gambar]: {extracted_text}"
                else:
                    raw_text = extracted_text
                    
        except Exception as e:
            print(f"Error processing image: {e}")
            if not raw_text:
                raise HTTPException(status_code=400, detail="Failed to process image and no text provided")
 
    if not raw_text:
        raise HTTPException(status_code=400, detail="Text or image is required")
    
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
    user_id = current_user.id if current_user else None
    
    if session_id:
        if current_user:
            db_sess = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id == current_user.id).first()
        else:
            db_sess = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id.is_(None)).first()
            
        if not db_sess:
            db_sess = DbSession(title=raw_text.split('\n')[0][:30] + "...", user_id=user_id)
            db.add(db_sess)
            db.commit()
            db.refresh(db_sess)
            session_id = db_sess.id
    else:
        db_sess = DbSession(title=raw_text.split('\n')[0][:30] + "...", user_id=user_id)
        db.add(db_sess)
        db.commit()
        db.refresh(db_sess)
        session_id = db_sess.id
        
    if is_conversational:
        # Check if it's a database or system question/query
        from question_answering import answer_question
        qa_reply = answer_question(raw_text, db, session_id=session_id, current_user=current_user)
        
        if qa_reply is not None:
            # Process tag updates
            from question_answering import parse_and_execute_update_tag
            cleaned_qa_reply = parse_and_execute_update_tag(qa_reply, session_id, db)
            tag_executed = len(cleaned_qa_reply) < len(qa_reply)
            
            cleaned_reply, suggestions = parse_and_strip_suggestions(cleaned_qa_reply)
            # Save chat messages
            admin_msg = ChatMessage(session_id=session_id, sender="admin", message=raw_text)
            assistant_msg = ChatMessage(session_id=session_id, sender="assistant", message=cleaned_reply)
            db.add(admin_msg)
            db.add(assistant_msg)
            db.commit()
            
            # Fetch updated canvas if modified
            brand_val = None
            brand_src = None
            brand_conf = None
            color_val = None
            sizes_val = []
            qty_val = 0
            pt_val = None
            req_conf = False
            
            if tag_executed:
                last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
                if last_canvas:
                    items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
                    brand_val = last_canvas.brand
                    brand_src = last_canvas.brand_source
                    brand_conf = last_canvas.brand_confidence
                    color_val = last_canvas.color
                    sizes_val = [{"size": it.size, "qty": it.qty} for it in items]
                    qty_val = last_canvas.total_qty
                    pt_val = last_canvas.clean_output
                    req_conf = last_canvas.requires_confirmation
            
            return {
                "session_id": session_id,
                "brand": brand_val,
                "brand_source": brand_src,
                "brand_confidence": brand_conf,
                "color": color_val,
                "sizes": sizes_val,
                "total_qty": qty_val,
                "plain_text": pt_val,
                "requires_confirmation": req_conf,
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
        first_res["brand"] or "",
        db_session=db,
        user_id=user_id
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
def save_correction(payload: SaveCorrectionRequest, db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user_optional)):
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
    if current_user:
        last_canvas = db.query(CanvasOutput).join(DbSession).filter(
            CanvasOutput.session_id == payload.session_id,
            DbSession.user_id == current_user.id
        ).order_by(CanvasOutput.id.desc()).first()
    else:
        last_canvas = db.query(CanvasOutput).join(DbSession).filter(
            CanvasOutput.session_id == payload.session_id,
            DbSession.user_id.is_(None)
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
        if current_user:
            session = db.query(DbSession).filter(DbSession.id == payload.session_id, DbSession.user_id == current_user.id).first()
        else:
            session = db.query(DbSession).filter(DbSession.id == payload.session_id, DbSession.user_id.is_(None)).first()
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
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sessions = db.query(DbSession).filter(DbSession.user_id == current_user.id).order_by(DbSession.updated_at.desc()).all()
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
def get_session_details(session_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user_optional)):
    if current_user:
        session = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id == current_user.id).first()
    else:
        session = db.query(DbSession).filter(DbSession.id == session_id, DbSession.user_id.is_(None)).first()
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
def get_ml_insights(session_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user_optional)):
    """Get ML insights for a specific session."""
    _init_ml(db)
    
    if current_user:
        last_canvas = db.query(CanvasOutput).join(DbSession).filter(
            CanvasOutput.session_id == session_id,
            DbSession.user_id == current_user.id
        ).order_by(CanvasOutput.id.desc()).first()
    else:
        last_canvas = db.query(CanvasOutput).join(DbSession).filter(
            CanvasOutput.session_id == session_id,
            DbSession.user_id.is_(None)
        ).order_by(CanvasOutput.id.desc()).first()
    
    if not last_canvas:
        return {"insight": None, "ml_confidence": None}
    
    insight = ml_engine.generate_ai_insight(
        last_canvas.product_type or "BAJU",
        last_canvas.color or "BLACK",
        last_canvas.brand or "",
        db_session=db,
        user_id=current_user.id if current_user else None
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
def clear_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Delete parsed items belonging to user's sessions
    db.query(ParsedItem).filter(
        ParsedItem.canvas_output_id.in_(
            db.query(CanvasOutput.id).join(DbSession).filter(DbSession.user_id == current_user.id)
        )
    ).delete(synchronize_session=False)
    
    # Delete canvas outputs belonging to user's sessions
    db.query(CanvasOutput).filter(
        CanvasOutput.session_id.in_(
            db.query(DbSession.id).filter(DbSession.user_id == current_user.id)
        )
    ).delete(synchronize_session=False)
    
    # Delete chat messages belonging to user's sessions
    db.query(ChatMessage).filter(
        ChatMessage.session_id.in_(
            db.query(DbSession.id).filter(DbSession.user_id == current_user.id)
        )
    ).delete(synchronize_session=False)
    
    # Delete user's sessions
    db.query(DbSession).filter(DbSession.user_id == current_user.id).delete(synchronize_session=False)
    db.commit()
    return {"status": "success", "message": "Semua riwayat pesan Anda berhasil dihapus"}

# Trigger reload to load updated .env configurations
