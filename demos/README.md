# Instructor demos — Session 2

Shown live or pre-built during Session 2 (Tue 8 Dec). Trainees can run them too after the session.

| When | Demo | Run | Needs |
| --- | --- | --- | --- |
| 10:15–10:40, Memory and RAG (3 min, live) | Retrieval results with scores, language filter, threshold | Open `demos/retrieval_scores.ipynb` in VS Code (course venv as kernel) and run all cells | Qdrant running and `python -m dukkan.rag.ingest` done; `pip install ipykernel` |
| 12:22–12:30, Multi-agent (8 min, live) | The Lab 2c team in ADK web | `adk web agents`, pick `dukkan_coordinator` (script in the instructor notes) | Lab 2c solution, Qdrant |
| 12:00–12:30, Multi-agent (3 min, pre-built) | The same team in CrewAI (manager agent, `Process.hierarchical`) | `python demos/crewai_coordinator/crew.py "DK-10482 فين؟"` | Its own venv: see `demos/crewai_coordinator/requirements-crewai.txt` |
| 15:00–15:20, Autonomy (10 min, pre-built) | A reflection loop that fixes a reply in the wrong dialect, then stops after two revisions | `python demos/reflection_loop.py` | Course venv, a model key |

Before the session, run each one once on the demo laptop: model outputs vary, so pick the example messages that show the point best, and keep a screenshot of a good run in case the network fails.
