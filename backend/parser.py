import re
from typing import Dict, List, Tuple, Set, Optional, Any

# Custom Levenshtein Distance for typo matching
def levenshtein_distance(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
        
    return previous_row[-1]


def levenshtein_similarity(s1: str, s2: str) -> float:
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    return 1.0 - (levenshtein_distance(s1, s2) / max_len)


# Size order definition for sorting
SIZE_ORDER = {
    "S": 1, "M": 2, "L": 3, "XL": 4, "XXL": 5,
    "2XL": 6, "3XL": 7, "4XL": 8, "5XL": 9
}

def get_size_sort_key(size_str: str) -> int:
    return SIZE_ORDER.get(size_str, 99)


# Default fallback dictionaries in case DB is not available
DEFAULT_COLORS = {
    "HITAM": "BLACK", "HTM": "BLACK", "BLACK": "BLACK", "BLCK": "BLACK",
    "PUTIH": "WHITE", "PTH": "WHITE", "WHITE": "WHITE", "PUTH": "WHITE",
    "NAVI": "NAVY", "NAVY": "NAVY", "MERAH": "RED", "RED": "RED",
    "BIRU": "BLUE", "BLUE": "BLUE", "HIJAU": "GREEN", "GREEN": "GREEN",
    "KUNING": "YELLOW", "YELLOW": "YELLOW", "ABU": "GREY", "ABU-ABU": "GREY",
    "GREY": "GREY", "PINK": "PINK", "COKLAT": "BROWN"
}

DEFAULT_SIZES = {
    "S": "S", "M": "M", "L": "L", "XL": "XL", "XXL": "XXL",
    "2XL": "2XL", "3XL": "3XL", "4XL": "4XL", "5XL": "5XL"
}

DEFAULT_NOISE = {
    "BANG", "KAK", "INI", "ORDERAN", "UNTUK", "BESOK", "YA", "TOLONG",
    "KALAU", "BISA", "DIPROSES", "DULUAN", "TERIMA", "KASIH", "DONG", "AJA",
    "PAGI", "SIANG", "SORE", "MALAM", "GAN", "SIS", "MIN", "ADMIN", "ORDER",
    "HALO", "HALLO", "HELO", "HI", "HAY", "OI", "TEST", "TES", "PING"
}

SIZE_REGEX_STR = r"(?:S|M|L|XL|XXL|2XL|3XL|4XL|5XL)"
SIZE_QTY_PATTERN = re.compile(
    r"\b(" + SIZE_REGEX_STR + r")\s*[-:=/x]?\s*(\d+)\b",
    re.IGNORECASE
)
SIZE_QTY_PCS_PATTERN = re.compile(
    r"\b(" + SIZE_REGEX_STR + r")\s*SEBANYAK\s*(\d+)\b",
    re.IGNORECASE
)
SIZE_QTY_PCS_SUFFIX_PATTERN = re.compile(
    r"\b(" + SIZE_REGEX_STR + r")\s*(\d+)\s*PCS\b",
    re.IGNORECASE
)

# Parentheses size match e.g. (M)
PAREN_SIZE_PATTERN = re.compile(r"\((S|M|L|XL|XXL|2XL|3XL|4XL|5XL)\)", re.IGNORECASE)

# Dash size with qty match e.g. - M - 2 pcs
DASH_SIZE_QTY_PATTERN = re.compile(
    r"-\s*(" + SIZE_REGEX_STR + r")\s*-\s*(\d+)\s*(?:PCS)?",
    re.IGNORECASE
)


class OrderParser:
    def __init__(self, db_session=None):
        self.db = db_session
        self.colors = DEFAULT_COLORS
        self.sizes = DEFAULT_SIZES
        self.noise = DEFAULT_NOISE
        
        if self.db:
            self._load_dictionary()

    def _load_dictionary(self):
        from models import DictionaryTerm
        try:
            terms = self.db.query(DictionaryTerm).all()
            if terms:
                self.colors = {}
                self.sizes = {}
                self.noise = set()
                for t in terms:
                    term_upper = t.term.upper()
                    if t.category == "color":
                        self.colors[term_upper] = t.normalized_value
                    elif t.category == "size":
                        self.sizes[term_upper] = t.normalized_value
                    elif t.category == "noise":
                        self.noise.add(term_upper)
        except Exception as e:
            print(f"Warning: Could not load dictionary from database: {e}")

    def preprocess(self, text: str) -> str:
        # Convert to uppercase
        text = text.upper()
        # Normalize simple spaces
        text = re.sub(r"[ \t]+", " ", text)
        return text.strip()

    def split_lines(self, text: str) -> List[str]:
        return [line.strip() for line in text.split("\n") if line.strip()]

    def is_noise_line(self, line: str) -> bool:
        line_prep = self.preprocess(line)
        # If line contains size or quantity patterns, it's NOT noise
        if SIZE_QTY_PATTERN.search(line_prep) or PAREN_SIZE_PATTERN.search(line_prep):
            return False
            
        # Tokenize and check how many words are noise
        tokens = [t for t in re.split(r"[^\w]+", line_prep) if t]
        if not tokens:
            return True
            
        noise_count = sum(1 for t in tokens if t in self.noise)
        # If more than 70% of tokens are noise words, classify as noise line
        return (noise_count / len(tokens)) >= 0.6

    def detect_color(self, token: str) -> Tuple[Optional[str], float]:
        """
        Detects color from token using exact matching and fuzzy matching.
        Returns: (NormalizedColor, SimilarityScore)
        """
        token = token.upper()
        
        # 1. Exact Match
        if token in self.colors:
            return self.colors[token], 1.0
            
        # 2. Fuzzy Match (Levenshtein)
        best_match = None
        best_score = 0.0
        
        for term, norm in self.colors.items():
            score = levenshtein_similarity(token, term)
            if score > best_score:
                best_score = score
                best_match = norm
                
        if best_score >= 0.80:
            return best_match, best_score
            
        return None, best_score

    def find_sizes_in_text(self, text: str) -> List[Tuple[str, int]]:
        """
        Finds all size-quantity pairs in a single string.
        Returns list of (normalized_size, quantity).
        """
        results = []
        
        # 1. Search for S1, S 1, S=1 etc.
        matches = SIZE_QTY_PATTERN.findall(text)
        for size, qty in matches:
            results.append((size.upper(), int(qty)))
            
        # 2. Search for 'M SEBANYAK 5'
        matches_sebanyak = SIZE_QTY_PCS_PATTERN.findall(text)
        for size, qty in matches_sebanyak:
            results.append((size.upper(), int(qty)))
            
        # 3. Search for 'XL 5 PCS'
        matches_pcs = SIZE_QTY_PCS_SUFFIX_PATTERN.findall(text)
        for size, qty in matches_pcs:
            results.append((size.upper(), int(qty)))
            
        # Remove duplicates by matching index (if overlapping)
        # For simplicity, we assume patterns are unique. Let's merge duplicate sizes
        merged = {}
        for s, q in results:
            merged[s] = merged.get(s, 0) + q
            
        # Convert to list and sort
        sorted_res = sorted(merged.items(), key=lambda x: get_size_sort_key(x[0]))
        return sorted_res

    def parse_name_size_list(self, lines: List[str]) -> List[Tuple[str, int]]:
        """
        Parses list of names with sizes:
        e.g., '1. Agustini Sinaga (M)' -> M=1
        e.g., '2. Novianti Naibaho - XXL - 2 pcs' -> XXL=2
        """
        sizes_count = {}
        
        for line in lines:
            # Check dash pattern: 'Name - Size - Qty'
            dash_match = DASH_SIZE_QTY_PATTERN.search(line)
            if dash_match:
                size, qty = dash_match.groups()
                size_norm = size.upper()
                sizes_count[size_norm] = sizes_count.get(size_norm, 0) + int(qty)
                continue
                
            # Check parenthesis pattern: 'Name (Size)'
            paren_match = PAREN_SIZE_PATTERN.search(line)
            if paren_match:
                size = paren_match.group(1).upper()
                # Check if there is a quantity suffix after the parenthesis, e.g. (M) 2 pcs
                # (usually default is 1)
                qty = 1
                suffix_match = re.search(r"\)\s*(?:-?\s*)?(\d+)\s*(?:PCS)?", line, re.IGNORECASE)
                if suffix_match:
                    qty = int(suffix_match.group(1))
                sizes_count[size] = sizes_count.get(size, 0) + qty
                
        # Convert to sorted list
        return sorted(sizes_count.items(), key=lambda x: get_size_sort_key(x[0]))

    def find_all_colors_in_text(self, text: str) -> List[Tuple[str, int]]:
        """
        Finds all colors in the text and their starting character indices.
        Returns list of (normalized_color, start_index).
        """
        detected = []
        # Find words using regex
        for m in re.finditer(r"\b[A-Z0-9-]+\b", text):
            word = m.group(0)
            col, score = self.detect_color(word)
            if col:
                detected.append((col, m.start()))
        
        # Sort and return unique positions
        unique = {}
        for col, start in detected:
            unique[start] = col
            
        sorted_colors = sorted(unique.items(), key=lambda x: x[0])
        return [(col, start) for start, col in sorted_colors]

    def classify_input(self, text: str, lines: List[str]) -> str:
        """
        Classifies input into:
        - 'name_list': List of names with sizes in parentheses/dashes
        - 'multi_product': Multiple lines with independent brand + color + size
        - 'multi_color': Single product with multiple color blocks and sizes
        - 'direct': Single brand + color + size/qty (standard direct input)
        """
        # Count lines that match name-list pattern
        name_list_count = 0
        for line in lines:
            if PAREN_SIZE_PATTERN.search(line) or DASH_SIZE_QTY_PATTERN.search(line):
                name_list_count += 1
                
        if len(lines) >= 2 and name_list_count >= len(lines) * 0.4:
            return "name_list"
            
        # Check for multi-product
        # A line is a product line if it has some text (brand) + color + sizes on the SAME line
        product_line_count = 0
        for line in lines:
            line_prep = self.preprocess(line)
            # Find colors in this line
            tokens = [t for t in re.split(r"[^\w]+", line_prep) if t]
            has_color = False
            for t in tokens:
                col, score = self.detect_color(t)
                if col:
                    has_color = True
                    break
            # Find sizes in this line
            has_size = len(self.find_sizes_in_text(line_prep)) > 0
            if has_color and has_size:
                product_line_count += 1
                
        if len(lines) >= 2 and product_line_count >= 2:
            return "multi_product"
            
        # Check for multi-color (multiple unique colors in full text)
        colors_in_text = self.find_all_colors_in_text(self.preprocess(text))
        unique_colors = set(col for col, _ in colors_in_text)
        if len(unique_colors) >= 2:
            return "multi_color"
            
        return "direct"

    def suggest_brand(self, product_type: Optional[str], color: Optional[str]) -> Tuple[str, float]:
        """
        Suggests brand based on database history, matching:
        1. product_type + color
        2. color
        3. product_type
        4. overall most popular
        Returns: (BrandName, ConfidenceScore)
        """
        if not self.db:
            return "NSA PREMIUM", 0.70 # Default fallback
            
        from models import BrandHistory
        
        # Prioritas 1: product_type & color
        if product_type and color:
            hist = self.db.query(BrandHistory).filter(
                BrandHistory.product_type == product_type,
                BrandHistory.color == color
            ).order_by(BrandHistory.usage_count.desc()).first()
            if hist:
                return hist.brand_name, 0.90
                
        # Prioritas 2: color
        if color:
            hist = self.db.query(BrandHistory).filter(
                BrandHistory.color == color
            ).order_by(BrandHistory.usage_count.desc()).first()
            if hist:
                return hist.brand_name, 0.80
                
        # Prioritas 3: product_type
        if product_type:
            hist = self.db.query(BrandHistory).filter(
                BrandHistory.product_type == product_type
            ).order_by(BrandHistory.usage_count.desc()).first()
            if hist:
                return hist.brand_name, 0.75
                
        # Prioritas 4: Overall most popular
        hist = self.db.query(BrandHistory).order_by(BrandHistory.usage_count.desc()).first()
        if hist:
            return hist.brand_name, 0.70
            
        return "NSA PREMIUM", 0.60

    def parse(self, raw_text: str) -> List[Dict[str, Any]]:
        """
        Main parser function. Returns a list of parsed order items.
        Each item is a dictionary matching the R&D schema.
        """
        preprocessed = self.preprocess(raw_text)
        raw_lines = raw_text.split("\n")
        
        # Filter noise lines (e.g. greetings)
        clean_lines = []
        for line in raw_lines:
            if line.strip() and not self.is_noise_line(line):
                clean_lines.append(line.strip())
                
        if not clean_lines:
            return []
            
        # Classify input
        classification = self.classify_input(raw_text, clean_lines)
        
        parsed_orders = []
        
        if classification == "name_list":
            # First line is usually the Brand & Color
            header = clean_lines[0]
            header_prep = self.preprocess(header)
            
            # Detect brand and color from header
            brand, color, product_type = self._extract_brand_color_type(header_prep)
            
            # Parse names list (remaining lines)
            sizes = self.parse_name_size_list(clean_lines[1:])
            total_qty = sum(qty for _, qty in sizes)
            
            brand_source = "detected" if brand else "suggested"
            brand_confidence = 0.95
            if not brand:
                brand, brand_confidence = self.suggest_brand(product_type, color)
                
            parsed_orders.append({
                "brand": brand,
                "brand_source": brand_source,
                "brand_confidence": brand_confidence,
                "product_type": product_type or "BAJU",
                "color": color or "BLACK",
                "sizes": [{"size": s, "qty": q} for s, q in sizes],
                "total_qty": total_qty,
                "requires_confirmation": brand_source == "suggested",
                "raw_text": raw_text.strip()
            })
            
        elif classification == "multi_product":
            # Each line is its own product
            for line in clean_lines:
                line_prep = self.preprocess(line)
                brand, color, product_type = self._extract_brand_color_type(line_prep)
                sizes = self.find_sizes_in_text(line_prep)
                total_qty = sum(qty for _, qty in sizes)
                
                brand_source = "detected" if brand else "suggested"
                brand_confidence = 0.95
                if not brand:
                    brand, brand_confidence = self.suggest_brand(product_type, color)
                    
                parsed_orders.append({
                    "brand": brand,
                    "brand_source": brand_source,
                    "brand_confidence": brand_confidence,
                    "product_type": product_type or "BAJU",
                    "color": color or "BLACK",
                    "sizes": [{"size": s, "qty": q} for s, q in sizes],
                    "total_qty": total_qty,
                    "requires_confirmation": brand_source == "suggested",
                    "raw_text": line
                })
                
        elif classification == "multi_color":
            # Segment the full preprocessed text by color positions
            colors_in_text = self.find_all_colors_in_text(preprocessed)
            
            # Extract header (text before the first color)
            first_color_idx = colors_in_text[0][1]
            header = preprocessed[:first_color_idx].strip()
            
            # Detect brand and product type from header
            brand, first_col_temp, product_type = self._extract_brand_color_type(header)
            
            # Iterate through color positions to segment text
            segments = []
            for i in range(len(colors_in_text)):
                col, start_idx = colors_in_text[i]
                end_idx = colors_in_text[i+1][1] if i+1 < len(colors_in_text) else len(preprocessed)
                segment_text = preprocessed[start_idx:end_idx].strip()
                segments.append((col, segment_text))
                
            # Process each segment
            for col, segment_text in segments:
                # Find all sizes/quantities in this segment
                sizes = self.find_sizes_in_text(segment_text)
                
                # If a segment has no sizes, skip it
                if not sizes:
                    continue
                    
                total_qty = sum(qty for _, qty in sizes)
                
                # Determine brand for this segment
                actual_brand = brand
                actual_brand_source = "detected" if brand else "suggested"
                actual_brand_conf = 0.95
                if not actual_brand:
                    actual_brand, actual_brand_conf = self.suggest_brand(product_type, col)
                    actual_brand_source = "suggested"
                    
                parsed_orders.append({
                    "brand": actual_brand,
                    "brand_source": actual_brand_source,
                    "brand_confidence": actual_brand_conf,
                    "product_type": product_type or "BAJU",
                    "color": col,
                    "sizes": [{"size": s, "qty": q} for s, q in sizes],
                    "total_qty": total_qty,
                    "requires_confirmation": actual_brand_source == "suggested",
                    "raw_text": raw_text.strip()
                })
                
        else: # Direct parser
            # Direct parser handles single-line or multi-line single order
            # Let's combine clean lines or search across them
            full_text_prep = self.preprocess(" ".join(clean_lines))
            brand, color, product_type = self._extract_brand_color_type(full_text_prep)
            
            # Find sizes across the whole text
            sizes = self.find_sizes_in_text(full_text_prep)
            total_qty = sum(qty for _, qty in sizes)
            
            brand_source = "detected" if brand else "suggested"
            brand_confidence = 0.95
            if not brand:
                brand, brand_confidence = self.suggest_brand(product_type, color)
                
            parsed_orders.append({
                "brand": brand,
                "brand_source": brand_source,
                "brand_confidence": brand_confidence,
                "product_type": product_type or "BAJU",
                "color": color or "BLACK",
                "sizes": [{"size": s, "qty": q} for s, q in sizes],
                "total_qty": total_qty,
                "requires_confirmation": brand_source == "suggested",
                "raw_text": raw_text.strip()
            })
            
        return parsed_orders

    def _extract_brand_color_type(self, text_prep: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        Helper to extract brand name, color, and product type from a text string.
        Stops extracting brand when a color or size token is met.
        """
        # Tokenize by space and special symbols (but keep dashes for now as single words)
        tokens = [t for t in re.split(r"[\s,=:/]+", text_prep) if t]
        
        brand_tokens = []
        detected_color = None
        product_type = "BAJU" # Default product type
        
        # Product type keywords
        type_keywords = {"KAOS", "JERSEY", "POLO", "KEMEJA", "JAKET", "SWEATER", "HODIE", "HOODIE", "BAJU"}
        
        for token in tokens:
            # Check if this token matches a size pattern, if so stop brand detection
            if re.match(r"^" + SIZE_REGEX_STR + r"\d*$", token) or re.match(r"^\d+" + SIZE_REGEX_STR + r"$", token):
                break
                
            # Check if token is a color
            col, score = self.detect_color(token)
            if col:
                detected_color = col
                break # Stop brand detection when color is met
                
            # If token is a product type, save it
            if token in type_keywords:
                product_type = token
                
            # If token is noise word, skip it from brand name
            if token in self.noise:
                continue
                
            brand_tokens.append(token)
            
        # If all brand tokens are generic words/product types, then the brand is considered missing
        brand_name = None
        if brand_tokens:
            generic_words = type_keywords.union({"POLOS", "POLOSAN", "POLOSNYA", "WARNA", "PREMIUM-QUALITY"})
            # Check if there is at least one non-generic word
            has_real_brand = any(t not in generic_words for t in brand_tokens)
            if has_real_brand:
                brand_name = " ".join(brand_tokens)
            else:
                # If it's just generic, keep brand_name as None
                pass
                
        return brand_name, detected_color, product_type


def format_plain_text(parsed_orders: List[Dict[str, Any]]) -> str:
    """
    Formats the list of parsed orders into the standard plain text output format.
    """
    output_parts = []
    
    for idx, order in enumerate(parsed_orders):
        part = []
        part.append(order["brand"])
        part.append(order["color"])
        for size_item in order["sizes"]:
            part.append(f"{size_item['size']} {size_item['qty']}")
        
        output_parts.append("\n".join(part))
        
    # Append total qty
    total_all = sum(order["total_qty"] for order in parsed_orders)
    
    # Check if there are multiple parts (products) to display separate parts
    full_output = "\n\n".join(output_parts)
    full_output += f"\nTOTAL {total_all} PCS"
    
    return full_output
