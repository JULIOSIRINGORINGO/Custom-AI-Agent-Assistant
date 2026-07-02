import os
import re
from datetime import datetime
from typing import Optional
from sqlalchemy import func
from models import Session as DbSession, ChatMessage, CanvasOutput, BrandHistory, DictionaryTerm

# Pattern to check if the message looks like an order (contains size-quantity patterns)
SIZE_REGEX_STR = r"(?:S|M|L|XL|XXL|2XL|3XL|4XL|5XL)"
SIZE_QTY_PATTERN = re.compile(
    r"\b(" + SIZE_REGEX_STR + r")\s*[-:=/x]?\s*(\d+)\b",
    re.IGNORECASE
)

def answer_question(raw_text: str, db_session, session_id: Optional[int] = None) -> Optional[str]:
    """
    Parses conversational questions in Indonesian. If a valid Gemini API Key is present,
    uses Gemini for dynamic, smart, context-aware answers.
    Otherwise, falls back to the rule-based local answer engine.
    Returns None if it is not a system/database query.
    """
    raw_upper = raw_text.upper().strip()
    
    # If the text matches size-quantity pattern, it is an order, not a question/query.
    if SIZE_QTY_PATTERN.search(raw_upper):
        return None

    # Check for Gemini API key
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key and api_key.strip():
        try:
            # Dynamically query database context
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

            # 4. Model Performance stats
            from ml_engine import MLEngine
            ml_engine = MLEngine()
            stats = ml_engine.get_ml_stats()
            accuracy = stats.get("accuracy_percentage", 100.0)
            total_pred = stats.get("total_predictions", 0)
            total_corr = stats.get("total_corrections", 0)

            # 5. Session details
            session_info = "Belum ada pesanan dicatat di sesi ini."
            if session_id:
                last_canvas = db_session.query(CanvasOutput).filter(CanvasOutput.session_id == session_id).order_by(CanvasOutput.id.desc()).first()
                if last_canvas:
                    session_info = f"Merek: {last_canvas.brand or 'Tidak terdeteksi'}, Warna: {last_canvas.color or 'Tidak terdeteksi'}, Total: {last_canvas.total_qty or 0} pcs"

            # 6. Fetch recent chat history
            history_msgs = []
            if session_id:
                history_msgs = db_session.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.desc()).limit(6).all()
                history_msgs.reverse()

            history_text = ""
            for m in history_msgs:
                role = "Pengguna" if m.sender == "admin" else "Asisten (Arunika AI)"
                history_text += f"{role}: {m.message}\n"

            # Setup Gemini generative AI SDK
            import google.generativeai as genai
            genai.configure(api_key=api_key.strip())
            
            # Setup generation configuration
            generation_config = {
                "temperature": 0.5,
                "top_p": 0.95,
                "max_output_tokens": 1024,
            }
            
            model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                generation_config=generation_config,
            )

            # Build system and context prompt
            system_prompt = f"""
Anda adalah **Arunika AI v4.0** 🧠, asisten cerdas khusus administrasi pesanan garment.
Tugas Anda adalah memproses pesanan baju/pakaian dan menjawab pertanyaan pengguna seputar data di database.

Aturan Penting Gaya Komunikasi:
1. Berbicaralah dalam Bahasa Indonesia yang ramah, sopan, santai, dan alami (hindari bahasa robotik atau kaku). Gunakan sapaan bersahabat seperti 'Kak' atau 'Admin'.
2. Jawab pertanyaan pengguna menggunakan DATA NYATA dari Database lokal berikut. Jangan mengarang informasi.
3. Jawablah secara padat, informatif, dan relevan sesuai dengan pertanyaan.

=== KONTEKS DATABASE REAL-TIME ===
- Total kuantitas pesanan terdaftar: {total_qty} pcs
- Jumlah sesi pesanan: {total_sessions}
- Merek terpopuler saat ini: {", ".join(top_brands) if top_brands else "Belum ada riwayat"}
- Warna terpopuler saat ini: {", ".join(top_colors) if top_colors else "Belum ada riwayat"}
- Akurasi model prediksi AI: {accuracy}% (dari {total_pred} kali prediksi, dengan {total_corr} kali koreksi oleh pengguna)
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

=== RIWAYAT PERCAKAPAN SINGKAT ===
{history_text}

=== PERTANYAAN PENGGUNA SEKARANG ===
Pengguna: {raw_text}

Asisten (Arunika AI):
"""
            # Generate reply
            response = model.generate_content(system_prompt)
            reply = response.text.strip()
            
            # Simple check if Gemini generated content but did not answer
            if reply:
                return reply
        except Exception as e:
            print(f"Gemini API Error, falling back to local QA: {e}")

    # Fallback to local rule-based system
    return answer_question_local(raw_text, db_session, session_id)


def answer_question_local(raw_text: str, db_session, session_id: Optional[int] = None) -> Optional[str]:
    """
    Fallback local question answering system with static Indonesian templates
    and conditional suggestions.
    """
    raw_upper = raw_text.upper().strip()

    # 1. Kueri Akurasi / Performa Model AI
    accuracy_keywords = ["AKURASI", "PERFORMA", "PERFORMANCE", "TINGKAT AKURASI", "PERSEN AKURASI", "MODEL STATUS"]
    if any(k in raw_upper for k in accuracy_keywords):
        from ml_engine import MLEngine
        ml_engine = MLEngine()
        stats = ml_engine.get_ml_stats()
        accuracy = stats.get("accuracy_percentage", 100.0)
        total_pred = stats.get("total_predictions", 0)
        total_corr = stats.get("total_corrections", 0)
        
        # Skenario ini selesai, tidak perlu tombol saran (sesuai request hanya jika diperlukan)
        return (
            f"🤖 **Status Performa Model AI:**\n"
            f"- Tingkat Akurasi: **{accuracy}%**\n"
            f"- Total Prediksi: **{total_pred} kali**\n"
            f"- Koreksi dipelajari: **{total_corr} kali**\n\n"
            f"Model asisten AI ini terus belajar secara dinamis setiap kali Anda melakukan koreksi pada Kanvas! 📈"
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
            return "🏆 **Daftar Merek Terpopuler:**\n\n" + "\n".join(lines) + "\n\nMerek di atas dipelajari secara otomatis dari riwayat pesanan Anda."
        else:
            return "Belum ada riwayat merek terpopuler saat ini. Silakan mulai melakukan pesanan agar sistem dapat mempelajarinya!"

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
            return "🎨 **Daftar Warna Terpopuler:**\n\n" + "\n".join(lines) + "\n\nWarna di atas dipelajari secara otomatis dari riwayat pesanan Anda."
        else:
            return "Belum ada riwayat warna terpopuler saat ini."

    # 5. Kueri Cara Hapus Riwayat
    delete_keywords = ["HAPUS RIWAYAT", "CARA HAPUS", "BERSIHKAN CHAT", "BERSIHKAN RIWAYAT"]
    if any(k in raw_upper for k in delete_keywords):
        # Tambahkan saran kelanjutan yang mungkin relevan secara terbatas
        return (
            "🗑️ **Cara Menghapus Riwayat Pesanan:**\n\n"
            "Untuk menghapus seluruh riwayat percakapan dan rekap pesanan di database:\n"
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
