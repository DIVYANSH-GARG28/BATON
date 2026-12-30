from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

BG_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAPHITE = RGBColor(0x17, 0x24, 0x2B)
TEAL = RGBColor(0x0E, 0x9F, 0x8A)
SLATE = RGBColor(0x62, 0x71, 0x79)
CARD_BG = RGBColor(0xF5, 0xF7, 0xF5)


def add_slide(title_text: str, bullets: list[str], subtitle: str = ""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG_WHITE

    # Top accent bar
    bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(1.1))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title_text
    p.font.size = Pt(34)
    p.font.bold = True
    p.font.color.rgb = GRAPHITE

    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(16)
        p2.font.bold = True
        p2.font.color.rgb = TEAL

    if bullets:
        body = slide.shapes.add_textbox(Inches(0.8), Inches(1.85), Inches(11.7), Inches(5.0))
        btf = body.text_frame
        btf.word_wrap = True
        for i, b in enumerate(bullets):
            bp = btf.paragraphs[0] if i == 0 else btf.add_paragraph()
            bp.text = f"•  {b}"
            bp.font.size = Pt(20)
            bp.font.color.rgb = GRAPHITE
            bp.space_after = Pt(14)
    return slide


# Slide 1: Title
add_slide(
    "BATON 2.0",
    [
        "Battery Accountability & Transfer Operations Network",
        "From Battery Tracking to Custody Accountability for India's EV Ecosystem",
        "Live Demo: https://baton-one-red.vercel.app/",
        "GitHub: https://github.com/DIVYANSH-GARG28/BATON",
    ],
    "Team GameOn • HackSmart 2.0",
)

# Slide 2: Problem
add_slide(
    "The Problem: Who Has the Battery?",
    [
        "India's 2W/3W EV swapping networks move thousands of batteries daily across stations, fleets, and drivers.",
        "QR scans alone do NOT prove physical possession.",
        "Spreadsheets & generic inventory tools collapse ownership, physical custody, and vehicle context.",
        "Result: Unresolved missing-battery disputes, silent custody overwrites, and financial leakage.",
    ],
    "Operational Accountability Gap",
)

# Slide 3: Solution
add_slide(
    "Solution: Five-Way Custody Separation",
    [
        "1. Recorded Custody: Exact physical holder (PERSON or STATION).",
        "2. Organisational Accountability: Which organisation is responsible.",
        "3. Vehicle Association: Contextual fleet/vehicle link (never a physical holder).",
        "4. Verification Evidence: SHA-256 checksummed files (never proof of possession alone).",
        "5. Physical Reconciliation: Real-world station counts vs recorded custody.",
    ],
    "Core Domain Architecture",
)

# Slide 4: Atomic Custody & Risk Engine
add_slide(
    "Atomic Custody & Deterministic Risk Engine",
    [
        "PostgreSQL SELECT FOR UPDATE row locking + optimistic battery versioning.",
        "Partial unique index guarantees at most ONE active custody record per battery.",
        "Both sender-initiated and receiver-initiated handovers with dual-party acknowledgement.",
        "Deterministic Risk Policy: LOW (fast path), MEDIUM (OTP/kiosk), HIGH (photo + human approval), CRITICAL (blocked).",
    ],
    "Zero-Trust Backend Authority",
)

# Slide 5: Gap Intelligence & Bounded AI
add_slide(
    "Deterministic Gap Intelligence & Bounded AI",
    [
        "4 Deterministic Gap Types: ACKNOWLEDGMENT_GAP, IDENTITY_GAP, CONDITION_GAP, RECONCILIATION_GAP.",
        "PostgreSQL NULLS NOT DISTINCT partial index prevents duplicate active gaps.",
        "Bounded AI Investigation Orchestrator with 9 permissioned, tenant-scoped tools.",
        "AI findings separate Verified Facts from Inferences and require human approval (self-review blocked at 403).",
    ],
    "Explainable, Human-Gated Investigation",
)

# Slide 6: Live Product Screenshot (Operations & Kiosk)
s6 = add_slide(
    "Live Staging Product",
    [],
    "Deployed on Vercel Hobby + Neon Free PostgreSQL (₹0/month)",
)
s6.shapes.add_picture("d:\\Baton\\docs\\images\\baton_live.png", Inches(0.6), Inches(1.8), width=Inches(5.9))
s6.shapes.add_picture("d:\\Baton\\docs\\images\\baton_kiosk.png", Inches(6.8), Inches(1.8), width=Inches(5.9))

# Slide 7: Offline & Kiosk Mode
add_slide(
    "Built for India's Field Reality",
    [
        "IndexedDB Offline Queue (QUEUED → SYNCING → ACCEPTED / CONFLICT / REJECTED).",
        "Per-battery sequential ordering; never mutates authoritative custody offline.",
        "Dedicated High-Contrast Station Kiosk Mode for shared terminals.",
        "Mobile-first Android browser experience with large touch targets.",
    ],
    "Low-Connectivity & Station Operations",
)

# Slide 8: Engineering Proof
add_slide(
    "Verified Engineering & Live Links",
    [
        "73 Backend Tests Passing (28 Unit + 45 PostgreSQL Integration & Security Tests).",
        "11 Frontend Component & Sync-Engine Tests Passing + Vite Production Build.",
        "Playwright Real-Browser E2E Verified against Live FastAPI + PostgreSQL 16.",
        "Try Live Demo: https://baton-one-red.vercel.app/ (Click 'Fill Demo Account').",
    ],
    "Production-Minded Verification",
)

prs.save("d:\\Baton\\BATON_2.0_Pitch_Deck.pptx")
print("Saved white-theme BATON_2.0_Pitch_Deck.pptx")
