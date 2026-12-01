# Great Love

A personal AI assistant that runs entirely on the machine it is installed on, with memory that persists between conversations.

![tests](https://github.com/Scarff2005/great-love/actions/workflows/tests.yml/badge.svg)

FastAPI, SQLAlchemy, Ollama and React. No API keys, no accounts, no data leaving the laptop.

## What makes it interesting

The hard problem in a local assistant is not the chat window. It is deciding what to keep.

Every message passes through three small decisions before a reply is generated:

1. **Is this a request to forget something?** If so, a second call picks which stored memory it refers to and deletes it.
2. **Is there anything worth remembering?** A model call returns either `NONE` or `CATEGORY|MEMORY`.
3. **Does this replace something already stored?** A third call compares the new fact against existing memories in the same category and returns the id to update, or `NONE` to add a new row.

So "I moved to Johannesburg" replaces "User lives in East London" instead of sitting beside it forever. And "forget that I moved to Cape Town" deletes the right row in plain language.

## Layout

```
backend/
  main.py           routes, the three memory decisions, the chat loop
  models.py         one table
  database.py       engine and session factory
  tests/            78 tests, no model server required
frontend/           React client
screenshots/
```

## Running it

**Backend**

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

Needs [Ollama](https://ollama.com) running locally with `llama3.2` pulled.

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

**Tests**

```bash
pip install -r backend/requirements-dev.txt
pytest
```

## The tests

**78 tests, all passing, no model server needed.** The suite installs a scripted stand-in for the `ollama` package, so every model reply is stated explicitly by the test that needs it. A test can never depend on whatever the real model felt like saying that afternoon.

What is covered:

| File | What it pins down |
|---|---|
| `test_memory_store.py` | save, read, update and delete against a real SQLite database. Updates must never create a second row |
| `test_extraction.py` | parsing `NONE`, `CATEGORY\|MEMORY`, unknown categories, malformed replies, pipes inside the memory |
| `test_forget.py` | the YES/NO decision, and being honest about what it cannot do |
| `test_chat_flow.py` | the four branches of `/chat`: nothing, new memory, replacement, deletion |
| `test_api.py` | every route, including the 400 on an empty message list |

## What it cannot do yet

1. **Anything the model gets wrong, it gets wrong quietly.** If the extraction call returns a category the code does not know, it lands in `general`, but nothing flags that the model went off script. A confidence score or a second review pass would help.
2. **A chatty model cannot forget anything.** `find_memory_to_forget` needs a bare integer. `"3 because that is the address"` fails to parse and the answer is `NONE`, so the memory survives. This is tested and documented rather than fixed.
3. **One user.** `user_id` is hardcoded to `default_user`. The column exists, the query ignores it.
4. **No authentication.** `/memories` returns everything to anyone who can reach the port. Fine on localhost, unacceptable the moment it is exposed.
5. **No migrations.** `Base.metadata.create_all` creates missing tables and does nothing about changed ones. Alembic before the schema moves.
6. **The frontend has no tests.**

## Licence

MIT. See [LICENSE](LICENSE).

## Who built it

Sibusiso Dlamini. Final-year ICT (Applications Development), iYunivesithi Walter Sisulu, Johannesburg.
