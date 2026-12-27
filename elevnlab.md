ELEVENLABS INTEGRATION PREP - Merchant Bazaar AI Salesman
Owner decision: professional ElevenLabs realtime salesman, connected to the store. Free credits are very limited. Everything must be ready BEFORE the first test call. No credit may be wasted on half-ready integration.

DO NOT remove the free pipeline. Voice mode switch per store stays: pipeline (free) or elevenlabs (paid store).

BACKEND (FastAPI) - server tool endpoints for ElevenLabs agent:
1. POST /api/assistant/elevenlabs/search_products {store_slug, category, query} -> in-stock products only: id, name, price, stock, inferred category. Zero-category stores must work via keyword inference (already built in p6).
2. POST /api/assistant/elevenlabs/get_product {store_slug, product_id} -> name, price, stock, description, variants.
3. POST /api/assistant/elevenlabs/get_store_policy {store_slug} -> return policy, guarantee, max_discount_percent, salesman_name, salesman_gender.
4. POST /api/assistant/elevenlabs/book_product {store_slug, product_id, session_id} -> validates stock and price from DB, adds to cart, returns cart count and total. Never trust LLM price.
5. POST /api/assistant/elevenlabs/place_order {store_slug, session_id, customer_name, phone, address} -> creates order only with complete details, returns order id and total.
6. POST /api/assistant/elevenlabs/signed_url {store_slug} -> returns ElevenLabs signed conversation URL using ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID from backend .env only. API key never reaches frontend.
Security: store resolved server-side from slug, tenant isolation on every endpoint, shared secret header ELEVENLABS_TOOL_SECRET checked on tool endpoints. Secrets only in .env, never in chat, code, or frontend.

FRONTEND - client tools the agent will call:
1. show_product(product_id): smooth scroll 900-1200ms to that exact card, highlight, card fully visible above panel, full grid stays.
2. show_category(category): lock category, scroll to first in-stock product of that category.
3. open_checkout(): open checkout/cart drawer.
4. pause_salesman() / resume_salesman(): honest paused state, no screen movement while paused.
5. ElevenLabs React SDK conversation starts only when store voice mode is elevenlabs; dynamic variables: salesman_name, store_name, store_slug, customer_name when known.
6. Mobile: small side icon by default, tap opens sheet, never covers products. Same as current panel rules.

TUNNEL FOR TESTING:
Backend is localhost. ElevenLabs server tools need a public HTTPS URL. Prepare a tunnel command (cloudflared) and document: start backend, start tunnel, paste tunnel URL into ElevenLabs tool URLs. Tool paths must stay stable so only the base URL changes.

PROOF WITHOUT SPENDING CREDITS:
- curl each tool endpoint locally with sohaibstore: watches search returns giants watch and Blue Watch only, ladies watch excluded (stock 0). Policy returns discount limit. Book returns cart count 1 and DB total.
- Frontend client tools tested with mocked calls: show_product scrolls and highlights, pause stops movement.
- Report: endpoint list, request/response examples, env variable names only (no values), tunnel steps, files changed, checkpoint commit hash.
- Do NOT make any ElevenLabs test call. Owner and Joy will do one checklist call after agent setup.