"""
generator.py — Arunika AI Response Generator v4.0
===================================================
Generates intelligent, contextual, and personality-rich
assistant responses with ML feedback integration.
"""

import re
import random
from typing import List, Dict, Any, Optional


def generate_assistant_reply(
    raw_text: str,
    first_parsed: Dict[str, Any],
    suggested_brands: List[Any],
    is_conversational: bool = False,
    classification: str = None,
    ml_confidence: Dict[str, Any] = None,
    ai_insight: str = None,
    learning_feedback: str = None
) -> str:
    """
    Generate contextual AI assistant reply with ML confidence and insights.
    """
    # 1. Handle Machine Learning classifications
    if classification == "EXPLANATION":
        return _generate_explanation_reply()
        
    if classification == "OUT_OF_CONTEXT":
        return _generate_out_of_context_reply()

    # 2. Conversational or Chat branch
    if is_conversational or classification == "CHAT":
        return _generate_chat_reply(raw_text)

    # 3. Standard Order parsing branch
    return _generate_order_reply(
        raw_text, first_parsed, suggested_brands,
        ml_confidence, ai_insight, learning_feedback
    )


def generate_correction_reply(
    learning_feedback: str,
    corrected_brand: str,
    ml_stats: Dict[str, Any] = None
) -> str:
    """Generate reply after a correction/learning event."""
    parts = []
    
    if learning_feedback:
        parts.append(learning_feedback)
    else:
        parts.append(f"✅ Koreksi tersimpan! Merek diperbarui menjadi **{corrected_brand}**.")
    
    return "\n\n".join(parts)


def _detect_greeting_and_honorific(raw_text: str):
    """Detect greeting type and honorific from raw text."""
    raw_upper = raw_text.upper()
    
    greeting = "Halo"
    if "SELAMAT PAGI" in raw_upper or (re.search(r"\bPAGI\b", raw_upper) and not re.search(r"\b(KIRIM|PROSES) PAGI\b", raw_upper)):
        greeting = "Selamat pagi"
    elif "SELAMAT SIANG" in raw_upper or re.search(r"\bSIANG\b", raw_upper):
        greeting = "Selamat siang"
    elif "SELAMAT SORE" in raw_upper or re.search(r"\bSORE\b", raw_upper):
        greeting = "Selamat sore"
    elif "SELAMAT MALAM" in raw_upper or re.search(r"\bMALAM\b", raw_upper):
        greeting = "Selamat malam"
    elif any(k in raw_upper for k in ["HALO", "HELO", "HI"]):
        greeting = "Halo"
    
    honorific = ""
    if re.search(r"\bKAK\b", raw_upper):
        honorific = " Kak"
    elif re.search(r"\bBANG\b", raw_upper):
        honorific = " Bang"
    elif re.search(r"\bGAN\b", raw_upper):
        honorific = " Gan"
    elif re.search(r"\bSIS\b", raw_upper):
        honorific = " Sis"
    elif re.search(r"\bMIN\b", raw_upper) or re.search(r"\bADMIN\b", raw_upper):
        honorific = " Admin"
    
    return greeting, honorific


def _generate_explanation_reply() -> str:
    """Generate explanation about the system."""
    return (
        "Halo! Saya adalah **Arunika AI v4.0** 🧠, sistem asisten cerdas berbasis *Machine Learning* yang didesain khusus "
        "untuk membantu mencatat, menghitung, dan merapikan pesanan garment secara otomatis.\n\n"
        "**🤖 Kemampuan AI Saya:**\n"
        "* 📝 **Ekstraksi Otomatis** — Membaca merek, warna, ukuran, dan jumlah dari teks bebas menggunakan NLP\n"
        "* 🧠 **Klasifikasi Cerdas** — TF-IDF Naive Bayes classifier yang memahami konteks pesan Anda\n"
        "* 📷 **OCR Gambar** — Upload foto coretan pesanan dan saya ekstrak teksnya\n"
        "* 📊 **Live Canvas** — Rekap pesanan real-time di panel kanan\n"
        "* 🔄 **Adaptive Learning** — Saya belajar dari setiap koreksi untuk meningkatkan akurasi\n"
        "* 💡 **Brand Prediction** — Memprediksi merek berdasarkan pola pesanan Anda\n"
        "* 📈 **AI Insights** — Dashboard untuk melihat performa dan learning progress saya\n\n"
        "Silakan kirimkan pesanan Anda, dan saya akan menganalisisnya! 🚀"
    )


def _generate_out_of_context_reply() -> str:
    """Generate reply for out-of-context messages, explaining the AI's function."""
    responses = [
        (
            "Mohon maaf Kak, pesan tersebut berada di luar konteks administrasi pesanan garment. 🤔\n\n"
            "Fungsi utama saya di sini adalah membantu Kakak mencatat, menghitung, dan merapikan pesanan pakaian secara otomatis. "
            "Kakak cukup mengetikkan rincian pesanan (seperti nama merek, warna pakaian, dan rincian ukuran), "
            "lalu saya akan secara otomatis mengekstrak data tersebut dan memasukkannya ke panel **Kanvas** di sebelah kanan agar rapi dan siap disalin. 😊"
        ),
        (
            "Hmm, saya belum bisa memproses pesan di luar topik garment Kak. 😅\n\n"
            "Fungsi saya adalah mempermudah pencatatan pesanan baju/kaos Kakak secara otomatis ke dalam data Kanvas. "
            "Kakak cukup mengirimkan rincian pesanan yang berisi nama merek, warna, serta ukuran dan jumlahnya (misalnya: *NSA Premium Hitam M 2, L 3*), "
            "dan saya akan langsung menghitung total kuantitas serta merapikan datanya untuk Kakak!"
        )
    ]
    return random.choice(responses)


def _generate_chat_reply(raw_text: str) -> str:
    """Generate friendly chat response or ask for clarification if input is unclear/gibberish."""
    raw_upper = raw_text.upper().strip()
    
    # Tokenize input into alphanumeric words for exact word checks
    words = set(re.findall(r"\b\w+\b", raw_upper))
    
    # Check if greeting keywords exist as whole words
    has_greeting_text = any(k in words for k in [
        "HALO", "HELO", "HI", "SELAMAT", "PAGI", "SIANG", "SORE", "MALAM", "ASSALAMU", "P", "TEST", "TES"
    ])
    
    # Detect honorifics
    greeting, honorific = _detect_greeting_and_honorific(raw_text)
    
    # Check for other action/system keywords
    has_action_keywords = any(k in raw_upper for k in [
        "PESAN", "TANYA", "LIHAT", "RIWAYAT", "METRIK", "AKURASI", "HELP", "BANTUAN", "KOREKSI", "MEREK", "WARNA"
    ])
    
    if not has_greeting_text and not has_action_keywords:
        # User input is probably unclear/gibberish (e.g. "blabla", "blablabla", "123", etc.)
        unclear_responses = [
            f"Maaf{honorific}, detail pesanannya kurang jelas. Apakah Kakak ingin menginput pesanan garment baru? Silakan infokan nama merek, warna, dan rincian ukurannya ya. 😊",
            f"Hmm, sepertinya detail pesanannya kurang spesifik Kak. Bisa diinfokan nama merek pakaian, warna, dan rincian ukurannya? Contoh: **NSA Premium Hitam M 2, L 3**.",
            f"Maaf Kak, saya belum memahami pesan Anda. Apakah Anda ingin menginput pesanan garment? Silakan kirimkan format rincian pesanan yang ingin diproses ya. Contoh: **Gildan Softstyle Navy S 2, M 3**."
        ]
        return random.choice(unclear_responses)

    name_str = f"{greeting}{honorific}!"
    
    responses = [
        f"{name_str} Ada rincian pesanan garment yang bisa saya bantu catat hari ini? 📋",
        f"{name_str} 👋 Saya siap membantu memproses pesanan Anda. Silakan kirimkan detail pesanan atau tanyakan data pesanan yang ada.",
        f"{name_str} Silakan kirimkan detail pesanan pakaian Anda, dan saya akan merekapnya ke Kanvas. 🚀"
    ]
    
    return random.choice(responses)



def _generate_order_reply(
    raw_text: str,
    first_parsed: Dict[str, Any],
    suggested_brands: List[Any],
    ml_confidence: Dict[str, Any] = None,
    ai_insight: str = None,
    learning_feedback: str = None
) -> str:
    """Generate the main order processing response."""
    raw_upper = raw_text.upper()
    greeting, honorific = _detect_greeting_and_honorific(raw_text)
    
    # Build greeting string
    has_greeting_text = any(k in raw_upper for k in [
        "HALO", "HELO", "HI", "SELAMAT", "PAGI", "SIANG", "SORE", "MALAM"
    ])
    
    if has_greeting_text:
        greeting_str = f"{greeting}{honorific}!"
    elif honorific:
        greeting_str = f"Halo{honorific}!"
    else:
        greeting_str = ""

    # Urgency detection
    urgency_msg = ""
    if any(k in raw_upper for k in ["SECEPATNYA", "BURU-BURU", "KILAT", "URGENT", "CEPAT"]):
        urgency_msg = "⚡ Siap, pesanan ini akan saya prioritaskan untuk segera diproses secepatnya."
    elif "DIPROSES DULUAN" in raw_upper or "BANTU PROSES DULUAN" in raw_upper or "TOLONG DULUAN" in raw_upper:
        urgency_msg = "🔔 Baik, pesanan ini akan dibantu proses duluan ya."
        
    # Time/Day notes
    time_notes = []
    days = ["SENIN", "SELASA", "RABU", "KAMIS", "JUMAT", "SABTU", "MINGGU"]
    for day in days:
        if f"HARI {day}" in raw_upper or f"UNTUK {day}" in raw_upper or f"KIRIM {day}" in raw_upper:
            time_notes.append(f"untuk hari {day.capitalize()}")
    if "BESOK" in raw_upper:
        time_notes.append("untuk besok")
    elif "LUSA" in raw_upper:
        time_notes.append("untuk lusa")
    elif "HARI INI" in raw_upper:
        time_notes.append("untuk hari ini")
        
    time_msg = ""
    if time_notes:
        time_msg = f"📅 Catatan Anda {time_notes[0]} sudah saya tandai."

    # Core content
    brand = first_parsed.get("brand")
    color = first_parsed.get("color", "BLACK")
    total_qty = first_parsed.get("total_qty", 0)
    plain_text = first_parsed.get("plain_text", "")
    requires_confirmation = first_parsed.get("requires_confirmation", False)

    # ML Confidence badge
    confidence_badge = ""
    if ml_confidence:
        overall = ml_confidence.get("overall", 0)
        level = ml_confidence.get("level", "medium")
        pct = round(overall * 100)
        if level == "high":
            confidence_badge = f"🎯 **Confidence: {pct}%** (Tinggi)"
        elif level == "medium":
            confidence_badge = f"🎯 **Confidence: {pct}%** (Sedang)"
        else:
            confidence_badge = f"🎯 **Confidence: {pct}%** (Rendah)"

    # Thinking process narration
    thinking_parts = []
    if ml_confidence:
        parser_score = ml_confidence.get("parser", 0)
        classifier_score = ml_confidence.get("classifier", 0)
        brand_score = ml_confidence.get("brand", 0)
        
        thinking_parts.append(
            f"🧠 *Proses Analisis:*\n"
            f"├ Parser: {round(parser_score * 100)}% "
            f"| Classifier: {round(classifier_score * 100)}% "
            f"| Brand: {round(brand_score * 100)}%"
        )

    # Content message based on parse state
    content_msg = ""
    if requires_confirmation:
        brand_suggest = brand or "NSA PREMIUM"
        if isinstance(suggested_brands, list) and len(suggested_brands) > 0:
            if isinstance(suggested_brands[0], dict):
                brand_suggest = suggested_brands[0].get("brand", brand_suggest)
            elif isinstance(suggested_brands[0], str):
                brand_suggest = suggested_brands[0]
        
        content_msg = (
            f"Saya mendeteksi rincian ukuran untuk warna **{color}** sebanyak **{total_qty} pcs**, "
            f"namun nama mereknya belum tertulis di pesan Anda. 🤔\n\n"
            f"Apakah pesanan ini ingin menggunakan merek **{brand_suggest}**? "
            f"Anda bisa langsung klik salah satu pilihan merek terpopuler di bawah ini, atau menyesuaikannya secara detail lewat panel **Kanvas** di sebelah kanan:"
        )
    else:
        content_msg = (
            f"Mantap! Saya berhasil mendata pesanan untuk merek **{brand}** warna **{color}** "
            f"dengan total **{total_qty} pcs**. 🛒\n\n"
            f"Format ringkasan pesanan Anda sudah siap disalin:"
        )

    # Assemble the full response
    parts = []
    if greeting_str:
        parts.append(greeting_str)
    if urgency_msg:
        parts.append(urgency_msg)
    if time_msg:
        parts.append(time_msg)
    
    parts.append(content_msg)
    
    # Plain text block
    if plain_text:
        parts.append(f"```\n{plain_text}\n```")
    
    # Friendly AI insight
    if ai_insight:
        parts.append(f"💡 *Insight:* {ai_insight}")
        
    return "\n\n".join(parts)
