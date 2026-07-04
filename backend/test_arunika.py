import os
import sys
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_arunika():
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip()
    model = os.getenv("OLLAMA_MODEL", "arunika:latest").strip()

    print("=" * 60)
    print("           UJI COBA LANGSUNG MODEL ARUNIKA LOCAL           ")
    print("=" * 60)
    print(f"Ollama URL : {base_url}")
    print(f"Model Name : {model}")
    print("=" * 60)

    # Hubungkan ke database untuk mengambil few-shot memory (jika ada)
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    few_shot_examples = []
    try:
        from database import SessionLocal
        from models import AIMemory
        from sqlalchemy import desc

        db = SessionLocal()
        memories = db.query(AIMemory).order_by(desc(AIMemory.created_at)).limit(3).all()
        few_shot_examples = [
            {"query": m.user_query, "response": m.ai_response}
            for m in reversed(memories)
        ]
        db.close()
        print(f"-> Berhasil memuat {len(few_shot_examples)} contoh percakapan (few-shot) dari database.")
    except Exception as e:
        print(f"-> Info: Gagal memuat AI Memory dari database ({e}). Berjalan tanpa few-shot context.")

    # Siapkan System Prompt
    messages = [
        {
            "role": "system",
            "content": (
                "Anda adalah Arunika AI 4.0, asisten cerdas administrasi pesanan garment. "
                "Jawablah dengan ramah, menggunakan Bahasa Indonesia yang sopan dan santai (gunakan 'Kak' atau 'Admin'). "
                "Tirulah gaya bahasa dan format jawaban dari contoh-contoh percakapan berikut jika tersedia."
            )
        }
    ]

    # Masukkan few-shot examples
    for ex in few_shot_examples:
        messages.append({"role": "user", "content": ex["query"]})
        messages.append({"role": "assistant", "content": ex["response"]})

    print("\nSilakan masukkan pertanyaan Anda (ketik 'exit' atau 'keluar' untuk berhenti):\n")

    while True:
        try:
            user_input = input("Pengguna: ")
            if user_input.strip().lower() in ["exit", "keluar"]:
                print("Keluar dari pengujian. Sampai jumpa!")
                break

            if not user_input.strip():
                continue

            # Buat salinan messages untuk request saat ini
            current_messages = list(messages)
            current_messages.append({"role": "user", "content": user_input})

            print("Arunika (berpikir)...", end="\r")

            response = requests.post(
                url=f"{base_url}/api/chat",
                json={
                    "model": model,
                    "messages": current_messages,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": 512
                    }
                },
                timeout=30
            )

            # Bersihkan baris berpikir
            print(" " * 30, end="\r")

            if response.status_code == 200:
                data = response.json()
                reply = data.get("message", {}).get("content", "").strip()
                print(f"Arunika: {reply}\n")
            else:
                print(f"Error ({response.status_code}): {response.text}\n")

        except KeyboardInterrupt:
            print("\nKeluar dari pengujian. Sampai jumpa!")
            break
        except Exception as e:
            print(f"\nTerjadi kesalahan koneksi ke Ollama: {e}\n")

if __name__ == "__main__":
    test_arunika()
