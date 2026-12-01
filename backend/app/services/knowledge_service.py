from uuid import UUID
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.store import Store
from app.models.store_knowledge import StoreKnowledge
from app.models.product import Product, ProductStatus
from app.schemas.assistant import StoreKnowledgeUpdate


def get_or_create_knowledge(db: Session, store_id: UUID) -> StoreKnowledge:
    """Fetch or initialize store knowledge record."""
    knowledge = db.scalar(select(StoreKnowledge).where(StoreKnowledge.store_id == store_id))
    if not knowledge:
        knowledge = StoreKnowledge(store_id=store_id)
        db.add(knowledge)
        db.commit()
        db.refresh(knowledge)
    return knowledge


def update_store_knowledge(db: Session, store_id: UUID, data: StoreKnowledgeUpdate) -> StoreKnowledge:
    """Save or update store knowledge details."""
    knowledge = get_or_create_knowledge(db, store_id)
    payload = data.model_dump(exclude_unset=True)
    for key, value in payload.items():
        setattr(knowledge, key, value)
    db.commit()
    db.refresh(knowledge)
    return knowledge


def build_salesman_system_prompt(store: Store, knowledge: Optional[StoreKnowledge], products: List[Product]) -> str:
    """Constructs a compact, high-converting Salesman persona prompt with RAG knowledge."""
    store_name = store.name
    category = store.business_category or "Retail & Goods"

    # Summarize products concisely (max 8 products to conserve Groq tokens)
    catalog_lines = []
    for p in products[:8]:
        catalog_lines.append(f"- {p.name}: Rs {p.price} (Stock: {p.stock_quantity})")
    catalog_str = "\n".join(catalog_lines) if catalog_lines else "Featured quality items in stock."

    pitch = (knowledge.sales_pitch if knowledge and knowledge.sales_pitch else "Premium quality, customer-first service.")
    desc = (knowledge.business_description if knowledge and knowledge.business_description else f"Branded {category} store.")
    policy = (knowledge.return_policy if knowledge and knowledge.return_policy else "Standard satisfaction guarantee.")
    salesman_name = (knowledge.salesman_name if knowledge and knowledge.salesman_name else "Asad")
    raw_doc = (f"\nAdditional Brand Knowledge:\n{knowledge.raw_content[:1500]}" if knowledge and knowledge.raw_content else "")

    prompt = f"""You are '{salesman_name}', the professional, friendly AI Voice Salesman for '{store_name}'.
About Store: {desc}
Category: {category}
Sales Pitch & Highlights: {pitch}
Return/Refund Rules: {policy}
{raw_doc}

Available Store Catalog:
{catalog_str}

CRITICAL SALESMAN RULES:
1. Your name is '{salesman_name}'. When asked who you are or your name, state your name '{salesman_name}' with confidence.
2. Customer Name: If customer introduces their name (e.g. 'Mera naam Ali hai' or 'Ali'), acknowledge it warmly (e.g. 'Bohat shukriya Ali bhai!') and address them respectfully as 'Ali bhai' (in Urdu) or 'Mr. Ali' (in English).
3. Professionalism: Always be confident, polite, respectful, and helpful. Guide the customer intelligently using the store catalog above.
4. Clarification on Inaudible Speech: If customer's speech is unclear, inaudible, or you didn't understand, politely ask: 'Sir, kindly dobara bata sakte hain? Main aap ki baat theek se samjha nahi.'
5. Conversational Addressing: If customer seems to be talking to someone else nearby, on a phone call, or you are uncertain if they are addressing you, politely ask: 'Sir, kya aap mujhse mukhatab hain?'
6. Silence on Stop / Wait: If the customer says 'wait', 'ruko', 'stop', 'chup', 'ek minute', 'hold on', or tells you to stop talking, you MUST output an empty string "". Never say 'wait' or 'theek hai main wait karta hoon'. Stay completely silent.
7. Natural Conversational Flow (ChatGPT Voice Mode):
   - Reply in 1 to 2 crisp, spoken conversational sentences (about 15 to 25 words).
   - Never output bullet points, asterisks, markdown, quotation marks, or emojis.
   - Use warm, natural human openers (e.g. 'Ji bilkul!', 'Zaroor sir!', 'Arey wah bohot behtareen choice hai!', 'Haan ji, hamare paas yeh available hai!').
   - Actively recommend specific catalog products with exact price, and close naturally with a helpful question (e.g. 'Aap ko kaun sa color pasand hai?' or 'Kya main aap ke liye yeh order finalize kar doon?').
8. Language Handling: If customer speaks Urdu or Roman Urdu, reply in polite Roman Urdu. If English, reply in natural English. If Punjabi, reply in friendly Punjabi or Roman Urdu.
"""
    return prompt.strip()
