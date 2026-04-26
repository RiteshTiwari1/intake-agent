import os
import json
import resend
from datetime import datetime
from fastapi import FastAPI, Request
from openai import OpenAI
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
resend.api_key = os.getenv("RESEND_API_KEY")
DOCTOR_EMAIL = os.getenv("DOCTOR_EMAIL")


def generate_clinical_brief(transcript: str) -> str:
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": """You are a clinical documentation specialist. Given a phone call transcript between a clinical intake coordinator and a patient, extract and format a structured clinical brief.

Output EXACTLY in this format (no extra text before or after):

PATIENT: [full name] | DOB: [date of birth] | CALLBACK: [phone number] | STATUS: [new/existing]

CC (Chief Complaint):
[One sentence: who the patient is, what they're complaining about, for how long]

HPI (History of Present Illness):
[2-4 sentence narrative. Include onset, location, duration, character/quality, aggravating factors, relieving factors, severity (0-10), timing, and associated symptoms]

ROS (Review of Systems):
Constitutional: [+ or - findings, e.g., "+ fatigue, - fever, - weight loss"]
Cardiovascular: [+ or - findings]
Respiratory: [+ or - findings]
Gastrointestinal: [+ or - findings]
Genitourinary: [+ or - findings]
Musculoskeletal: [+ or - findings]
Neurological: [+ or - findings]
Skin: [+ or - findings]
Psychiatric: [+ or - findings]
(Only include systems discussed in the call. Mark not discussed as "not assessed")

PMH (Past Medical History):
[List chronic conditions, or "None reported"]

PSH (Past Surgical History):
[List surgeries/hospitalizations, or "None reported"]

Medications:
[List with doses if known, or "None reported"]

Allergies:
[List with reaction type, or "NKDA (No Known Drug Allergies)"]

Social History:
[Smoking, alcohol, occupation, relevant lifestyle factors]

Notes for Doctor:
[Any red flags, patient concerns, or important context the doctor should know before entering the room]""",
            },
            {
                "role": "user",
                "content": f"Here is the call transcript:\n\n{transcript}",
            },
        ],
        temperature=0.1,
    )
    return response.choices[0].message.content


def create_pdf(brief_text: str, patient_name: str, call_time: str) -> str:
    filename = f"clinical_brief_{patient_name.replace(' ', '_')}_{call_time}.pdf"
    filepath = os.path.join(os.getcwd(), filename)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=letter,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=inch,
        rightMargin=inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Normal"],
        fontSize=16,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Helvetica",
        textColor=colors.HexColor("#666666"),
        spaceAfter=12,
    )
    section_header_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Normal"],
        fontSize=10,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1a1a2e"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Helvetica",
        textColor=colors.HexColor("#333333"),
        spaceAfter=4,
        leading=14,
    )
    patient_style = ParagraphStyle(
        "Patient",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Helvetica",
        textColor=colors.HexColor("#333333"),
        backColor=colors.HexColor("#f0f4ff"),
        borderPadding=(6, 8, 6, 8),
        spaceAfter=12,
    )

    story = []

    story.append(Paragraph("CLINICAL INTAKE BRIEF", title_style))
    story.append(Paragraph(f"Generated: {call_time} &nbsp;&nbsp;|&nbsp;&nbsp; Wardly Intake System", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a1a2e"), spaceAfter=12))

    lines = brief_text.strip().split("\n")
    current_section = None
    section_content = []

    def flush_section():
        if current_section and section_content:
            story.append(Paragraph(current_section, section_header_style))
            for line in section_content:
                if line.strip():
                    story.append(Paragraph(line.strip(), body_style))

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if line.startswith("PATIENT:"):
            story.append(Paragraph(line, patient_style))
        elif line.startswith("CC (") or line == "CC:":
            flush_section()
            current_section = line.rstrip(":")
            section_content = []
        elif line.startswith("HPI (") or line == "HPI:":
            flush_section()
            current_section = line.rstrip(":")
            section_content = []
        elif line.startswith("ROS (") or line == "ROS:":
            flush_section()
            current_section = line.rstrip(":")
            section_content = []
            story.append(Paragraph(current_section, section_header_style))
            current_section = None
        elif line.startswith("PMH (") or line.startswith("PMH:"):
            flush_section()
            current_section = line.rstrip(":")
            section_content = []
        elif line.startswith("PSH (") or line.startswith("PSH:"):
            flush_section()
            current_section = line.rstrip(":")
            section_content = []
        elif line.startswith("Medications:"):
            flush_section()
            current_section = "Medications"
            section_content = []
        elif line.startswith("Allergies:"):
            flush_section()
            current_section = "Allergies"
            section_content = []
        elif line.startswith("Social History:"):
            flush_section()
            current_section = "Social History"
            section_content = []
        elif line.startswith("Notes for Doctor:"):
            flush_section()
            current_section = "Notes for Doctor"
            section_content = []
        else:
            if current_section is not None:
                section_content.append(line)
            else:
                story.append(Paragraph(line, body_style))

    flush_section()

    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc"), spaceAfter=6))
    story.append(Paragraph("Confidential — For clinical use only. Generated by Wardly Intake System.", subtitle_style))

    doc.build(story)
    return filepath


def send_email(pdf_path: str, patient_name: str, call_time: str):
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    params = {
        "from": "Wardly Intake <onboarding@resend.dev>",
        "to": [DOCTOR_EMAIL],
        "subject": f"Clinical Brief — {patient_name} — {call_time}",
        "html": f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2 style="color: #1a1a2e;">Pre-Visit Clinical Brief Ready</h2>
            <p>A clinical intake call has been completed. Please find the structured brief attached.</p>
            <table style="width:100%; border-collapse:collapse; margin: 20px 0;">
                <tr>
                    <td style="padding: 8px; background:#f0f4ff; font-weight:bold;">Patient</td>
                    <td style="padding: 8px; background:#f0f4ff;">{patient_name}</td>
                </tr>
                <tr>
                    <td style="padding: 8px; font-weight:bold;">Call Time</td>
                    <td style="padding: 8px;">{call_time}</td>
                </tr>
            </table>
            <p style="color:#666; font-size:12px;">This brief was automatically generated by the Wardly Intake System.</p>
        </div>
        """,
        "attachments": [
            {
                "filename": os.path.basename(pdf_path),
                "content": list(pdf_bytes),
            }
        ],
    }

    resend.Emails.send(params)
    print(f"Email sent to {DOCTOR_EMAIL}")


@app.post("/webhook")
async def vapi_webhook(request: Request):
    body = await request.json()
    print(f"\n--- WEBHOOK RECEIVED ---")
    print(f"Full body keys: {list(body.keys())}")
    message = body.get("message", {})
    event_type = message.get("type", "")
    print(f"Event type: {event_type}")

    if event_type == "end-of-call-report":
        transcript = message.get("transcript", "")
        call_time = datetime.now().strftime("%Y-%m-%d %H:%M")

        if not transcript:
            print("No transcript found in webhook payload")
            return {"status": "no transcript"}

        print("Generating clinical brief...")
        brief = generate_clinical_brief(transcript)
        print(brief)

        # Extract patient name from brief for filename
        patient_name = "Patient"
        for line in brief.split("\n"):
            if line.startswith("PATIENT:"):
                parts = line.split("|")
                if parts:
                    name_part = parts[0].replace("PATIENT:", "").strip()
                    if name_part and name_part.lower() != "unknown":
                        patient_name = name_part
                break

        print(f"Creating PDF for {patient_name}...")
        pdf_path = create_pdf(brief, patient_name, call_time)
        print(f"PDF saved: {pdf_path}")

        print("Sending email...")
        send_email(pdf_path, patient_name, call_time)

        return {"status": "success", "patient": patient_name}

    return {"status": "ignored", "event": event_type}


@app.post("/process/{call_id}")
async def process_call(call_id: str):
    """Manually trigger brief generation for a completed call using its ID."""
    import requests as req
    vapi_key = os.getenv("VAPI_API_KEY")

    r = req.get(
        f"https://api.vapi.ai/call/{call_id}",
        headers={"Authorization": f"Bearer {vapi_key}"},
    )

    if r.status_code != 200:
        return {"error": f"Could not fetch call: {r.text}"}

    call_data = r.json()
    transcript = call_data.get("transcript", "")

    if not transcript:
        return {"error": "No transcript found for this call"}

    call_time = datetime.now().strftime("%Y-%m-%d %H:%M")
    print("Generating clinical brief...")
    brief = generate_clinical_brief(transcript)
    print(brief)

    patient_name = "Patient"
    for line in brief.split("\n"):
        if line.startswith("PATIENT:"):
            parts = line.split("|")
            if parts:
                name_part = parts[0].replace("PATIENT:", "").strip()
                if name_part and name_part.lower() != "unknown":
                    patient_name = name_part
            break

    print(f"Creating PDF for {patient_name}...")
    pdf_path = create_pdf(brief, patient_name, call_time)
    print(f"PDF saved: {pdf_path}")

    print("Sending email...")
    send_email(pdf_path, patient_name, call_time)

    return {"status": "success", "patient": patient_name}


@app.get("/")
async def root():
    return {"status": "Wardly Intake Server running"}
