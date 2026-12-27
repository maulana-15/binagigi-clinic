"""
Lightweight, offline "AI" helpers.

These use transparent rule-based / heuristic logic so the whole app works
with NO external API keys. The design mimics an assistant so it is easy to
swap in a real LLM later (just replace the function bodies).
"""
import re
from datetime import date


# ---------------------------------------------------------------------------
# 1. Symptom triage
# ---------------------------------------------------------------------------
SYMPTOM_RULES = [
    {
        'keywords': ['bleeding', 'gum', 'gums', 'swollen', 'swelling'],
        'condition': 'Gingivitis / Penyakit gusi',
        'urgency': 'Sedang',
        'service': 'Scaling & Pembersihan',
        'advice': 'Bilas dengan air hangat garam dan janjikan pembersihan. Hindari menyikat terlalu keras.',
    },
    {
        'keywords': ['severe', 'unbearable', 'sharp pain', 'throbbing', 'abscess', 'pus'],
        'condition': 'Kemungkinan abses / infeksi gigi',
        'urgency': 'Tinggi',
        'service': 'Konsultasi Darurat',
        'advice': 'Mungkin memerlukan penanganan segera. Silakan janjikan janji temu darurat hari ini.',
    },
    {
        'keywords': ['cavity', 'hole', 'decay', 'black spot', 'sensitive', 'sensitivity', 'cold', 'hot', 'sweet'],
        'condition': 'Karang gigi / Sensitivitas',
        'urgency': 'Sedang',
        'service': 'Pembalutan Karang',
        'advice': 'Gunakan pasta gigi anti-sensitif dan jadwalkan pembalutan untuk mencegah karang memburuk.',
    },
    {
        'keywords': ['wisdom', 'back tooth', 'jaw pain', 'erupting'],
        'condition': 'Gigi bungsu',
        'urgency': 'Sedang',
        'service': 'Pencabutan Gigi',
        'advice': 'X-ray akan mengonfirmasi susunan. Pencabutan mungkin disarankan jika terpencil.',
    },
    {
        'keywords': ['broken', 'chipped', 'cracked', 'knocked', 'fell', 'trauma', 'accident'],
        'condition': 'Gigi retak / patah',
        'urgency': 'Tinggi',
        'service': 'Konsultasi Darurat',
        'advice': 'Simpan potongan dalam susu dan segera jumpai dokter gigi untuk menyelamatkan gigi.',
    },
    {
        'keywords': ['yellow', 'stain', 'stained', 'white', 'whiten', 'brighten'],
        'condition': 'Pencemaran kosmetik',
        'urgency': 'Rendah',
        'service': 'Penyepelan Gigi',
        'advice': 'Sesi penyepelan profesional aman dan efektif untuk noda.',
    },
    {
        'keywords': ['crooked', 'align', 'braces', 'gap', 'spacing'],
        'condition': 'Kesalahan susunan / konsultasi ortodonti',
        'urgency': 'Rendah',
        'service': 'Konsultasi Ortodonti',
        'advice': 'Gigi gantung atau aligner dapat membantu. Janjikan asesmen ortodonti.',
    },
    {
        'keywords': ['bad breath', 'smell', 'halitosis'],
        'condition': 'Halitosis (nafas busuk)',
        'urgency': 'Rendah',
        'service': 'Scaling & Pembersihan',
        'advice': 'Seringkali disebabkan oleh plak. Pembersihan plus kebersihan lidah biasanya membantu.',
    },
]

URGENCY_SCORE = {'Low': 25, 'Medium': 60, 'High': 90}


def symptom_triage(text):
    text_l = (text or '').lower()
    matches = []
    for rule in SYMPTOM_RULES:
        hits = sum(1 for kw in rule['keywords'] if kw in text_l)
        if hits:
            matches.append((hits, rule))
    if not matches:
        return {
            'matched': False,
            'condition': 'Pemeriksaan umum disarankan',
            'urgency': 'Rendah',
            'urgency_score': 20,
            'service': 'Konsultasi Umum',
            'advice': 'Kami tidak dapat menemukan masalah spesifik. Pemeriksaan rutin adalah langkah berikutnya yang paling aman.',
            'alternatives': [],
        }
    matches.sort(key=lambda x: x[0], reverse=True)
    best = matches[0][1]
    alternatives = [m[1]['condition'] for m in matches[1:3]]
    return {
        'matched': True,
        'condition': best['condition'],
        'urgency': best['urgency'],
        'urgency_score': URGENCY_SCORE[best['urgency']],
        'service': best['service'],
        'advice': best['advice'],
        'alternatives': alternatives,
    }


# ---------------------------------------------------------------------------
# 2. Chatbot (intent based)
# ---------------------------------------------------------------------------
CHATBOT_INTENTS = [
    (['hi', 'hello', 'hey', 'good morning', 'good evening'],
     "Halo! Saya DentaBot 🦷 — asisten gigi virtual Anda. Tanya saya tentang janji temu, layanan, jam buka atau harga."),
    (['appointment', 'book', 'booking', 'schedule'],
     "Anda dapat memesan janji temu dari dasbor Anda → 'Pesan Janji Temu'. Pilih dokter gigi, layanan, tanggal dan waktu. Apakah Anda ingin saya arahkan ke sana?"),
    (['timing', 'time', 'open', 'hours', 'close'],
     "Klinik kami buka Senin–Sabtu, 09.00–20.00. Minggu hanya untuk darurat."),
    (['price', 'cost', 'fee', 'charge', 'how much'],
     "Harga tergantung layanan. Pembersihan dimulai sekitar Rp 50.000, pembalutan Rp 80.000, dan penyepelan Rp 300.000. Coba AI Cost Estimator untuk penawaran yang disesuaikan."),
    (['pain', 'hurt', 'ache', 'emergency'],
     "Maaf Anda sedang nyeri! Untuk nyeri parah, pesan Konsultasi Darurat. Anda juga dapat menggunakan Pemeriksa Gejala untuk panduan cepat."),
    (['location', 'address', 'where'],
     "Kami di BinaGigi Clinic, Smile Street, Dental City. Parkir tersedia di lokasi."),
    (['insurance', 'claim'],
     "Kami menerima sebagian besar penyedia asuransi utama dan menawarkan pembayaran transfer, kartu dan tunai."),
    (['whiten', 'whitening', 'clean', 'braces', 'implant', 'root canal', 'filling'],
     "Ya, kami menawarkan itu! Lihat halaman Layanan untuk detail, durasi dan harga."),
    (['thanks', 'thank you', 'thankyou', 'bye'],
     "Sama-sama! Jaga gigi Anda 😄. Silakan tanya apa saja lainnya."),
]


def chatbot_response(message):
    msg = (message or '').lower().strip()
    if not msg:
        return "Silakan ketik pertanyaan dan saya akan melakukan yang terbaik untuk membantu!"
    for keywords, reply in CHATBOT_INTENTS:
        if any(kw in msg for kw in keywords):
            return reply
    return ("Saya masih belajar! Saya dapat membantu dengan janji temu, layanan, jam buka, "
            "harga, lokasi dan pembayaran. Coba kalimat lain, atau hubungi balik depan klinik.")


# ---------------------------------------------------------------------------
# 3. No-show risk predictor
# ---------------------------------------------------------------------------
def no_show_risk(appointment):
    """Heuristic 0-100 risk score for an appointment being a no-show."""
    risk = 20
    patient = appointment.patient
    history = patient.appointments.all()
    past_no_shows = history.filter(status='no_show').count()
    past_total = history.count()
    if past_total:
        risk += int((past_no_shows / past_total) * 40)
    # Longer lead time -> slightly higher risk
    lead = (appointment.date - date.today()).days
    if lead > 14:
        risk += 15
    elif lead > 7:
        risk += 8
    # Early morning slots are missed more often
    if appointment.time and appointment.time.hour < 10:
        risk += 10
    # Missing phone number -> hard to remind
    if not patient.phone or patient.phone.strip('0') == '':
        risk += 10
    return max(5, min(risk, 95))


def risk_band(score):
    if score >= 66:
        return ('High', 'danger')
    if score >= 40:
        return ('Medium', 'warning')
    return ('Low', 'success')


# ---------------------------------------------------------------------------
# 4. Cost estimator
# ---------------------------------------------------------------------------
COMPLEXITY_MULTIPLIER = {'simple': 1.0, 'moderate': 1.4, 'complex': 1.9}


def estimate_cost(base_price, complexity='simple', teeth=1, insurance=False):
    base = float(base_price or 0)
    mult = COMPLEXITY_MULTIPLIER.get(complexity, 1.0)
    subtotal = base * mult * max(1, int(teeth))
    tax = subtotal * 0.05
    total = subtotal + tax
    covered = total * 0.5 if insurance else 0
    return {
        'base': round(base, 2),
        'multiplier': mult,
        'teeth': int(teeth),
        'subtotal': round(subtotal, 2),
        'tax': round(tax, 2),
        'insurance_covered': round(covered, 2),
        'total': round(total - covered, 2),
        'low': round((total - covered) * 0.9, 2),
        'high': round((total - covered) * 1.15, 2),
    }
