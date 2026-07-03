import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, DictionaryTerm

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(BASE_DIR, "arunika.db")
DATABASE_URL = f"sqlite:///{db_path}"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Migrate: add new columns to existing tables if missing
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    
    if "canvas_outputs" in inspector.get_table_names():
        existing_cols = [c["name"] for c in inspector.get_columns("canvas_outputs")]
        with engine.connect() as conn:
            if "ml_confidence" not in existing_cols:
                conn.execute(text("ALTER TABLE canvas_outputs ADD COLUMN ml_confidence FLOAT"))
                conn.commit()
            if "classifier_result" not in existing_cols:
                conn.execute(text("ALTER TABLE canvas_outputs ADD COLUMN classifier_result TEXT"))
                conn.commit()

    if "sessions" in inspector.get_table_names():
        existing_cols = [c["name"] for c in inspector.get_columns("sessions")]
        with engine.connect() as conn:
            if "user_id" not in existing_cols:
                conn.execute(text("ALTER TABLE sessions ADD COLUMN user_id INTEGER REFERENCES users(id)"))
                conn.commit()
    
    db = SessionLocal()
    try:
        # Check if dictionary is already seeded
        if db.query(DictionaryTerm).first() is not None:
            return
            
        print("Seeding initial dictionary terms...")
        
        # Colors
        colors = [
            ("HITAM", "BLACK", "color"),
            ("HTM", "BLACK", "color"),
            ("BLACK", "BLACK", "color"),
            ("BLCK", "BLACK", "color"),
            ("PUTIH", "WHITE", "color"),
            ("PTH", "WHITE", "color"),
            ("WHITE", "WHITE", "color"),
            ("NAVI", "NAVY", "color"),
            ("NAVY", "NAVY", "color"),
            ("MERAH", "RED", "color"),
            ("RED", "RED", "color"),
            ("BIRU", "BLUE", "color"),
            ("BLUE", "BLUE", "color"),
            ("HIJAU", "GREEN", "color"),
            ("GREEN", "GREEN", "color"),
            ("KUNING", "YELLOW", "color"),
            ("YELLOW", "YELLOW", "color"),
            ("ABU", "GREY", "color"),
            ("ABU-ABU", "GREY", "color"),
            ("GREY", "GREY", "color"),
            ("GRAY", "GREY", "color"),
            ("PINK", "PINK", "color"),
            ("MERAH MUDA", "PINK", "color"),
            ("COKLAT", "BROWN", "color"),
            ("BROWN", "BROWN", "color"),
        ]
        
        # Sizes
        sizes = [
            ("S", "S", "size"),
            ("M", "M", "size"),
            ("L", "L", "size"),
            ("XL", "XL", "size"),
            ("XXL", "XXL", "size"),
            ("2XL", "2XL", "size"),
            ("3XL", "3XL", "size"),
            ("4XL", "4XL", "size"),
            ("5XL", "5XL", "size"),
        ]
        
        # Noise Words
        noise_words = [
            ("BANG", "BANG", "noise"),
            ("KAK", "KAK", "noise"),
            ("INI", "INI", "noise"),
            ("ORDERAN", "ORDERAN", "noise"),
            ("UNTUK", "UNTUK", "noise"),
            ("BESOK", "BESOK", "noise"),
            ("YA", "YA", "noise"),
            ("TOLONG", "TOLONG", "noise"),
            ("KALAU", "KALAU", "noise"),
            ("BISA", "BISA", "noise"),
            ("DIPROSES", "DIPROSES", "noise"),
            ("DULUAN", "DULUAN", "noise"),
            ("TERIMA", "TERIMA", "noise"),
            ("KASIH", "KASIH", "noise"),
            ("DONG", "DONG", "noise"),
            ("AJA", "AJA", "noise"),
            ("PAGI", "PAGI", "noise"),
            ("SIANG", "SIANG", "noise"),
            ("SORE", "SORE", "noise"),
            ("MALAM", "MALAM", "noise"),
            ("GAN", "GAN", "noise"),
            ("SIS", "SIS", "noise"),
            ("MIN", "MIN", "noise"),
            ("ADMIN", "ADMIN", "noise"),
            ("ORDER", "ORDER", "noise"),
            ("PESANAN", "PESANAN", "noise"),
            ("PESEN", "PESEN", "noise"),
            ("KIRIM", "KIRIM", "noise"),
            ("HARI", "HARI", "noise"),
            ("JUMAT", "JUMAT", "noise"),
            ("SABTU", "SABTU", "noise"),
            ("MINGGU", "MINGGU", "noise"),
            ("SENIN", "SENIN", "noise"),
            ("SELASA", "SELASA", "noise"),
            ("RABU", "RABU", "noise"),
            ("KAMIS", "KAMIS", "noise"),
            ("SECEPATNYA", "SECEPATNYA", "noise"),
            ("HALO", "HALO", "noise"),
            ("HALLO", "HALLO", "noise"),
            ("HELO", "HELO", "noise"),
            ("HI", "HI", "noise"),
            ("HAY", "HAY", "noise"),
            ("OI", "OI", "noise"),
            ("TEST", "TEST", "noise"),
            ("TES", "TES", "noise"),
            ("PING", "PING", "noise"),
        ]
        
        all_terms = colors + sizes + noise_words
        for term, normalized, cat in all_terms:
            # Avoid duplicates just in case
            exists = db.query(DictionaryTerm).filter_by(term=term).first()
            if not exists:
                db_term = DictionaryTerm(term=term, normalized_value=normalized, category=cat)
                db.add(db_term)
        
        db.commit()
        print("Database seeded successfully.")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
