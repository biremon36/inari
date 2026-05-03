import os
import re
import json
import random
from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename
import fitz  # PyMuPDF
from docx import Document

app = Flask(__name__)
app.secret_key = "studyblast_math_secret_2024"
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB max

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(filepath):
    doc = fitz.open(filepath)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text


def extract_text_from_docx(filepath):
    doc = Document(filepath)
    text = ""
    for para in doc.paragraphs:
        text += para.text + "\n"
    return text


def extract_text_from_txt(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_text(filepath, filename):
    ext = filename.rsplit(".", 1)[1].lower()
    if ext == "pdf":
        return extract_text_from_pdf(filepath)
    elif ext == "docx":
        return extract_text_from_docx(filepath)
    elif ext == "txt":
        return extract_text_from_txt(filepath)
    return ""


# --- Math Analysis Engine ---

MATH_TOPICS = {
    "Đạo hàm": {
        "keywords": ["đạo hàm", "derivative", "f'(x)", "dy/dx", "vi phân", "đạo hàm riêng"],
        "emoji": "📐",
        "color": "#6366f1",
        "tips": [
            "Quy tắc đạo hàm tích: (uv)' = u'v + uv'",
            "Quy tắc đạo hàm thương: (u/v)' = (u'v - uv')/v²",
            "Đạo hàm hàm hợp: [f(g(x))]' = f'(g(x))·g'(x)",
            "Đạo hàm lnx = 1/x; đạo hàm eˣ = eˣ",
        ],
    },
    "Tích phân": {
        "keywords": ["tích phân", "integral", "∫", "nguyên hàm", "antiderivative"],
        "emoji": "∫",
        "color": "#8b5cf6",
        "tips": [
            "∫xⁿdx = xⁿ⁺¹/(n+1) + C (n ≠ -1)",
            "∫eˣdx = eˣ + C",
            "∫sin(x)dx = -cos(x) + C",
            "Tích phân từng phần: ∫u dv = uv - ∫v du",
        ],
    },
    "Giới hạn": {
        "keywords": ["giới hạn", "limit", "lim", "vô cực", "hội tụ", "phân kỳ"],
        "emoji": "🔄",
        "color": "#ec4899",
        "tips": [
            "L'Hôpital: nếu 0/0 hoặc ∞/∞ thì lim f/g = lim f'/g'",
            "lim sin(x)/x = 1 khi x→0",
            "lim (1+1/n)ⁿ = e khi n→∞",
        ],
    },
    "Hàm số": {
        "keywords": ["hàm số", "function", "đồ thị", "đơn điệu", "cực trị", "bảng biến thiên", "tiệm cận"],
        "emoji": "📈",
        "color": "#f59e0b",
        "tips": [
            "Hàm đồng biến: f'(x) > 0",
            "Hàm nghịch biến: f'(x) < 0",
            "Cực đại: f'(x₀)=0 và f''(x₀)<0",
            "Cực tiểu: f'(x₀)=0 và f''(x₀)>0",
        ],
    },
    "Ma trận": {
        "keywords": ["ma trận", "matrix", "định thức", "nghịch đảo", "hệ phương trình"],
        "emoji": "🔢",
        "color": "#10b981",
        "tips": [
            "det(AB) = det(A)·det(B)",
            "A⁻¹ tồn tại khi det(A) ≠ 0",
            "Phương pháp Gauss-Jordan để giải hệ",
        ],
    },
    "Xác suất": {
        "keywords": ["xác suất", "probability", "thống kê", "phân phối", "kỳ vọng", "phương sai"],
        "emoji": "🎲",
        "color": "#ef4444",
        "tips": [
            "P(A∪B) = P(A) + P(B) - P(A∩B)",
            "P(A|B) = P(A∩B)/P(B)",
            "Kỳ vọng: E(X) = Σxᵢ·P(xᵢ)",
        ],
    },
    "Số phức": {
        "keywords": ["số phức", "complex", "imaginary", "modulus", "argument", "i²=-1"],
        "emoji": "🌀",
        "color": "#06b6d4",
        "tips": [
            "z = a + bi, |z| = √(a²+b²)",
            "z̄ = a - bi (liên hợp)",
            "Dạng lượng giác: z = r(cosθ + i sinθ)",
        ],
    },
    "Hình học": {
        "keywords": ["hình học", "geometry", "vector", "tích vô hướng", "tích có hướng", "mặt phẳng", "đường thẳng"],
        "emoji": "📐",
        "color": "#84cc16",
        "tips": [
            "Tích vô hướng: a⃗·b⃗ = |a||b|cosθ",
            "Phương trình mặt phẳng: ax+by+cz+d=0",
            "Khoảng cách điểm đến mp: d = |ax₀+by₀+cz₀+d|/√(a²+b²+c²)",
        ],
    },
}


def analyze_text(text):
    text_lower = text.lower()
    found_topics = []
    for topic, data in MATH_TOPICS.items():
        count = sum(text_lower.count(kw) for kw in data["keywords"])
        if count > 0:
            found_topics.append(
                {
                    "name": topic,
                    "emoji": data["emoji"],
                    "color": data["color"],
                    "count": count,
                    "tips": data["tips"],
                }
            )
    found_topics.sort(key=lambda x: x["count"], reverse=True)

    # Extract potential math formulas (lines with math-like patterns)
    formulas = []
    for line in text.split("\n"):
        line = line.strip()
        if line and any(
            c in line
            for c in ["=", "+", "-", "×", "÷", "∫", "∑", "√", "²", "³", "π", "∞", "≤", "≥", "→", "⁻"]
        ):
            if len(line) > 3:
                formulas.append(line[:120])

    # Word count & stats
    words = text.split()
    sentences = [s.strip() for s in re.split(r"[.!?\n]", text) if s.strip()]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    # Generate quiz questions based on found topics
    questions = generate_quiz(found_topics)

    return {
        "topics": found_topics[:8],
        "formulas": formulas[:20],
        "stats": {
            "words": len(words),
            "sentences": len(sentences),
            "paragraphs": len(paragraphs),
            "chars": len(text),
        },
        "questions": questions,
        "summary": generate_summary(text, found_topics),
    }


def generate_summary(text, topics):
    word_count = len(text.split())
    topic_names = [t["name"] for t in topics[:3]]
    if not topic_names:
        return "Tài liệu đã được phân tích. Không tìm thấy chủ đề toán học cụ thể."
    return (
        f"Tài liệu gồm {word_count} từ, bao gồm các chủ đề chính: "
        + ", ".join(topic_names)
        + ". Hãy tập trung ôn luyện các phần được đánh dấu quan trọng!"
    )


def generate_quiz(topics):
    quiz_bank = {
        "Đạo hàm": [
            {
                "q": "Đạo hàm của f(x) = x³ - 3x² + 2x là?",
                "opts": ["3x² - 6x + 2", "3x² - 6x", "x² - 6x + 2", "3x³ - 6x"],
                "ans": 0,
                "explain": "f'(x) = 3x² - 6x + 2 theo quy tắc đạo hàm lũy thừa",
            },
            {
                "q": "Đạo hàm của f(x) = sin(2x) là?",
                "opts": ["cos(2x)", "2cos(2x)", "-2cos(2x)", "-cos(2x)"],
                "ans": 1,
                "explain": "f'(x) = 2cos(2x) theo quy tắc đạo hàm hàm hợp",
            },
            {
                "q": "Đạo hàm của f(x) = eˣ·sin(x) là?",
                "opts": ["eˣcos(x)", "eˣ(sin(x)+cos(x))", "eˣsin(x)", "eˣ(sin(x)-cos(x))"],
                "ans": 1,
                "explain": "(uv)' = u'v + uv' → eˣsin(x) + eˣcos(x) = eˣ(sin(x)+cos(x))",
            },
        ],
        "Tích phân": [
            {
                "q": "∫(2x + 1)dx = ?",
                "opts": ["x² + x + C", "2x² + x + C", "x² + C", "2 + C"],
                "ans": 0,
                "explain": "∫2x dx + ∫1 dx = x² + x + C",
            },
            {
                "q": "∫₀¹ x² dx = ?",
                "opts": ["1/2", "1/3", "1/4", "1"],
                "ans": 1,
                "explain": "[x³/3]₀¹ = 1/3 - 0 = 1/3",
            },
        ],
        "Giới hạn": [
            {
                "q": "lim(x→0) sin(x)/x = ?",
                "opts": ["0", "1", "∞", "Không tồn tại"],
                "ans": 1,
                "explain": "Đây là giới hạn cơ bản: lim sin(x)/x = 1 khi x→0",
            },
        ],
        "Hàm số": [
            {
                "q": "Hàm f(x) = x² đồng biến trên khoảng nào?",
                "opts": ["(-∞, 0)", "(0, +∞)", "(-∞, +∞)", "Không đơn điệu"],
                "ans": 1,
                "explain": "f'(x) = 2x > 0 khi x > 0, nên đồng biến trên (0, +∞)",
            },
        ],
        "Xác suất": [
            {
                "q": "Gieo 1 con súc sắc. P(ra mặt chẵn) = ?",
                "opts": ["1/6", "1/3", "1/2", "2/3"],
                "ans": 2,
                "explain": "Mặt chẵn: {2,4,6} → P = 3/6 = 1/2",
            },
        ],
        "Ma trận": [
            {
                "q": "Det của ma trận [[1,2],[3,4]] là?",
                "opts": ["10", "-2", "2", "-10"],
                "ans": 1,
                "explain": "det = 1×4 - 2×3 = 4 - 6 = -2",
            },
        ],
    }

    questions = []
    topic_names = [t["name"] for t in topics]
    for topic_name in topic_names:
        if topic_name in quiz_bank:
            questions.extend(quiz_bank[topic_name])

    # If no topic match, add some default questions
    if not questions:
        questions = quiz_bank["Đạo hàm"] + quiz_bank["Tích phân"]

    random.shuffle(questions)
    return questions[:6]


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "Không có file nào được gửi"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Chưa chọn file"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "Chỉ hỗ trợ file PDF, DOCX, TXT"}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    try:
        text = extract_text(filepath, filename)
        if not text.strip():
            return jsonify({"error": "Không thể đọc nội dung file"}), 400

        result = analyze_text(text)
        result["filename"] = file.filename
        result["text_preview"] = text[:800]
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": f"Lỗi xử lý file: {str(e)}"}), 500
    finally:
        if os.path.exists(filepath):
            os.remove(filepath)


@app.route("/flashcard", methods=["POST"])
def get_flashcard():
    data = request.json
    topic = data.get("topic", "Đạo hàm")
    if topic in MATH_TOPICS:
        tips = MATH_TOPICS[topic]["tips"]
        return jsonify({"tip": random.choice(tips), "color": MATH_TOPICS[topic]["color"]})
    return jsonify({"tip": "Hãy ôn tập đều đặn mỗi ngày!", "color": "#6366f1"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
