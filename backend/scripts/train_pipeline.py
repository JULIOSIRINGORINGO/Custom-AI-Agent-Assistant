import os
import sys
import json
import time
import shutil
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Set paths
backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(backend_dir / ".env")

# Set Kaggle Env Variables
kaggle_username = os.getenv("KAGGLE_USERNAME")
kaggle_key = os.getenv("KAGGLE_KEY") or os.getenv("KAGGLE_API_TOKEN")

if not kaggle_username or not kaggle_key:
    print("[ERROR] KAGGLE_USERNAME dan KAGGLE_KEY (atau KAGGLE_API_TOKEN) harus diset di backend/.env")
    sys.exit(1)

# Inject into environment for Kaggle client authentication
os.environ["KAGGLE_USERNAME"] = kaggle_username.strip()
os.environ["KAGGLE_KEY"] = kaggle_key.strip()
os.environ["KAGGLE_API_TOKEN"] = kaggle_key.strip()

# Import Database & Models
sys.path.append(str(backend_dir))
try:
    from database import SessionLocal
    from models import CorrectionFeedback, AIMemory
except ImportError as e:
    print(f"[ERROR] Gagal memuat database/models: {e}")
    sys.exit(1)

MIN_DATA_POINTS = 5 # Batas minimum data sebelum training diizinkan

def export_dataset():
    print("[1/6] Membaca data dari database lokal...")
    db = SessionLocal()
    try:
        corrections = db.query(CorrectionFeedback).all()
        memories = db.query(AIMemory).all()
        
        total_data = len(corrections) + len(memories)
        print(f"Ditemukan {len(corrections)} data koreksi dan {len(memories)} memori percakapan.")
        
        if total_data < MIN_DATA_POINTS:
            print(f"[SKIP] Jumlah total data ({total_data}) kurang dari batas minimum ({MIN_DATA_POINTS}). Training dibatalkan.")
            sys.exit(0)
            
        dataset = []
        
        # Format data koreksi (fokus pada ekstraksi pesanan garmen)
        for c in corrections:
            prompt = (
                "<|im_start|>system\n"
                "Kamu adalah asisten garmen Arunika AI. Ekstrak data pesanan berikut ke dalam format JSON.\n"
                "<|im_end|>\n"
                f"<|im_start|>user\n{c.raw_text}<|im_end|>\n"
                f"<|im_start|>assistant\n{c.corrected_output}<|im_end|>"
            )
            dataset.append({"text": prompt})
            
        # Format data memori percakapan (fokus pada tanya jawab umum garmen)
        for m in memories:
            prompt = (
                "<|im_start|>system\n"
                "Kamu adalah asisten garmen Arunika AI. Jawab pesan pengguna tentang pesanan garmen atau konfirmasi data garmen.\n"
                "<|im_end|>\n"
                f"<|im_start|>user\n{m.user_query}<|im_end|>\n"
                f"<|im_start|>assistant\n{m.ai_response}<|im_end|>"
            )
            dataset.append({"text": prompt})
            
        return dataset
    finally:
        db.close()

def upload_dataset_to_kaggle(dataset_data):
    print("[2/6] Mengekspor dataset ke folder lokal...")
    dataset_dir = backend_dir / "scripts" / "dataset_folder"
    dataset_dir.mkdir(parents=True, exist_ok=True)
    
    # Simpan ke dataset.json
    with open(dataset_dir / "dataset.json", "w", encoding="utf-8") as f:
        json.dump(dataset_data, f, ensure_ascii=False, indent=2)
        
    # Metadata dataset Kaggle
    metadata = {
        "title": "Arunika AI Dataset",
        "id": f"{kaggle_username}/arunika-dataset",
        "licenses": [{"name": "CC0-1.0"}]
    }
    with open(dataset_dir / "dataset-metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)
        
    print("[3/6] Mengunggah dataset ke Kaggle Cloud...")
    # Coba update versi baru
    res = subprocess.run(
        ["kaggle", "datasets", "version", "-p", str(dataset_dir), "-m", "Auto update dataset via Arunika Pipeline"],
        capture_output=True, text=True
    )
    
    if res.returncode != 0:
        print("Gagal mengunggah versi dataset baru. Dataset kemungkinan belum dibuat di Kaggle.")
        print("Mencoba mendaftarkan dataset baru...")
        res_create = subprocess.run(
            ["kaggle", "datasets", "create", "-p", str(dataset_dir), "-r", "zip"],
            capture_output=True, text=True
        )
        if res_create.returncode != 0:
            print(f"[ERROR] Gagal membuat dataset baru di Kaggle: {res_create.stderr}")
            sys.exit(1)
        print("Dataset baru berhasil dibuat di Kaggle.")
    else:
        print("Dataset berhasil diperbarui di Kaggle.")

def trigger_kaggle_training():
    print("[4/6] Memicu training di Kaggle GPU...")
    kernel_dir = backend_dir / "scripts" / "kernel_folder"
    kernel_dir.mkdir(parents=True, exist_ok=True)
    
    # Pindahkan berkas notebook ke folder kernel
    src_notebook = backend_dir / "scripts" / "arunika_kaggle_training.ipynb"
    if not src_notebook.exists():
        print(f"[ERROR] Berkas notebook {src_notebook} tidak ditemukan!")
        sys.exit(1)
    shutil.copy(src_notebook, kernel_dir / "arunika_kaggle_training.ipynb")
    
    # Metadata kernel Kaggle
    kernel_metadata = {
        "id": f"{kaggle_username}/arunika-training",
        "title": "Arunika Training",
        "code_file": "arunika_kaggle_training.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "accelerator": "NvidiaTeslaT4",
        "enable_tpu": False,
        "enable_internet": True,
        "dataset_sources": [f"{kaggle_username}/arunika-dataset"],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": []
    }
    with open(kernel_dir / "kernel-metadata.json", "w") as f:
        json.dump(kernel_metadata, f, indent=2)
        
    # Jalankan kernel push
    res = subprocess.run(["kaggle", "kernels", "push", "-p", str(kernel_dir), "--accelerator", "NvidiaTeslaT4"], capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[ERROR] Gagal memicu kernel di Kaggle: {res.stderr}")
        sys.exit(1)
        
    print("Kernel training berhasil dikirim ke Kaggle GPU.")

def monitor_and_download_model():
    print("[5/6] Memantau proses training (Bisa memakan waktu 5-15 menit)...")
    kernel_slug = f"{kaggle_username}/arunika-training"
    
    error_count = 0
    while True:
        res = subprocess.run(["kaggle", "kernels", "status", kernel_slug], capture_output=True, text=True)
        if res.returncode != 0:
            error_count += 1
            if error_count > 5:
                print(f"[ERROR] Terjadi kesalahan berulang saat memeriksa status: {res.stderr}")
                sys.exit(1)
            time.sleep(30)
            continue
            
        error_count = 0
        status_output = res.stdout.strip()
        print(f"Status Saat Ini: {status_output}")
        
        if "complete" in status_output.lower():
            print("Training selesai di Kaggle!")
            break
        elif "error" in status_output.lower() or "failed" in status_output.lower():
            print("[ERROR] Proses training gagal di sisi server Kaggle.")
            sys.exit(1)
            
        time.sleep(45)
        
    print("Mengunduh berkas model .gguf baru...")
    output_dir = backend_dir / "scripts" / "output_folder"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    res_down = subprocess.run(["kaggle", "kernels", "output", kernel_slug, "-p", str(output_dir)], capture_output=True, text=True)
    if res_down.returncode != 0:
        print(f"[ERROR] Gagal mengunduh berkas model: {res_down.stderr}")
        sys.exit(1)
        
    print("Unduhan model selesai.")

def register_model_to_ollama():
    print("[6/6] Mendaftarkan model baru ke Ollama lokal...")
    output_dir = backend_dir / "scripts" / "output_folder"
    gguf_name = "arunika-model-q4_k_m.gguf"
    gguf_path = output_dir / gguf_name
    
    if not gguf_path.exists():
        # Cari file gguf apa saja jika namanya berbeda (rekursif)
        gguf_files = list(output_dir.rglob("*.gguf"))
        if gguf_files:
            gguf_path = gguf_files[0]
        else:
            print("[ERROR] Berkas model .gguf tidak ditemukan di folder output!")
            sys.exit(1)
            
    # Salin ke folder models
    models_dir = backend_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    dest_gguf_path = models_dir / "arunika-model-q4_k_m.gguf"
    
    shutil.copy(gguf_path, dest_gguf_path)
    print(f"Model berhasil disalin ke: {dest_gguf_path}")
    
    # Buat Modelfile
    modelfile_content = (
        f"FROM {dest_gguf_path.resolve()}\n"
        "TEMPLATE \"\"\"{{ .System }}<|im_start|>user\n"
        "{{ .Prompt }}<|im_end|>\n"
        "<|im_start|>assistant\n"
        "\"\"\"\n"
    )
    
    modelfile_path = models_dir / "Modelfile"
    with open(modelfile_path, "w", encoding="utf-8") as f:
        f.write(modelfile_content)
        
    print("Menjalankan perintah 'ollama create arunika'...")
    # Jalankan perintah create ollama
    res_ollama = subprocess.run(["ollama", "create", "arunika", "-f", str(modelfile_path)], capture_output=True, text=True)
    if res_ollama.returncode != 0:
        print(f"[WARNING] Gagal otomatis mendaftarkan ke Ollama: {res_ollama.stderr}")
        print("Pastikan aplikasi Ollama Anda menyala di latar belakang.")
        print(f"Kamu bisa menjalankannya manual nanti: ollama create arunika -f {modelfile_path}")
    else:
        print("✅ Model 'arunika' berhasil diperbarui di Ollama lokal!")
        
    # Bersihkan folder temp
    try:
        shutil.rmtree(output_dir)
        print("Folder temporer berhasil dibersihkan.")
    except Exception as e:
        print(f"Gagal menghapus folder temp: {e}")

if __name__ == "__main__":
    dataset_data = export_dataset()
    upload_dataset_to_kaggle(dataset_data)
    trigger_kaggle_training()
    monitor_and_download_model()
    register_model_to_ollama()
    print("🎉 Pipeline pembaruan model Arunika selesai dengan sukses!")
