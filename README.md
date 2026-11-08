# Great Love

A personal AI assistant that runs entirely on your own machine and remembers
what you tell it. FastAPI backend, React frontend, Ollama (llama3.2) for the
model, SQLite for the memories. Nothing leaves the machine.

![home screen](screenshots/screenshotsgreatlovehome.png)

## How the memory works

Every user message goes through a small extraction prompt: if it contains
something worth remembering (name, studies, preferences, projects), it gets
saved under a category. Before saving, a second prompt checks whether it
updates an existing memory instead of adding a duplicate. Saying "forget that
I..." runs a detect-and-delete flow, so memories can be removed in plain
language. The stored memories are injected into the system prompt of the next
reply, which is how it "knows" you.

![chat](screenshots/greatlove.png)

## Running it

You need Ollama with the model pulled:

```bash
ollama pull llama3.2
```

Backend, from `backend/`:

```bash
pip install fastapi uvicorn ollama sqlalchemy
uvicorn main:app --reload
```

Frontend, from `frontend/`:

```bash
npm install
npm run dev
```

The frontend runs on http://localhost:5173 and talks to the backend on
http://localhost:8000. CORS is locked to the frontend origin. Memories live in
`backend/great_love.db`, created on first start.

## What I'd change next

The memory matching is only as good as llama3.2's ID picks — a small embedding
similarity check would be more reliable. The backend also needs a requirements
file and a couple of tests around the forget flow, and the UI could show the
stored memories so you can see exactly what it knows.