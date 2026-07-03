# Arunika AI — Garment Order Assistant

Sistem cerdas untuk mengotomasi administrasi pesanan garment. Memproses pesan pesanan WhatsApp yang tidak terstruktur menjadi data rapi secara otomatis menggunakan AI dan Machine Learning.

## Tentang

Admin garment sering menerima pesanan via WhatsApp dalam format bebas seperti:

> *"Bang order kaos polo Gildan hitam S-12 M-24 L-36 XL-20 tolong diproses ya"*

Arunika AI otomatis mengekstrak **brand**, **warna**, **ukuran**, dan **kuantitas** dari teks tersebut, lengkap dengan prediksi cerdas dan koreksi adaptif.

## Fitur

- **Order Parser** — Ekstraksi otomatis dari teks bebas, termasuk penanganan typo dan singkatan
- **AI Chat Assistant** — Tanya jawab tentang pesanan dengan fallback 3 layer (Ollama → Gemini → OpenRouter)
- **ML Engine** — Klasifikasi input, prediksi brand, dan confidence scoring
- **Self-Learning** — Belajar dari koreksi pengguna, fine-tune model lokal via Kaggle GPU
- **OCR** — Baca pesanan dari foto tulisan tangan

## Tech Stack

| Layer | Teknologi |
|-------|-----------|
| Frontend | Next.js 14, React, TypeScript, TailwindCSS |
| Backend | Python, FastAPI, SQLAlchemy |
| Database | SQLite |
| AI | Ollama, Google Gemini, OpenRouter |
| ML | Naive Bayes, LoRA fine-tuning (Unsloth + Kaggle GPU) |

## Prasyarat

- Python 3.10+
- Node.js 18+
- Minimal 1 API key: [Gemini](https://aistudio.google.com/) atau [OpenRouter](https://openrouter.ai/)
- (Opsional) [Ollama](https://ollama.com/) untuk AI lokal

## Instalasi

**Backend:**

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
cp .env.example .env         # Isi API key di file .env
```

**Frontend:**

```bash
cd frontend
npm install
```

## Menjalankan

```bash
# Terminal 1 — Backend
cd backend
uvicorn main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

Buka `http://localhost:3000` di browser.

## Konfigurasi (.env)

```env
GEMINI_API_KEY=your_key_here
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=google/gemini-2.5-flash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma2:2b
KAGGLE_USERNAME=your_username
KAGGLE_API_TOKEN=your_token
```

## Struktur Proyek

```
├── backend/
│   ├── main.py              # API server (FastAPI)
│   ├── parser.py            # Order text parser
│   ├── classifier.py        # Naive Bayes classifier
│   ├── ml_engine.py         # ML engine & brand predictor
│   ├── generator.py         # Response generator
│   ├── question_answering.py # AI Q&A (Ollama/Gemini/OpenRouter)
│   ├── ocr_reader.py        # OCR reader
│   ├── database.py          # Database setup
│   ├── models.py            # ORM models
│   └── scripts/
│       └── train_pipeline.py # Training pipeline (Kaggle GPU)
│
├── frontend/
│   ├── app/                 # Next.js pages
│   └── components/          # React components
│       ├── Chatbox.tsx
│       ├── CanvasDrawer.tsx
│       ├── AIInsights.tsx
│       ├── Sidebar.tsx
│       └── Header.tsx
│
└── README.md
```

## API

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| POST | `/api/parse-order` | Parse teks/gambar pesanan |
| POST | `/api/save-correction` | Simpan koreksi pengguna |
| GET | `/api/sessions` | Daftar sesi percakapan |
| GET | `/api/sessions/{id}` | Detail sesi |
| GET | `/api/ml-stats` | Statistik ML |
| POST | `/api/suggest-brand` | Prediksi brand |
| GET/POST | `/api/dictionary` | Kelola kamus istilah |

## Lisensi

Internal / Proprietary — R&D Arunika AI
