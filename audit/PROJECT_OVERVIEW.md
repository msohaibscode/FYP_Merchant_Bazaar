# 📋 PROJECT OVERVIEW — MERCHANT BAZAAR

> **Project Name:** Merchant Bazaar (FYP)  
> **Repository:** `FYP-MERCHANT_BAZAAR`  
> **Audit Date:** 2026-11-02  
> **Phase:** Phase 0 — Complete System Audit (Read-Only)  
> **Author:** Senior Software Architect & Voice AI Systems Engineer  

---

## 1. Executive Summary

Merchant Bazaar is a multi-tenant, full-stack B2B2C E-Commerce SaaS platform designed to enable Pakistani and global merchants to register, configure branded storefronts, upload product catalogs with variant support, and sell directly to consumers.

The overarching vision of the project is to elevate traditional e-commerce by integrating a **real-time, full-duplex conversational AI Voice Salesman** (comparable to ChatGPT Voice Mode) directly into storefronts. This salesman actively greets incoming customers, handles spoken inquiries in Pakistani Urdu and conversational English, accesses the merchant's live product catalog and store policies via RAG, and guides customers to purchasing decisions.

---

## 2. High-Level Technology Architecture

| Layer | Technology | Version / Specifics | Description |
|---|---|---|---|
| **Frontend Web** | Next.js (App Router) | v16.0 (React 19, TypeScript) | Multi-tenant dynamic routing (`[slug]`), server & client components |
| **Backend API** | FastAPI | Python 3.14 (Uvicorn) | High-performance async REST framework with Pydantic v2 |
| **Database** | PostgreSQL | Neon Serverless | Cloud-native relational database with connection pooling |
| **ORM & Migrations** | SQLAlchemy & Alembic | SQLAlchemy 2.0.x | Relational mapping with strict foreign key constraints & migrations |
| **Authentication** | JWT (python-jose & passlib) | HS256, Bcrypt | Role-based authentication (Admin vs. Seller) with 7-day cookies |
| **Media Storage** | Cloudinary API | Cloudinary Python SDK | Cloud image upload & CDN delivery for logos, banners, & product media |
| **LLM Inference** | Groq Cloud API | `qwen/qwen3.8-27b` | Ultra-fast low-latency inference (~1.3s) for voice dialogue |
| **Speech-to-Text** | Web Speech API & Whisper | `webkitSpeechRecognition` | Real-time ambient continuous listening with auto barge-in |
| **Text-to-Speech** | Edge Neural TTS & WebSpeech | `ur-PK-AsadNeural` / Azure | Streaming MP3 audio pipeline with Pakistani Urdu pronunciation |

---

## 3. System Core Workspaces & Directory Structure

```
FYP-MERCHANT_BAZAAR/
├── backend/
│   ├── alembic/                # Database migrations (initial schema)
│   ├── app/
│   │   ├── dependencies/       # JWT auth guards (get_current_seller, get_current_admin)
│   │   ├── models/             # 10 SQLAlchemy database entities
│   │   ├── routers/            # 9 REST API endpoint controllers
│   │   ├── schemas/            # Pydantic v2 validation contracts
│   │   ├── services/           # Business logic, RAG ingestion, and Groq/TTS services
│   │   ├── utils/              # Security (bcrypt, JWT) and rate limiting
│   │   ├── config.py           # Pydantic BaseSettings environment loader
│   │   ├── database.py         # SQLAlchemy engine and SessionLocal setup
│   │   └── main.py             # FastAPI entry point & CORS configuration
│   ├── .env                    # Active backend environment variables
│   └── requirements.txt        # Python package dependencies
├── frontend/
│   ├── src/
│   │   ├── app/                # Next.js 16 App Router (15 page routes)
│   │   ├── components/         # 21 UI components (landing, admin, dashboard, storefront)
│   │   ├── context/            # React 19 AuthContext, AuthModalContext, CartContext
│   │   ├── hooks/              # Voice assistant hook (useVoiceSalesman)
│   │   ├── lib/                # Axios API instance and auth cookie utilities
│   │   ├── styles/             # Global CSS and documentation stylesheet
│   │   └── types/              # Global TypeScript interfaces
│   ├── package.json            # NPM scripts & dependencies
│   └── tsconfig.json           # TypeScript configuration
├── audit/                      # Phase 0 Complete System Audit Deliverables
├── context.md                  # Development context & change tracker
├── README.md                   # Setup guide and platform documentation
└── run-backend.bat             # Windows one-click Uvicorn launch script
```

---

## 4. Multi-Tenant Architectural Pattern

1. **Merchant Store Identification:**
   - Every merchant receives a unique `store_id` (UUIDv4) and an immutable URL-friendly `slug` (e.g. `naumanclothing`, `al-karam`).
2. **Subdomain vs. Path Routing:**
   - In production, Next.js middleware routes `slug.merchantbazaar.com` to `/storefront/[slug]`.
   - In local development, path-based access (`http://localhost:3000/storefront/[slug]`) mirrors subdomain routing identically.
3. **Strict Tenant Data Isolation:**
   - Products, categories, store settings, order items, and AI knowledge records strictly store `store_id`.
   - Backend routes resolve `store_id` via the authenticated seller's JWT token, preventing cross-tenant access.

