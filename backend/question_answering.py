import os
import re
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import func, desc
from models import Session as DbSession, ChatMessage, CanvasOutput, BrandHistory, DictionaryTerm, AIMemory
from google import genai
from google.genai import types
from arunika_brain import SYSTEM_INSTRUCTION_TEMPLATE
from database import SessionLocal


# Pattern to check if the message looks like an order (contains size-quantity patterns)
SIZE_REGEX_STR = r"(?:S|M|L|XL|XXL|2XL|3XL|4XL|5XL)"
SIZE_QTY_PATTERN = re.compile(
    r"\b(" + SIZE_REGEX_STR + r")\s*[-:=/x]?\s*(\d+)\b",
    re.IGNORECASE
)

def call_openrouter_fallback(system_prompt: str) -> Optional[str]:
    """
    Calls the OpenRouter API as a fallback if the primary Gemini API fails.
    Tries a list of up to 5 models sequentially until one succeeds.
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key or not api_key.strip():
        return None

    # Ambil model pilihan dari env sebagai prioritas pertama, sisanya default 5 model
    env_model = os.getenv("OPENROUTER_MODEL")
    fallback_models = []
    if env_model and env_model.strip():
        fallback_models.append(env_model.strip())
        
    default_fallbacks = [
        "google/gemini-2.5-flash",
        "meta-llama/llama-3.3-70b-instruct",
        "deepseek/deepseek-chat",
        "meta-llama/llama-3.1-8b-instruct:free",
        "mistralai/mistral-7b-instruct:free"
    ]
    
    for m in default_fallbacks:
        if m not in fallback_models:
            fallback_models.append(m)

    # Batasi maksimal 5 model agar pencarian cadangan tidak terlalu lambat
    fallback_models = fallback_models[:5]
    
    import requests
    for model in fallback_models:
        try:
            print(f"Attempting OpenRouter fallback using model {model}...")
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key.strip()}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:3000",
                    "X-Title": "Arunika AI",
                },
                json={
                    "model": model,
                    "messages": [
                        {"role": "user", "content": system_prompt}
                    ],
                    "temperature": 0.5,
                    "max_tokens": 1024
                },
                timeout=5  # Timeout dipercepat menjadi 5 detik agar respons lebih responsif jika gagal
            )
            if response.status_code == 200:
                data = response.json()
                reply = data["choices"][0]["message"]["content"].strip()
                if reply:
                    print(f"OpenRouter fallback successful using model: {model}!")
                    return reply
            else:
                print(f"OpenRouter API ({model}) returned error status {response.status_code}: {response.text}")
        except Exception as e:
            print(f"Error calling OpenRouter model {model}: {e}")
            
    print("All OpenRouter fallback models failed.")
    return None


def call_ollama_local(system_prompt: str, few_shot_examples: List[Dict[str, str]]) -> Optional[str]:
    """
    Calls a local Ollama LLM as a fallback when all cloud APIs are unavailable.
    Uses few-shot examples from AIMemory to teach the local model how to respond
    in the same style as cloud AI without requiring fine-tuning.
    """
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip()
    model = os.getenv("OLLAMA_MODEL", "arunika:latest").strip()

    # Build chat messages with few-shot context
    messages = []
    messages.append({
        "role": "system",
        "content": (
            "Anda adalah Arunika AI, asisten cerdas administrasi pesanan garment. "
            "Tirulah gaya bahasa dan format jawaban dari contoh-contoh percakapan berikut ini."
        )
    })

    # Inject few-shot examples from AI memory
    for ex in few_shot_examples:
        messages.append({"role": "user", "content": ex["query"]})
        messages.append({"role": "assistant", "content": ex["response"]})

    # Append the actual user prompt
    messages.append({"role": "user", "content": system_prompt})

    import requests
    try:
        print(f"Attempting local Ollama call using model {model}...")
        response = requests.post(
            url=f"{base_url}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 512
                }
            },
            timeout=60
        )
        if response.status_code == 200:
            data = response.json()
            reply = data.get("message", {}).get("content", "").strip()
            if reply:
                print(f"Ollama local LLM successful using model: {model}!")
                return reply
        else:
            print(f"Ollama returned error status {response.status_code}: {response.text}")
    except Exception as e:
        print(f"Ollama local LLM is not running or failed: {e}")
    return None


def save_ai_memory(db_session, user_query: str, ai_response: str, source_model: str):
    """
    Saves a high-quality Q&A pair from cloud AI to the ai_memories table.
    This data is later used as few-shot examples for the local Ollama LLM.
    Avoids saving duplicate queries.
    """
    try:
        # Skip saving if the query is too short or response is empty
        if len(user_query.strip()) < 5 or not ai_response.strip():
            return

        # Do not save error or system warning responses to memory
        if "⚠️" in ai_response or "tidak dikonfigurasi" in ai_response.lower() or "error" in ai_response.lower():
            return

        # Check if a similar query already exists in memory
        existing = db_session.query(AIMemory).filter(
            func.upper(AIMemory.user_query) == user_query.upper().strip()
        ).first()
        if existing:
            return

        memory = AIMemory(
            user_query=user_query.strip(),
            ai_response=ai_response.strip(),
            source_model=source_model
        )
        db_session.add(memory)
        db_session.commit()
        print(f"AI Memory saved: '{user_query[:40]}...' (source: {source_model})")
    except Exception as e:
        db_session.rollback()
        print(f"Error saving AI memory: {e}")


def get_few_shot_context(db_session, max_examples: int = 3) -> List[Dict[str, str]]:
    """
    Retrieves recent high-quality Q&A pairs from AIMemory table
    to be used as few-shot context examples for local Ollama LLM.
    """
    try:
        memories = db_session.query(AIMemory).order_by(
            desc(AIMemory.created_at)
        ).limit(max_examples).all()

        return [
            {"query": m.user_query, "response": m.ai_response}
            for m in reversed(memories)  # Oldest first for natural conversation flow
        ]
    except Exception as e:
        print(f"Error fetching AI memory: {e}")
        return []


def get_realtime_db_stats() -> str:
    """
    Dapatkan ringkasan total pesanan terdaftar di sistem, merek terpopuler, warna terpopuler, dan tingkat akurasi model AI.
    """
    from database import SessionLocal
    from sqlalchemy import func
    from models import CanvasOutput, Session as DbSession, BrandHistory
    from ml_engine import MLEngine
    
    db = SessionLocal()
    try:
        # 1. Total qty
        total_qty = db.query(func.sum(CanvasOutput.total_qty)).scalar() or 0
        total_sessions = db.query(DbSession).count()
        
        # 2. Top Brands
        top_brands_data = db.query(
            BrandHistory.brand_name, func.sum(BrandHistory.usage_count)
        ).group_by(BrandHistory.brand_name).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()
        top_brands = [f"{b[0]} ({int(b[1])} kali)" for b in top_brands_data if b[0]]
        
        # 3. Top Colors
        top_colors_data = db.query(
            BrandHistory.color, func.sum(BrandHistory.usage_count)
        ).group_by(BrandHistory.color).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()
        top_colors = [f"{c[0]} ({int(c[1])} kali)" for c in top_colors_data if c[0]]
        
        return (
            f"=== DATA REAL-TIME DATABASE ===\n"
            f"- Total Qty Terdaftar: {total_qty} pcs\n"
            f"- Jumlah Sesi Pesanan: {total_sessions}\n"
            f"- Merek Terpopuler: {', '.join(top_brands) if top_brands else 'Belum ada data'}\n"
            f"- Warna Terpopuler: {', '.join(top_colors) if top_colors else 'Belum ada data'}\n"
        )
    except Exception as e:
        return f"Gagal mengambil data dari database: {str(e)}"
    finally:
        db.close()


def get_current_session_order(session_id: int) -> str:
    """
    Ambil rincian pesanan berjalan untuk ID sesi tertentu (merek, warna, rincian ukuran, total kuantitas).
    
    Args:
        session_id: ID sesi pesanan yang ingin diperiksa.
    """
    from database import SessionLocal
    from models import CanvasOutput, ParsedItem
    
    db = SessionLocal()
    try:
        last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
        if not last_canvas:
            return f"Tidak ada pesanan aktif yang tercatat untuk ID sesi {session_id}."
            
        items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
        size_details = ", ".join([f"{it.size}: {it.qty}" for it in items])
        
        return (
            f"=== RINCIAN PESANAN SESI {session_id} ===\n"
            f"- Merek: {last_canvas.brand or 'Belum terdeteksi'}\n"
            f"- Warna: {last_canvas.color or 'Belum terdeteksi'}\n"
            f"- Tipe Produk: {last_canvas.product_type or 'BAJU'}\n"
            f"- Rincian Ukuran: {size_details or 'Kosong'}\n"
            f"- Total Kuantitas: {last_canvas.total_qty or 0} pcs\n"
        )
    except Exception as e:
        return f"Gagal mengambil rincian pesanan: {str(e)}"
    finally:
        db.close()


def update_session_order(session_id: int, brand: Optional[str] = None, color: Optional[str] = None, sizes: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Perbarui rincian merek, warna, atau ukuran dari pesanan aktif dalam database untuk sesi tertentu.
    Gunakan ini untuk melakukan koreksi/update ketika user memintanya lewat chat.
    
    Args:
        session_id: ID sesi pesanan yang ingin diperbarui.
        brand: Nama merek baru (opsional, contoh: "NSA PREMIUM", "GILDAN").
        color: Nama warna baru (opsional, contoh: "BLACK", "WHITE").
        sizes: List dictionary berisi rincian ukuran dan jumlah baru (opsional, contoh: [{"size": "M", "qty": 5}, {"size": "L", "qty": 10}]).
    """
    from database import SessionLocal
    from models import CanvasOutput, ParsedItem, Session as DbSession
    
    db = SessionLocal()
    try:
        last_canvas = db.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
        if not last_canvas:
            return f"Gagal memperbarui: Tidak ada data pesanan aktif untuk sesi {session_id}."
        
        if brand:
            last_canvas.brand = brand.upper().strip()
            last_canvas.brand_source = "user_confirmed"
            last_canvas.brand_confidence = 1.0
            
        if color:
            last_canvas.color = color.upper().strip()
            
        if sizes is not None:
            # Hapus item ukuran lama
            db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).delete()
            
            new_total = 0
            for s in sizes:
                size_name = str(s.get("size")).upper().strip()
                qty = int(s.get("qty", 0))
                new_total += qty
                
                parsed_item = ParsedItem(
                    canvas_output_id=last_canvas.id,
                    brand=last_canvas.brand,
                    color=last_canvas.color,
                    size=size_name,
                    qty=qty
                )
                db.add(parsed_item)
            
            last_canvas.total_qty = new_total
            
            # Update session total_qty
            session = db.query(DbSession).filter(DbSession.id == session_id).first()
            if session:
                session.total_qty = new_total
        else:
            # Re-sync parsed items brand & color
            items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
            for it in items:
                if brand:
                    it.brand = brand.upper().strip()
                if color:
                    it.color = color.upper().strip()
                    
        # Regenerate clean plain text
        items = db.query(ParsedItem).filter(ParsedItem.canvas_output_id == last_canvas.id).all()
        parts = [last_canvas.brand or "MEREK", last_canvas.color or "WARNA"]
        for it in items:
            parts.append(f"{it.size} {it.qty}")
        parts.append(f"TOTAL {last_canvas.total_qty or 0} PCS")
        last_canvas.clean_output = "\n".join(parts)
        
        db.commit()
        
        updated_fields = []
        if brand: updated_fields.append(f"Merek -> {brand.upper()}")
        if color: updated_fields.append(f"Warna -> {color.upper()}")
        if sizes is not None: updated_fields.append(f"Ukuran -> {len(sizes)} jenis")
        
        return f"Berhasil memperbarui database pesanan sesi {session_id}: {', '.join(updated_fields)}."
    except Exception as e:
        db.rollback()
        return f"Gagal memperbarui pesanan di database: {str(e)}"
    finally:
        db.close()


def parse_and_execute_update_tag(text: str, session_id: int, db_session) -> str:
    """
    Parses [UPDATE_ORDER: brand="...", color="...", sizes=[...]] tag from text,
    executes update_session_order, and returns the cleaned text.
    """
    if not text:
        return text
        
    import re
    import ast
    import json
    
    # Pattern to match the content of the tag anywhere in the text
    pattern = r"\[UPDATE_ORDER:\s*(.*?)\s*\]"
    match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    if not match:
        return text
        
    params_str = match.group(1)
    brand_val = None
    color_val = None
    sizes_val = None
    
    brand_match = re.search(r'brand\s*=\s*[\'"](.*?)[\'"]', params_str, re.IGNORECASE)
    if brand_match:
        brand_val = brand_match.group(1).strip()
        
    color_match = re.search(r'color\s*=\s*[\'"](.*?)[\'"]', params_str, re.IGNORECASE)
    if color_match:
        color_val = color_match.group(1).strip()
        
    sizes_match = re.search(r'sizes\s*=\s*(\[.*?\])', params_str, re.IGNORECASE)
    if sizes_match:
        try:
            # Try parsing with ast.literal_eval first (more lenient with Python/unquoted keys)
            sizes_val = ast.literal_eval(sizes_match.group(1))
        except Exception:
            try:
                # Replace single quotes with double quotes for valid JSON
                json_str = sizes_match.group(1).replace("'", '"')
                sizes_val = json.loads(json_str)
            except Exception as e:
                print(f"Error parsing sizes list in tag: {e}")
            
    # Execute update
    if brand_val or color_val or sizes_val is not None:
        try:
            update_session_order(session_id, brand=brand_val, color=color_val, sizes=sizes_val)
        except Exception as e:
            print(f"Error executing update_session_order from tag: {e}")
            
    # Remove tag from text globally while preserving suggestions
    cleaned_text = re.sub(r"\[UPDATE_ORDER:\s*.*?\s*\]", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    return cleaned_text


def is_querying_restricted_stats(raw_text: str) -> bool:
    raw_upper = raw_text.upper().strip()
    restricted_keywords = [
        "AKURASI", "PERFORMA", "ACCURACY", "PERFORMANCE", "TINGKAT AKURASI", "PERSEN AKURASI", "MODEL STATUS",
        "TOTAL PESANAN", "TOTAL QTY", "TOTAL PCS", "TOTAL ORDER", "BERAPA PCS", "BERAPA TOTAL", "BERAPA BANYAK PESANAN",
        "JUMLAH PESANAN", "JUMLAH PCS", "MEREK TERPOPULER", "BRAND TERPOPULER", "WARNA TERPOPULER",
        "MEREK PALING LAKU", "WARNA PALING LAKU", "STATISTIK", "DATABASE", "DATA PENJUALAN", "RINGKASAN PESANAN",
        "SUMMARY OF ORDERS"
    ]
    is_this_session = any(k in raw_upper for k in ["SESI INI", "PESANAN INI", "SEKARANG"])
    if is_this_session:
        return False
    return any(k in raw_upper for k in restricted_keywords)


def _build_system_prompt(raw_text: str, db_session, session_id: Optional[int] = None, current_user: Optional[Any] = None) -> Optional[str]:
    """
    Builds the system prompt with real-time database context.
    Returns None if the database context cannot be fetched.
    """
    try:
        if current_user:
            guest_guard = ""
            # 1. Total quantities
            total_qty = db_session.query(func.sum(CanvasOutput.total_qty)).scalar() or 0
            total_sessions = db_session.query(DbSession).count()

            # 2. Top Brands
            top_brands_data = db_session.query(
                BrandHistory.brand_name, func.sum(BrandHistory.usage_count)
            ).group_by(BrandHistory.brand_name).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()
            top_brands = [f"{b[0]} ({int(b[1])} kali)" for b in top_brands_data if b[0]]

            # 3. Top Colors
            top_colors_data = db_session.query(
                BrandHistory.color, func.sum(BrandHistory.usage_count)
            ).group_by(BrandHistory.color).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()
            top_colors = [f"{c[0]} ({int(c[1])} kali)" for c in top_colors_data if c[0]]
            
            db_context = f"""- Total kuantitas pesanan terdaftar: {total_qty} pcs
- Jumlah sesi pesanan: {total_sessions}
- Merek terpopuler saat ini: {", ".join(top_brands) if top_brands else "Belum ada riwayat"}
- Warna terpopuler saat ini: {", ".join(top_colors) if top_colors else "Belum ada riwayat"}"""
        else:
            guest_guard = (
                "## KEAMANAN & PANDUAN GUEST MODE (SANGAT PENTING)\n"
                "- PENGGUNA SAAT INI ADALAH GUEST / TAMU (BELUM LOGIN).\n"
                "- Anda DILARANG membagikan informasi rahasia perusahaan seperti total pesanan terdaftar, jumlah sesi pesanan, akurasi prediksi, merek terpopuler, warna terpopuler, atau statistik database lainnya.\n"
                "- JANGAN gunakan istilah teknis seperti 'statistik database' atau 'metrik database' dalam jawaban Anda kepada pengguna karena terlalu kaku.\n"
                "- Jika pengguna meminta data statistik atau ringkasan pesanan sistem, Anda WAJIB menolak secara sangat ramah dan menjelaskan bahwa saat ini mereka sedang berada dalam Mode Tamu (Guest) sehingga data percakapan dan kanvas kerjanya belum tercatat secara permanen.\n"
                "- Sarankan mereka untuk login terlebih dahulu menggunakan tombol 'Login dengan Google' di sidebar kiri agar seluruh riwayat percakapan dan kanvas pesanan mereka tercatat dan tersimpan secara aman.\n"
                "- Di akhir jawaban penolakan Anda, Anda WAJIB menyertakan tag pilihan cepat `[SUGGESTIONS: Login dengan Google]` di baris paling akhir jawaban Anda."
            )
            db_context = "- Informasi statistik dinonaktifkan untuk mode Guest."

        # Session details
        session_info = "Belum ada pesanan dicatat di sesi ini."
        if session_id:
            last_canvas = db_session.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
            if last_canvas:
                session_info = f"Merek: {last_canvas.brand or 'Tidak terdeteksi'}, Warna: {last_canvas.color or 'Tidak terdeteksi'}, Total: {last_canvas.total_qty or 0} pcs"

        # Fetch recent chat history
        history_msgs = []
        if session_id:
            history_msgs = db_session.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.desc()).limit(6).all()
            history_msgs.reverse()

        history_text = ""
        for m in history_msgs:
            role = "Pengguna" if m.sender == "admin" else "Asisten (Arunika AI)"
            history_text += f"{role}: {m.message}\n"

        return f"""
Anda adalah **Arunika AI v4.0** 🧠, asisten cerdas khusus administrasi pesanan garment.
Tugas Anda adalah memproses pesanan baju/pakaian dan menjawab pertanyaan pengguna seputar data di database.

Aturan Penting Gaya Komunikasi:
1. Berbicaralah dalam Bahasa Indonesia yang ramah, sopan, santai, dan alami (hindari bahasa robotik atau kaku). Gunakan sapaan bersahabat seperti 'Kak' atau 'Admin'.
2. Jawab pertanyaan pengguna menggunakan DATA NYATA dari Database lokal berikut. Jangan mengarang informasi.
3. Jawablah secara padat, informatif, dan relevan sesuai dengan pertanyaan.

=== KONTEKS DATABASE REAL-TIME ===
{db_context}
- Informasi pesanan sesi saat ini (ID Sesi: {session_id}): {session_info}

=== PANDUAN PENGGUNAAN ===
- Cara Input Pesanan: Ketik langsung rincian baju, contoh: `NSA PREMIUM BLACK S1 M5 L6` atau format daftar nama.
- Cara Hapus Riwayat: Beritahu pengguna untuk mengeklik ikon tempat sampah merah 🗑️ di bagian bawah sidebar kiri.

=== ATURAN SARAN PERNYATAAN (QUICK REPLIES) ===
Anda bisa menyarankan 1 hingga 3 tombol pilihan cepat (suggestions) di akhir balasan Anda untuk membantu pengguna melanjutkan percakapan dengan mudah.
- FORMAT: Letakkan tag ini di baris paling akhir balasan Anda: `[SUGGESTIONS: Opsi 1, Opsi 2]` (pisahkan opsi dengan koma).
- KETENTUAN MUNCUL:
  * **HANYA munculkan saran jika Anda membutuhkan konfirmasi, klarifikasi, atau jika pengguna menanyakan hal yang memiliki kelanjutan penting** (misalnya ketika pengguna bertanya cara order, tawarkan pilihan: 'Berapa total pesanan', 'Merek terpopuler').
  * **JANGAN munculkan saran setiap saat.** Jika pengguna hanya bertanya hal sederhana yang jawabannya sudah lengkap dan selesai (misal: "Berapa total pesanan?" -> "Total pesanan adalah 18 pcs"), maka **JANGAN** menyertakan tag saran ini sama sekali.
  * Opsi saran harus singkat (1-4 kata saja).

=== ATURAN KOREKSI KANVAS (WAJIB) ===
Jika pengguna meminta Anda untuk mengubah merek, warna, atau rincian ukuran pesanan berjalan di Kanvas (misal: "ganti warnanya jadi merah", "ubah merek jadi Gildan", "tambah ukuran L sebanyak 5 pcs"), Anda wajib memicu perubahan tersebut dengan cara menambahkan tag tindakan berikut di baris paling akhir balasan Anda:
`[UPDATE_ORDER: brand="MEREK_BARU", color="WARNA_BARU", sizes=[{{"size": "UKURAN", "qty": JUMLAH}}]]`
- Isi parameter yang ingin diubah saja.
- Contoh jika pengguna ingin mengubah warna menjadi merah: `[UPDATE_ORDER: color="RED"]`
- Contoh jika pengguna ingin mengubah merek menjadi Gildan: `[UPDATE_ORDER: brand="GILDAN"]`
- Contoh jika pengguna ingin mengganti/menambah rincian ukuran: `[UPDATE_ORDER: sizes=[{{"size": "M", "qty": 10}}, {{"size": "L", "qty": 5}}]]`

=== RIWAYAT PERCAKAPAN SINGKAT ===
{history_text}

=== PERTANYAAN PENGGUNA SEKARANG ===
Pengguna: {raw_text}

Asisten (Arunika AI):
"""
    except Exception as e:
        print(f"Error building system prompt: {e}")
        return None


async def chat_stream_generator(
    raw_text: str,
    db_session,
    session_id: Optional[int] = None,
    current_user: Optional[Any] = None
):
    """
    Asynchronous generator yielding dict tokens and ending with updated canvas outputs
    and quick reply suggestions. Supports tool calling dynamically.
    """
    offline_mode = os.getenv("OFFLINE_MODE", "False").strip().lower() == "true"
    if offline_mode:
        print("OFFLINE_MODE is active. Directing to offline fallbacks in streaming QA.")
        system_prompt = _build_system_prompt(raw_text, db_session, session_id, current_user)
        # Try Ollama (Local LLM)
        if system_prompt:
            try:
                few_shot_examples = get_few_shot_context(db_session, max_examples=3)
                reply = call_ollama_local(system_prompt, few_shot_examples or [])
                if reply:
                    yield {"token": reply, "source_model": "ollama"}
                    return
            except Exception as olle:
                print(f"Ollama Fallback stream error: {olle}")
        # Final Local Rule-Based QA
        try:
            reply = answer_question_local(raw_text, db_session, session_id, current_user)
            if reply:
                yield {"token": reply, "source_model": "rule_based"}
                return
        except Exception as le:
            print(f"Local QA Fallback stream error: {le}")
        yield {"token": "⚠️ Maaf Kak, asisten sedang sibuk atau offline saat ini. Silakan coba kirim pesan kembali beberapa saat lagi!", "source_model": "none"}
        return

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not api_key.strip():
        raise ValueError("GEMINI_API_KEY is not configured in .env.")


    try:
        # Initialize Client
        client = genai.Client(api_key=api_key.strip())
        
        # Build user name dynamically
        user_name = "Kak"
        if current_user and getattr(current_user, "name", None):
            user_name = current_user.name

        # Build DB context & guest guard based on auth status
        if current_user:
            guest_guard = ""
            total_qty = db_session.query(func.sum(CanvasOutput.total_qty)).scalar() or 0
            total_sessions = db_session.query(DbSession).count()
            db_context = f"- Total pesanan terdaftar: {total_qty} pcs\n- Jumlah sesi: {total_sessions}\n"
            tools_list = [get_realtime_db_stats, get_current_session_order, update_session_order]
        else:
            guest_guard = (
                "## KEAMANAN & PANDUAN GUEST MODE (SANGAT PENTING)\n"
                "- PENGGUNA SAAT INI ADALAH GUEST / TAMU (BELUM LOGIN).\n"
                "- Anda DILARANG membagikan informasi rahasia perusahaan seperti total pesanan terdaftar, jumlah sesi pesanan, akurasi prediksi, merek terpopuler, warna terpopuler, atau statistik database lainnya.\n"
                "- JANGAN gunakan istilah teknis seperti 'statistik database' atau 'metrik database' dalam jawaban Anda kepada pengguna karena terlalu kaku.\n"
                "- Jika pengguna meminta data statistik atau ringkasan pesanan sistem, Anda WAJIB menolak secara sangat ramah dan menjelaskan bahwa saat ini mereka sedang berada dalam Mode Tamu (Guest) sehingga data percakapan dan kanvas kerjanya belum tercatat secara permanen.\n"
                "- Sarankan mereka untuk login terlebih dahulu menggunakan tombol 'Login dengan Google' di sidebar kiri agar seluruh riwayat percakapan dan kanvas pesanan mereka tercatat dan tersimpan secara aman.\n"
                "- Di akhir jawaban penolakan Anda, Anda WAJIB menyertakan tag pilihan cepat `[SUGGESTIONS: Login dengan Google]` di baris paling akhir jawaban Anda."
            )
            db_context = "- Informasi statistik dinonaktifkan untuk mode Guest."
            tools_list = [get_current_session_order, update_session_order]
        
        active_order_info = ""
        if session_id:
            last_canvas = db_session.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
            if last_canvas:
                active_order_info = f"Merek: {last_canvas.brand or 'Belum terdeteksi'}, Warna: {last_canvas.color or 'Belum terdeteksi'}, Total: {last_canvas.total_qty or 0} pcs"

        if active_order_info:
            db_context += f"\n- Pesanan aktif sesi saat ini (ID: {session_id}): {active_order_info}"

        # Render system instruction
        system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(
            user_name=user_name,
            db_context=db_context,
            guest_guard=guest_guard
        )

        # Retrieve chat history (max 12 messages)
        history_msgs = []
        if session_id:
            history_msgs = db_session.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.desc()).limit(12).all()
            history_msgs.reverse()

        contents = []
        for msg in history_msgs:
            role = "user" if msg.sender == "admin" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.message)]))

        # Append current user prompt
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=raw_text)]))

        # Setup config with tools
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tools_list,
            temperature=0.5
        )

        # Run primary client generation
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=config
        )

        # Map tools to local functions
        available_tools = {
            "get_realtime_db_stats": get_realtime_db_stats,
            "get_current_session_order": get_current_session_order,
            "update_session_order": update_session_order,
        }

        # Resolve function calls
        if response.function_calls:
            model_parts = []
            for fc in response.function_calls:
                model_parts.append(types.Part.from_function_call(name=fc.name, args=fc.args))
            contents.append(types.Content(role="model", parts=model_parts))

            tool_parts = []
            for fc in response.function_calls:
                func_to_call = available_tools.get(fc.name)
                if func_to_call:
                    args = dict(fc.args)
                    if "session_id" not in args and "session_id" in func_to_call.__code__.co_varnames and session_id:
                        args["session_id"] = session_id
                    try:
                        result = func_to_call(**args)
                    except Exception as e:
                        result = f"Error: {str(e)}"
                    tool_parts.append(types.Part.from_function_response(
                        name=fc.name,
                        response={"result": result}
                    ))
            contents.append(types.Content(role="tool", parts=tool_parts))

            # Stream the final generation
            response_stream = client.models.generate_content_stream(
                model="gemini-2.5-flash",
                contents=contents,
                config=config
            )
            for chunk in response_stream:
                if chunk.text:
                    yield {"token": chunk.text, "source_model": "gemini"}
        else:
            # Just stream the text of the first call since it's already generated
            yield {"token": response.text or "", "source_model": "gemini"}

    except Exception as e:
        print(f"Gemini Streaming Error: {e}. Attempting chat stream fallbacks...")
        # Build system prompt for fallback
        system_prompt = _build_system_prompt(raw_text, db_session, session_id, current_user)
        
        # Try OpenRouter
        openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if openrouter_api_key and openrouter_api_key.strip() and system_prompt:
            try:
                reply = call_openrouter_fallback(system_prompt)
                if reply:
                    save_ai_memory(db_session, raw_text, reply, "openrouter")
                    yield {"token": reply, "source_model": "openrouter"}
                    return
            except Exception as ore:
                print(f"OpenRouter Fallback stream error: {ore}")

        # Try Ollama (Local LLM)
        if system_prompt:
            try:
                few_shot_examples = get_few_shot_context(db_session, max_examples=3)
                reply = call_ollama_local(system_prompt, few_shot_examples or [])
                if reply:
                    yield {"token": reply, "source_model": "ollama"}
                    return
            except Exception as olle:
                print(f"Ollama Fallback stream error: {olle}")

        # Final Local Rule-Based QA
        try:
            reply = answer_question_local(raw_text, db_session, session_id, current_user)
            if reply:
                yield {"token": reply, "source_model": "rule_based"}
                return
        except Exception as le:
            print(f"Local QA Fallback stream error: {le}")

        # If everything fails, show a clean, friendly message
        yield {"token": "⚠️ Maaf Kak, asisten sedang sibuk atau offline saat ini. Silakan coba kirim pesan kembali beberapa saat lagi!", "source_model": "none"}


def answer_question(raw_text: str, db_session, session_id: Optional[int] = None, current_user: Optional[Any] = None) -> Optional[str]:
    """
    Parses conversational questions in Indonesian with a 4-tier fallback chain:
    1. Gemini SDK (Cloud Primary via google-genai)
    2. OpenRouter (Cloud Fallback - 5 models)
    3. Ollama Local LLM (Local Smart Fallback - uses AI Memory few-shot)
    4. Local Rule-Based QA Engine (Final Fallback)
    Returns None if it is not a system/database query.
    """
    raw_upper = raw_text.upper().strip()

    # If the text matches size-quantity pattern, it is an order, not a question/query.
    if SIZE_QTY_PATTERN.search(raw_upper):
        return None

    # Check for API keys
    offline_mode = os.getenv("OFFLINE_MODE", "False").strip().lower() == "true"
    if offline_mode:
        has_cloud_api = False
    else:
        api_key = os.getenv("GEMINI_API_KEY")
        openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        has_cloud_api = (api_key and api_key.strip()) or (openrouter_api_key and openrouter_api_key.strip())


    system_prompt = _build_system_prompt(raw_text, db_session, session_id, current_user)

    if has_cloud_api:
        try:
            # ====== Tier 1: Native Gemini SDK ======
            if api_key and api_key.strip():
                try:
                    client = genai.Client(api_key=api_key.strip())
                    
                    user_name = "Kak"
                    if current_user and getattr(current_user, "name", None):
                        user_name = current_user.name
                        
                    # Build DB context & guest guard based on auth status
                    if current_user:
                        guest_guard = ""
                        total_qty = db_session.query(func.sum(CanvasOutput.total_qty)).scalar() or 0
                        total_sessions = db_session.query(DbSession).count()
                        db_context = f"- Total pesanan terdaftar: {total_qty} pcs\n- Jumlah sesi: {total_sessions}\n"
                    else:
                        guest_guard = (
                            "## KEAMANAN & PANDUAN GUEST MODE (SANGAT PENTING)\n"
                            "- PENGGUNA SAAT INI ADALAH GUEST / TAMU (BELUM LOGIN).\n"
                            "- Anda DILARANG membagikan informasi rahasia perusahaan seperti total pesanan terdaftar, jumlah sesi pesanan, akurasi prediksi, merek terpopuler, warna terpopuler, atau statistik database lainnya.\n"
                            "- JANGAN gunakan istilah teknis seperti 'statistik database' atau 'metrik database' dalam jawaban Anda kepada pengguna karena terlalu kaku.\n"
                            "- Jika pengguna meminta data statistik atau ringkasan pesanan sistem, Anda WAJIB menolak secara sangat ramah dan menjelaskan bahwa saat ini mereka sedang berada dalam Mode Tamu (Guest) sehingga data percakapan dan kanvas kerjanya belum tercatat secara permanen.\n"
                            "- Sarankan mereka untuk login terlebih dahulu menggunakan tombol 'Login dengan Google' di sidebar kiri agar seluruh riwayat percakapan dan kanvas pesanan mereka tercatat dan tersimpan secara aman.\n"
                            "- Di akhir jawaban penolakan Anda, Anda WAJIB menyertakan tag pilihan cepat `[SUGGESTIONS: Login dengan Google]` di baris paling akhir jawaban Anda."
                        )
                        db_context = "- Informasi statistik dinonaktifkan untuk mode Guest."
                    
                    active_order_info = ""
                    if session_id:
                        last_canvas = db_session.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
                        if last_canvas:
                            active_order_info = f"Merek: {last_canvas.brand or 'Belum terdeteksi'}, Warna: {last_canvas.color or 'Belum terdeteksi'}, Total: {last_canvas.total_qty or 0} pcs"

                    if active_order_info:
                        db_context += f"\n- Pesanan aktif sesi saat ini (ID: {session_id}): {active_order_info}"

                    system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(
                        user_name=user_name,
                        db_context=db_context,
                        guest_guard=guest_guard
                    )
                    
                    # History
                    history_msgs = []
                    if session_id:
                        history_msgs = db_session.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.desc()).limit(12).all()
                        history_msgs.reverse()

                    contents = []
                    for msg in history_msgs:
                        role = "user" if msg.sender == "admin" else "model"
                        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.message)]))
                    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=raw_text)]))

                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.5,
                            max_output_tokens=1024
                        )
                    )
                    reply = response.text.strip()
                    if reply:
                        # Save to AI Memory for Ollama learning
                        save_ai_memory(db_session, raw_text, reply, "gemini")
                        return reply
                except Exception as e:
                    print(f"Gemini API Error: {e}. Attempting OpenRouter fallback...")

            # ====== Tier 2: OpenRouter Fallback (5 Models) ======
            if openrouter_api_key and openrouter_api_key.strip():
                reply = call_openrouter_fallback(system_prompt)
                if reply:
                    # Save to AI Memory for Ollama learning
                    save_ai_memory(db_session, raw_text, reply, "openrouter")
                    return reply

        except Exception as e:
            print(f"Error in cloud QA module: {e}")

    # ====== Tier 3: Local Ollama LLM (with AI Memory Few-Shot) ======
    if system_prompt:
        try:
            few_shot_examples = get_few_shot_context(db_session, max_examples=3)
            reply = call_ollama_local(system_prompt, few_shot_examples or [])
            if reply:
                return reply
        except Exception as e:
            print(f"Error in Ollama local fallback: {e}")

    # ====== Tier 4: Local Rule-Based QA Engine ======
    return answer_question_local(raw_text, db_session, session_id, current_user)


def answer_question_local(raw_text: str, db_session, session_id: Optional[int] = None, current_user: Optional[Any] = None) -> Optional[str]:
    """
    Fallback local question answering system with static Indonesian templates
    and conditional suggestions.
    """
    raw_upper = raw_text.upper().strip()

    # 0. Guest Guard check for static database metrics queries in local fallback
    if not current_user and is_querying_restricted_stats(raw_text):
        return (
            "Maaf ya Kak, saat ini Kakak sedang berada sebagai Tamu (Guest) dan data percakapan serta kanvas pesanan Kakak "
            "belum tercatat secara permanen. Yuk, silakan login menggunakan tombol **'Login dengan Google'** di sidebar kiri "
            "agar data Kakak dapat tercatat secara aman dan permanen! 😊\n\n"
            "[SUGGESTIONS: Login dengan Google]"
        )

    # 1. Kueri Akurasi / Performa Model AI
    accuracy_keywords = ["AKURASI", "PERFORMA", "PERFORMANCE", "TINGKAT AKURASI", "PERSEN AKURASI", "MODEL STATUS"]
    if any(k in raw_upper for k in accuracy_keywords):
        return (
            "🤖 **Status Performa Model AI (Arunika AI):**\n\n"
            "Sebagai asisten administrasi garment, saya dirancang untuk beroperasi secara presisi dengan merekam "
            "dan mempelajari setiap tindakan koreksi data pesanan yang Kakak lakukan di Kanvas.\n\n"
            "Saya tidak menggunakan indikator persentase akurasi statis, melainkan memproses pesanan "
            "menggunakan pendekatan pembelajaran dinamis (dynamic learning). Setiap koreksi merek, warna, atau "
            "ukuran akan langsung dicatat ke dalam memori kecerdasan lokal untuk meningkatkan ketepatan pembacaan "
            "pada sesi pesanan berikutnya! 📈"
        )

    # 2. Kueri Total Pesanan / Kuantitas Pcs
    total_keywords = ["TOTAL PESANAN", "TOTAL PCS", "TOTAL ORDER", "BERAPA PCS", "BERAPA TOTAL", "BERAPA BANYAK PESANAN", "JUMLAH PESANAN", "JUMLAH PCS"]
    if any(k in raw_upper for k in total_keywords):
        # A. Sesi ini
        is_this_session = any(k in raw_upper for k in ["SESI INI", "PESANAN INI", "SEKARANG"])
        if is_this_session and session_id:
            last_canvas = db_session.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
            if last_canvas:
                return (
                    f"📋 **Rincian Pesanan Sesi Ini:**\n"
                    f"- Merek: **{last_canvas.brand or 'Tidak terdeteksi'}**\n"
                    f"- Warna: **{last_canvas.color or 'Tidak terdeteksi'}**\n"
                    f"- Total Qty: **{last_canvas.total_qty or 0} pcs**\n\n"
                    f"Detail ukuran lengkap dapat dilihat pada panel **Kanvas** di sebelah kanan."
                )
            else:
                return "Belum ada pesanan yang tercatat pada sesi ini. Silakan ketikkan detail pesanan Anda terlebih dahulu!"

        # B. Brand detection
        try:
            all_brands = db_session.query(BrandHistory.brand_name).distinct().all()
            brands_in_db = [b[0].upper() for b in all_brands if b[0]]
        except Exception:
            brands_in_db = []
        for b in ["NSA", "GILDAN", "NEW STATES APPAREL"]:
            if b not in brands_in_db:
                brands_in_db.append(b)

        detected_brand = None
        for b in brands_in_db:
            if b in raw_upper:
                detected_brand = b
                break

        # C. Color detection
        try:
            all_colors = db_session.query(DictionaryTerm.term).filter(DictionaryTerm.category == "color").all()
            colors_in_db = [c[0].upper() for c in all_colors if c[0]]
        except Exception:
            colors_in_db = []
        for c in ["HITAM", "PUTIH", "NAVY", "RED", "MERAH", "BLACK", "WHITE"]:
            if c not in colors_in_db:
                colors_in_db.append(c)

        detected_color = None
        for c in colors_in_db:
            if c in raw_upper:
                detected_color = c
                break

        # D. Time/Date filtering (Hari ini)
        is_today = "HARI INI" in raw_upper or "TODAY" in raw_upper

        # Construct Query
        query = db_session.query(func.sum(CanvasOutput.total_qty))
        if detected_brand:
            query = query.filter(func.upper(CanvasOutput.brand).like(f"%{detected_brand}%"))
        if detected_color:
            query = query.filter(func.upper(CanvasOutput.color) == detected_color)
        if is_today:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            query = query.filter(CanvasOutput.created_at >= today_start)

        total_qty = query.scalar() or 0

        # Sesi count
        sess_query = db_session.query(DbSession)
        if is_today:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            sess_query = sess_query.filter(DbSession.created_at >= today_start)
        sess_count = sess_query.count()

        # Build clean response text
        filter_desc = []
        if detected_brand:
            filter_desc.append(f"merek **{detected_brand}**")
        if detected_color:
            filter_desc.append(f"warna **{detected_color}**")
        if is_today:
            filter_desc.append("hari ini")

        filter_str = " untuk " + " dan ".join(filter_desc) if filter_desc else ""
        
        # Pertanyaan selesai dijawab langsung, tidak butuh suggestions
        return f"Total kuantitas pesanan yang terdaftar di sistem{filter_str} saat ini adalah **{total_qty} pcs** dari total **{sess_count} sesi** pesanan."

    # 3. Kueri Merek/Brand Terpopuler
    brand_keywords = ["MEREK TERPOPULER", "BRAND TERPOPULER", "MEREK TERLARIS", "BRAND TERLARIS", "MEREK PALING BANYAK", "MEREK APA SAJA", "DAFTAR MEREK", "DAFTAR BRAND"]
    if any(k in raw_upper for k in brand_keywords):
        top_brands = db_session.query(
            BrandHistory.brand_name, func.sum(BrandHistory.usage_count)
        ).group_by(BrandHistory.brand_name).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()

        if top_brands:
            lines = []
            for idx, (brand_name, count) in enumerate(top_brands, 1):
                lines.append(f"{idx}. **{brand_name}** ({int(count)} kali digunakan)")
            return "🏆 **Daftar Merek Terpopuler:**\n\n" + "\n".join(lines) + "\n\nMerek di atas dipelajari secara otomatis dari riwayat pesan Anda."
        else:
            return "Belum ada riwayat merek terpopuler saat ini. Silakan mulai mengirim pesan agar sistem dapat mempelajarinya!"

    # 4. Kueri Warna Terpopuler
    color_keywords = ["WARNA TERPOPULER", "WARNA PALING BANYAK", "WARNA APA SAJA", "WARNA TERLARIS", "DAFTAR WARNA"]
    if any(k in raw_upper for k in color_keywords):
        top_colors = db_session.query(
            BrandHistory.color, func.sum(BrandHistory.usage_count)
        ).group_by(BrandHistory.color).order_by(func.sum(BrandHistory.usage_count).desc()).limit(5).all()

        if top_colors:
            lines = []
            for idx, (color, count) in enumerate(top_colors, 1):
                lines.append(f"{idx}. **{color}** ({int(count)} kali digunakan)")
            return "🎨 **Daftar Warna Terpopuler:**\n\n" + "\n".join(lines) + "\n\nWarna di atas dipelajari secara otomatis dari riwayat pesan Anda."
        else:
            return "Belum ada riwayat warna terpopuler saat ini."

    # 5. Kueri Cara Hapus Riwayat
    delete_keywords = ["HAPUS RIWAYAT", "CARA HAPUS", "BERSIHKAN CHAT", "BERSIHKAN RIWAYAT"]
    if any(k in raw_upper for k in delete_keywords):
        # Tambahkan saran kelanjutan yang mungkin relevan secara terbatas
        return (
            "🗑️ **Cara Menghapus Riwayat Pesan:**\n\n"
            "Untuk menghapus seluruh riwayat percakapan dan rekap pesan di database:\n"
            "- Klik tombol tempat sampah merah **'Hapus Riwayat'** 🗑️ yang terletak di bagian paling bawah **Sidebar kiri**.\n"
            "- Konfirmasi tindakan tersebut, dan semua data sesi akan dibersihkan secara instan.\n\n"
            "[SUGGESTIONS: Cara pakai, Berapa total pesanan]"
        )

    # 6. Kueri Bantuan / Cara Order / Format
    help_keywords = ["CARA PAKAI", "CARA ORDER", "CARA MENGGUNAKAN", "FORMAT PESANAN", "CONTOH PESANAN", "PANDUAN", "BANTUAN", "HELP"]
    if any(k in raw_upper for k in help_keywords):
        return (
            "📋 **Panduan Format Pesanan Arunika AI:**\n\n"
            "Anda dapat mengetik pesanan dengan format teks bebas langsung di chat ini. AI akan mengenali rincian secara otomatis.\n\n"
            "**Contoh Format yang Didukung:**\n"
            "1. *Format Langsung (Satu Baris)*\n"
            "   `NSA PREMIUM BLACK S1 M5 L6 XL5 XXL1`\n\n"
            "2. *Format Daftar Nama (List)*\n"
            "   ```\n"
            "   GILDAN SOFTSTYLE NAVY\n"
            "   1. Budi (M)\n"
            "   2. Ani (L)\n"
            "   3. Cici (XL)\n"
            "   ```\n\n"
            "3. *Format Tanpa Merek (Sistem akan otomatis menyarankan/memprediksi merek terpopuler)*\n"
            "   ```\n"
            "   BAJU MERAH\n"
            "   S = 2, M = 3, L = 4\n"
            "   ```\n\n"
            "Silakan ketikkan detail pesanan Anda!\n\n"
            "[SUGGESTIONS: Berapa total pesanan, Siapa kamu]"
        )

    # 7. Kueri Siapa Kamu / Penjelasan
    identity_keywords = ["SIAPA KAMU", "APA ITU ARUNIKA", "KAMU SIAPA", "ARUNIKA AI", "TENTANG KAMU", "BISA APA"]
    if any(k in raw_upper for k in identity_keywords):
        return (
            "Halo! Saya adalah **Arunika AI v4.0** 🧠, asisten cerdas khusus administrasi pesanan garment Anda.\n\n"
            "**Kemampuan utama saya:**\n"
            "1. 📝 **Ekstraksi Otomatis** — Membaca detail merek, warna, ukuran, dan jumlah dari teks WhatsApp bebas Anda.\n"
            "2. 📷 **OCR Gambar** — Mengekstrak coretan pesanan dari unggahan foto (via tombol plus/tambah).\n"
            "3. 📊 **Kanvas Cerdas** — Menyediakan rekap pesanan langsung di panel sebelah kanan untuk disalin atau diedit.\n"
            "4. 🔄 **Pembelajaran Adaptif** — Saya mengingat setiap koreksi merek atau warna yang Anda lakukan di Kanvas untuk menyempurnakan prediksi di kemudian hari.\n\n"
            "Silakan ketikkan pesanan Anda untuk mencobanya! 🚀\n\n"
            "[SUGGESTIONS: Cara pakai, Berapa total pesanan]"
        )

    # Default fallback: return None (this is not a database/system question)
    return None
