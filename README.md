# VaidyaVani
AI healthcare communication assistant: upload a prescription, get a plain-language explanation in your own
language, hear it aloud, ask by voice, and get medicine reminders with caregiver alerts.

## Run
    export ANTHROPIC_API_KEY=sk-ant-...
    pip install -r requirements.txt
    uvicorn main:app --reload        # open http://localhost:8000
or `docker compose up --build`.

## Flow
Upload -> AI extraction (vision LLM, JSON) -> simplification + translation -> voice (Web Speech API)
-> schedule -> reminders -> missed-dose caregiver alert -> admin analytics (/api/admin/stats).

## Limits
Printed prescriptions work best. Always verify with a doctor. Prototype, not a medical device.
