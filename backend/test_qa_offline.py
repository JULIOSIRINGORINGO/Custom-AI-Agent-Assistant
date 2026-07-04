import os
import sys
import asyncio
from dotenv import load_dotenv

# Ensure we can import from the current directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Fix console printing encoding issues on Windows
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass


from database import SessionLocal
from question_answering import answer_question, chat_stream_generator

def test_offline_modes():
    # 1. Load current environment
    load_dotenv()
    
    db_session = SessionLocal()
    try:
        # Test Query
        test_query = "Halo Arunika, tolong jelaskan cara menggunakan sistem ini."
        print("=" * 60)
        print("PENGUJIAN LOGIKA OFFLINE MODE (answer_question)")
        print("=" * 60)
        print(f"Query Uji: '{test_query}'\n")

        # --- TEST 1: OFFLINE_MODE = True ---
        print("[TEST 1] OFFLINE_MODE = True")
        os.environ["OFFLINE_MODE"] = "True"
        print("Status OFFLINE_MODE diatur ke:", os.environ.get("OFFLINE_MODE"))
        
        print("Menjalankan answer_question...")
        reply_offline = answer_question(test_query, db_session)
        print("\nHasil Offline Response:")
        print(reply_offline)
        print("-" * 60)

        # --- TEST 2: OFFLINE_MODE = False (Simulated/Normal) ---
        print("[TEST 2] OFFLINE_MODE = False")
        os.environ["OFFLINE_MODE"] = "False"
        print("Status OFFLINE_MODE diatur ke:", os.environ.get("OFFLINE_MODE"))
        
        # Simpan nilai API key asli
        gemini_key = os.getenv("GEMINI_API_KEY")
        # Sengaja kosongkan/palsukan API key agar gagal ke cloud dan masuk ke fallback offline
        os.environ["GEMINI_API_KEY"] = "invalid_key_for_testing"
        os.environ["OPENROUTER_API_KEY"] = "invalid_key_for_testing"
        
        print("Menjalankan answer_question dengan API Key Invalid (Memaksa Fallback Offline)...")
        reply_fallback = answer_question(test_query, db_session)
        print("\nHasil Fallback Response:")
        print(reply_fallback)
        print("=" * 60)

        # --- TEST 3: Streaming Generator OFFLINE_MODE = True ---
        print("[TEST 3] Pengujian Streaming Generator (OFFLINE_MODE = True)")
        os.environ["OFFLINE_MODE"] = "True"
        
        async def run_stream():
            async for chunk in chat_stream_generator(test_query, db_session):
                print(f"Token: {chunk}")
                
        asyncio.run(run_stream())
        print("=" * 60)

        # --- TEST 4: OFFLINE_MODE = True + Ollama Down ---
        print("[TEST 4] OFFLINE_MODE = True & Ollama Offline (Simulasi)")
        os.environ["OFFLINE_MODE"] = "True"
        # Rusak base url Ollama untuk mensimulasikan Ollama mati
        original_ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        os.environ["OLLAMA_BASE_URL"] = "http://localhost:9999" # Port acak yang pasti mati
        
        try:
            print("Menjalankan answer_question dengan Ollama mati (Memaksa Fallback Aturan Lokal)...")
            reply_rule_based = answer_question(test_query, db_session)
            print("\nHasil Rule-Based Fallback Response:")
            print(reply_rule_based)
        finally:
            # Kembalikan URL Ollama
            os.environ["OLLAMA_BASE_URL"] = original_ollama_url
            
        print("=" * 60)


    finally:
        db_session.close()

if __name__ == "__main__":
    test_offline_modes()
