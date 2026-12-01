# JobReady AI

Turns a student or graduate into a job-ready candidate: ATS resume scoring,
skill-gap roadmaps with free resources, LinkedIn upgrades, interview prep and
mock interviews.

> Status: under construction (Phase 0 complete).

## Quick start
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements-dev.txt
    cp .env.example .env
    uvicorn app.main:app --reload

Docs: http://127.0.0.1:8000/docs

## Honesty note
The ATS score is an estimate, not what any real employer system outputs.