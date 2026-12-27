# Project: MerchantBazaar — Customer-Facing AI Salesman
## Senior Technical Project Management and Software Architecture Roadmap

Act as a Senior Technical Project Manager, Software Architect, and Lead AI Engineer.

Your responsibility is to prepare a detailed, dependency-aware, phased implementation roadmap for integrating the approved Customer-Facing AI Salesman into the existing MerchantBazaar multi-tenant e-commerce platform.

The roadmap must be based on the actual source code, existing architecture, and approved AI Salesman requirements—not assumptions or a generic greenfield design.

---

# 1. CRITICAL PROJECT RULES

## 1.1 Current execution mode: READ-ONLY FINAL AUDIT

This task is currently a read-only planning and audit task.

**You are strictly prohibited from:**

- Writing or modifying source code.
- Creating new files or directories.
- Deleting, renaming, or moving files.
- Modifying configurations or environment variables.
- Installing or upgrading dependencies.
- Running database migrations.
- Creating, altering, or deleting database tables, columns, indexes, or records.
- Changing API contracts or application behavior.
- Making deployment changes.
- Implementing any AI Salesman feature.

You may inspect source files, configuration files, dependency manifests, existing migrations, API definitions, frontend components, tests, and documentation.

You may execute existing tests or read-only diagnostics only when they are safe and do not modify project state, generate artifacts, or trigger external side effects.

If a test or diagnostic may modify data or application state, do not execute it. Document the limitation.

**Do not begin implementation simply because this roadmap contains implementation phases.**

Wait for explicit approval before making any code changes. Approval of the roadmap alone must not be interpreted as permission to implement every phase.

## 1.2 Existing architecture must be preserved

- Treat MerchantBazaar as an existing, functioning platform.
- Inspect its real architecture before proposing changes.
- Reuse existing components, services, APIs, models, hooks, utilities, authentication, database infrastructure, and business logic wherever appropriate.
- Do not introduce duplicate functionality.
- Do not replace existing implementations merely because a different architecture is preferred.
- Do not introduce microservices, new databases, message brokers, frameworks, or dependencies without demonstrating a concrete requirement.
- Do not assume filenames, folder structures, endpoints, database schemas, or technology choices.
- If an existing feature already supports a requirement, identify how it can be reused.
- If a feature is partially implemented, recommend the smallest safe extension.
- If a required feature is missing, explain why a new component or service is necessary.

## 1.3 Scope restriction

This roadmap covers only the **Customer-Facing AI Salesman**.

Do not design or implement the future Store Admin AI Agent, administrative AI workflows, store-owner autonomous management, or unrelated AI agents.

---

# 2. APPROVED CUSTOMER-FACING AI SALESMAN ARCHITECTURE

The roadmap must cover the following approved functional areas.

### A. Human-like conversational intelligence

The AI Salesman should:

- Communicate naturally and professionally.
- Understand customer requirements and shopping intent.
- Ask relevant questions without repeatedly questioning the customer.
- Maintain conversation context.
- Handle corrections, interruptions, ambiguity, and incomplete requests.
- Support the approved initial language requirements, including English, Urdu, and Urdu-English code-switching where supported by the selected services.
- Avoid aggressive selling and unsupported claims.
- Never pretend to be a human employee.

### B. Real-time voice interaction

The system must support:

- Microphone activation and permission handling.
- Streaming speech recognition.
- Natural streaming speech responses.
- Voice activity detection.
- Background noise handling.
- Echo cancellation.
- Multiple-speaker awareness.
- Customer-directed speech detection.
- Wake-word or direct-address handling where supported.
- Barge-in and interruption handling.
- Immediate stop-speaking functionality.
- Pause, resume, mute, and end-conversation controls.

### C. Store-specific intelligence

Every store must have isolated knowledge and commerce context.

The AI must understand:

- Store information.
- Products and descriptions.
- Product attributes and variants.
- Store-specific policies.
- FAQs.
- Shipping and delivery information.
- Return and replacement conditions.
- Approved promotions and discounts.

Use retrieval-augmented generation for suitable knowledge documents and authoritative backend services for dynamic commerce facts.

Current prices, stock, variant availability, and discount eligibility must be verified from authoritative live sources.

### D. Product discovery and recommendations

The AI must:

- Understand natural-language product requirements.
- Identify category, color, size, material, style, features, and budget.
- Search the active store's catalog.
- Apply hard constraints before ranking.
- Verify current product and variant availability.
- Recommend relevant alternatives.
- Compare products using verified attributes.
- Explain why a product matches the customer's requirements.
- Synchronize recommendations with the existing frontend product cards.

### E. Voice-controlled frontend navigation

The AI must support approved actions such as:

- Navigating to categories and product sections.
- Scrolling to relevant products.
- Applying supported filters and sorting.
- Highlighting recommended products.
- Opening product details.
- Selecting verified variants.
- Adding, updating, and removing cart items through existing commerce functionality.
- Navigating to checkout.

The frontend must validate and verify actions. The AI must never claim an action succeeded without actual confirmation.

### F. Order assistance

The AI must:

- Help select products and variants.
- Validate quantities and availability.
- Assist with the existing cart and checkout.
- Fill supported customer fields through the existing frontend.
- Allow manual editing at all times.
- Validate customer information.
- Present an accurate final order summary.
- Obtain explicit customer confirmation before submitting an order.
- Prevent duplicate order creation.
- Distinguish order creation from payment success.

### G. Animated AI Salesman interface

The approved experience includes:

- A full-screen black welcome experience.
- An animated virtual character.
- A natural voice greeting.
- An optional customer-name request.
- Optional voice preference selection without gender assumptions.
- A smooth transition in which the character moves to the left and the existing storefront is revealed.
- Idle, greeting, listening, thinking, speaking, interrupted, and error states.
- Persistent controls for microphone, mute, stop, pause, disable, reactivation, and manual shopping.
- Responsive desktop, tablet, and mobile behavior.

Do not redesign the existing storefront.

### H. Cross-cutting production requirements

All phases must account for:

- Tenant and session isolation.
- Authentication and authorization.
- Secure tool execution.
- Prompt-injection protection.
- Privacy and audio retention.
- Failure recovery and graceful fallbacks.
- Idempotency and duplicate-action prevention.
- API and database timeouts.
- Rate limiting.
- Performance and latency.
- Observability and cost monitoring.
- Automated testing and regression protection.

---

# 3. REQUIRED INITIAL AUDIT BEFORE ROADMAP FINALIZATION

Before producing file-level implementation recommendations, inspect the actual project.

Do not assume the current architecture.

Create an inventory of:

1. Frontend framework, application entry points, routes, layouts, components, state management, styling, and existing API integration.
2. Backend framework, application entry points, routes, controllers, services, middleware, and background processing.
3. Database technology, existing models, relationships, indexes, migrations, and tenant ownership structure.
4. Existing product catalog, search, filters, product variants, inventory, and pricing implementation.
5. Existing cart, checkout, order, payment, customer, and address workflows.
6. Authentication, authorization, role management, and session handling.
7. Existing AI, LLM, RAG, embeddings, vector retrieval, MCP, or tool-calling implementation, if any.
8. Existing WebSocket, streaming, audio, speech, or real-time communication functionality.
9. Existing frontend animation and character assets.
10. Existing automated tests, integration tests, E2E tests, and CI checks.
11. Deployment architecture, environment-variable usage, external service dependencies, and operational limitations.

## Required audit deliverables

Produce:

- Actual repository structure relevant to this project.
- Existing frontend and backend architecture diagrams or text-based architecture maps.
- Existing functionality inventory.
- Existing reusable file/component/service inventory.
- Missing capability inventory.
- Technical debt and integration risks.
- Security and tenant-isolation findings.
- Existing database and API dependency map.
- Safe testing opportunities and limitations.
- Implementation recommendations.

For every file-level recommendation, provide:

| Field | Required information |
|---|---|
| File path | Exact verified repository path |
| Existing purpose | What the file currently does |
| Current implementation | Relevant existing behavior |
| Proposed role | How the AI Salesman phase will use it |
| Change type | Reuse, extend, refactor, or new file |
| Reason | Why the proposed change is necessary |
| Dependencies | Related files, services, APIs, or models |
| Risk | Low, medium, or high |

If you cannot verify a file, mark it **NOT VERIFIED**. Do not invent a path.

Do not claim that an API, model, service, or component exists unless you have inspected it.

---

# 4. PHASED IMPLEMENTATION ROADMAP

Prepare the following phases in the specified dependency order.

Each phase must be independently reviewable and have its own completion checkpoint.

The phases below define the intended scope. The actual file mapping, database impact, and implementation strategy must be determined from the audit.

## Phase 0 — Read-Only Codebase Audit and Architecture Baseline

**Type:** Audit and planning only.

**Dependencies:** None.

### Objective

Establish an accurate baseline of the existing MerchantBazaar platform and identify the smallest safe integration path for the AI Salesman.

### Audit areas

- Frontend architecture.
- Backend architecture.
- Existing APIs.
- Database and tenant model.
- Product catalog and variants.
- Cart, checkout, and order workflows.
- Authentication and authorization.
- Existing AI integrations.
- Existing real-time infrastructure.
- Existing tests and deployment.

### Required output

- Verified file inventory.
- Existing architecture diagram.
- Feature-to-file mapping.
- Reusable components and services.
- Missing capabilities.
- Required extensions.
- Potential new files.
- Potential database changes.
- Dependency map.
- Risk register.
- Phase-by-phase implementation roadmap.

### Completion checkpoint

The audit report must be complete, internally consistent, and reviewed.

No source-code or project-state changes are permitted.

---

## Phase 1 — Integration Foundation and Core Voice Session

**Dependencies:** Phase 0 audit and explicit implementation approval.

**Priority:** Critical.

### Objective

Establish the smallest reliable foundation for starting and managing a Customer-Facing AI Salesman voice session.

### Backend tasks

- Inspect and reuse existing customer session and authentication mechanisms.
- Define the AI Salesman session lifecycle.
- Establish tenant and store context using trusted server-side information.
- Define secure voice-session initialization and termination.
- Establish the integration boundary for speech recognition, LLM reasoning, and speech synthesis.
- Define request IDs, session IDs, correlation IDs, timeouts, and cancellation behavior.
- Ensure that one customer session cannot access another session's context.

### Frontend tasks

- Integrate the microphone activation flow.
- Implement microphone permission states.
- Establish the voice session lifecycle.
- Connect microphone, listening, processing, and speaking states to actual service events.
- Add clear connection and permission error handling.
- Preserve manual storefront functionality.

### Database impact

Do not add database tables automatically.

Determine whether existing session infrastructure is sufficient.

Only propose persistence changes if the actual architecture requires them. Explain why in the audit-to-implementation mapping.

### Testing

- Microphone permission granted.
- Microphone permission denied.
- Session initialization.
- Session termination.
- Session reconnection.
- Invalid or expired session.
- Concurrent sessions from different stores.
- Session context isolation.

### Acceptance criteria

- A customer can explicitly start and end a voice session.
- The correct store context is used.
- Session ownership is validated.
- No microphone activity occurs without appropriate customer activation.
- Existing storefront functionality remains intact.
- Failures do not leave microphone or audio resources running.

### Completion checkpoint

Core voice-session lifecycle works in a controlled test environment, and session isolation is verified.

---

## Phase 2 — Streaming Conversation, Voice Activity, and Turn Management

**Dependencies:** Phase 1.

**Priority:** Critical.

### Objective

Establish natural, low-latency voice conversation between the customer and AI Salesman.

### Backend tasks

- Integrate the approved streaming speech-to-text provider.
- Integrate the existing or selected LLM service.
- Integrate streaming text-to-speech.
- Support partial speech recognition and incremental responses.
- Establish conversation-turn management.
- Preserve conversation context.
- Handle incomplete or uncertain transcription.
- Add cancellation for stale or interrupted responses.
- Prevent duplicate or overlapping assistant responses.

### Frontend tasks

- Stream microphone audio through the approved transport.
- Display accurate listening, thinking, and speaking states.
- Stream incoming audio without waiting for the complete response where supported.
- Synchronize character or interface state with real audio events.
- Handle audio playback errors.
- Prevent old audio from playing after a newer turn begins.

### Database impact

Prefer existing session/context storage where suitable.

Do not persist raw audio or complete transcripts by default without a documented requirement and retention policy.

### Testing

- Normal conversation.
- Partial transcription.
- Incomplete speech.
- Silence.
- Long pauses.
- Rapid customer responses.
- Multiple consecutive questions.
- LLM response delay.
- Speech provider failure.
- Stale response cancellation.

### Acceptance criteria

- Conversation turns are correctly associated with the active session.
- The AI does not produce duplicate responses.
- Streaming and cancellation work reliably.
- Uncertain speech triggers clarification rather than fabricated intent.
- The interface accurately reflects actual audio activity.

### Completion checkpoint

A complete customer voice conversation works reliably without product or commerce actions yet.

---

## Phase 3 — Background Noise, Echo, Multiple Speakers, and Interruption Control

**Dependencies:** Phase 2.

**Priority:** Critical.

### Objective

Make voice interaction reliable in realistic shopping environments.

### Backend and audio-processing tasks

- Configure and validate VAD.
- Integrate appropriate noise suppression.
- Use available acoustic echo cancellation.
- Handle continuous fan and AC noise.
- Handle intermittent traffic, horns, and construction noise.
- Evaluate diarization and active-speaker detection where supported.
- Distinguish customer-directed speech from unrelated background conversation.
- Implement wake-word or direct-address handling if justified by the selected audio architecture.
- Establish confidence and ambiguity handling.
- Maintain primary customer session ownership.

### Interruption control

Implement separate behavior for:

- Barge-in.
- Stop speaking.
- Pause.
- Resume.
- Mute.
- End conversation.

The system must not confuse these commands.

A stop command must cancel current playback and prevent stale audio from restarting.

A paused session must not automatically resume because of background speech.

### Frontend tasks

- Synchronize audio state with the character animation.
- Display interruption and pause states.
- Provide accessible stop and mute controls.
- Show recovery when microphone or audio processing fails.
- Provide manual or text fallback.

### Database impact

No new database schema should be introduced solely for temporary audio-processing state unless the existing architecture demonstrates a requirement.

### Testing

- Fan and AC.
- Traffic and horns.
- Construction noise.
- Low microphone volume.
- Loudspeaker echo.
- Headphones and Bluetooth.
- Multiple people speaking.
- Television and recorded speech.
- Wake-word false activation.
- Customer interruption during TTS.
- Stop during a long response.
- Pause with background speech.
- Explicit resume.
- Urdu and English code-switching.

### Proposed acceptance criteria

- No automatic resumption after pause.
- No stale audio after interruption.
- Stop-speaking succeeds in at least 98% of defined test cases.
- Barge-in playback cancellation target: under 300 ms.
- Local stop target: under 150 ms after a validated trigger reaches the playback controller.
- Customer ownership accuracy target: at least 95% on a defined evaluation set.
- False activation target: at most 1% of defined non-customer speech events.

These are proposed test targets, not guaranteed performance. Measure precision, recall, false activations, and latency separately.

### Completion checkpoint

Voice interaction remains controllable and usable in realistic noise and multi-speaker scenarios.

---

## Phase 4 — Store-Specific Knowledge and Secure Retrieval

**Dependencies:** Phase 1 tenant/session foundation; Phase 2 conversational integration.

**Priority:** Critical.

### Objective

Enable the AI Salesman to understand the correct store's business information, products, and policies without exposing another store's data.

### Backend tasks

- Audit existing tenant-aware data access.
- Identify approved store knowledge sources.
- Implement or extend knowledge ingestion using existing infrastructure.
- Define document validation and processing.
- Establish tenant-scoped retrieval.
- Track document source, version, status, and store ownership.
- Support updates, removal, and re-indexing.
- Establish a relevance threshold and safe fallback.
- Separate document-based knowledge from live commerce information.

### RAG requirements

Use RAG where appropriate for:

- FAQs.
- Product descriptions.
- Product manuals.
- Size guides.
- Care instructions.
- Store information.
- Shipping policies.
- Return and replacement policies.

Use authoritative services for:

- Current product price.
- Current inventory.
- Variant availability.
- Discount eligibility.
- Cart totals.
- Order status.

### MCP and tool boundary

If MCP is already present or approved for integration:

- Reuse existing infrastructure where appropriate.
- Expose only narrow, approved tools.
- Validate tenant context independently.
- Validate customer/session ownership.
- Restrict tools by operation and permission.
- Do not expose arbitrary SQL or unrestricted database access.

If MCP is not present, assess whether existing backend services can provide the required secure boundary without introducing a new MCP server.

### Frontend tasks

- Display grounded answers.
- Provide clear fallback when information is unavailable.
- Keep store-specific context synchronized with the active storefront.

### Database impact

Evaluate whether existing PostgreSQL infrastructure can support the required metadata and vector retrieval.

Only recommend vector extensions, tables, indexes, or migrations after inspecting the current database and migration history.

### Testing

- Correct store knowledge.
- Cross-store retrieval attempts.
- Missing documents.
- Outdated documents.
- Deleted documents.
- Conflicting policies.
- Low-confidence retrieval.
- Prompt injection inside retrieved documents.
- Tenant context forgery.
- Database or retrieval outage.

### Acceptance criteria

- Every retrieval is tenant-scoped.
- Cross-tenant data is rejected.
- Deleted or unpublished knowledge is not presented as current.
- Dynamic commerce facts are not fabricated from embeddings.
- The AI admits when approved information is unavailable.
- No unrestricted database access is exposed to the LLM.

### Completion checkpoint

Store-specific answers are grounded, current where necessary, and isolated between tenants.

---

## Phase 5 — Product Discovery and Recommendation Engine

**Dependencies:** Phase 4 knowledge foundation and verified product/catalog access.

**Priority:** Critical.

### Objective

Enable the AI Salesman to understand shopping requirements and recommend suitable products from the active store.

### Backend tasks

- Audit the current product search and catalog services.
- Reuse existing category, filter, variant, pricing, and inventory services.
- Implement requirement extraction.
- Implement structured product filtering.
- Add semantic search only if needed.
- Apply tenant filtering before candidate retrieval.
- Verify product publication and purchasability.
- Verify live price and variant availability.
- Implement candidate ranking.
- Return stable product and variant identifiers.
- Provide grounded recommendation explanations.

### Recommendation requirements

Understand:

- Product category.
- Color and shade.
- Size.
- Material.
- Style.
- Budget.
- Required features.
- Occasion or intended use.
- Availability.
- Preferred and excluded attributes.

Separate hard constraints from preferences.

A strict budget ceiling, required category, and required available variant must not be overridden by a high recommendation score.

Do not invent products, attributes, discounts, ratings, materials, stock, or product benefits.

### Frontend tasks

- Reuse existing product cards.
- Display recommended products using stable identifiers.
- Keep displayed prices and availability synchronized.
- Support comparison and product-detail navigation.
- Resolve references such as "the second product" against the active recommendation set.
- Handle product changes and stale recommendation results.

### Database impact

Inspect existing catalog attributes and variant relationships.

Recommend additional structured attributes only if existing product data cannot support required filters.

Do not duplicate the product catalog.

### Testing

- Product discovery.
- Category recognition.
- Color and size matching.
- Material and style matching.
- Strict budget.
- Out-of-stock variants.
- Product comparison.
- Similar alternatives.
- No matching product.
- Product price changes.
- Inventory changes.
- Cross-store recommendations.
- Missing product attributes.

### Acceptance criteria

- No fabricated products.
- Every recommended product belongs to the active store.
- Hard constraints are enforced.
- Variant availability is verified.
- Dynamic price and inventory claims use authoritative data.
- Product cards match the actual products referenced by the AI.
- Missing information is communicated honestly.

### Completion checkpoint

Customers can discover, compare, and receive grounded recommendations from their active store.

---

## Phase 6 — Voice-Controlled Frontend Navigation and Action Execution

**Dependencies:** Phase 5 product discovery and existing frontend action capabilities.

**Priority:** High.

### Objective

Allow the AI Salesman to navigate the existing storefront through validated, controlled frontend actions.

### Backend tasks

- Define structured action requests.
- Validate session, tenant, and resource ownership.
- Provide only the approved action capabilities.
- Correlate action requests and acknowledgments.
- Prevent duplicate or stale requests.
- Keep backend commerce services authoritative.

### Frontend tasks

- Audit and reuse existing routing and navigation.
- Implement an allowlisted action dispatcher.
- Support category navigation.
- Support product-section navigation.
- Support scrolling.
- Support approved filtering and sorting.
- Support product highlighting.
- Open product details.
- Select validated variants.
- Coordinate with the existing cart.
- Navigate to existing checkout.

### Action verification

Use a defined action lifecycle:

- REQUESTED.
- VALIDATING.
- APPROVED.
- EXECUTING.
- VERIFYING.
- CONFIRMED.
- FAILED.
- CANCELLED.
- EXPIRED.

Do not report success merely because an action request was sent.

Verify actual frontend state and backend results where applicable.

Never allow the LLM to execute arbitrary JavaScript, arbitrary DOM manipulation, or unrestricted URLs.

### Testing

- Category navigation.
- Automatic scrolling.
- Product highlighting.
- Product-detail opening.
- Variant selection.
- Invalid product reference.
- Stale action.
- Manual navigation during AI action.
- Repeated action request.
- Cart synchronization.
- Network failure during action.

### Acceptance criteria

- Only allowlisted actions can execute.
- Actions reference stable product and variant IDs.
- Product visibility is verified before claiming it was shown.
- Manual user interaction is not overwritten by stale AI actions.
- Cart mutations require backend confirmation.
- No false action-success messages.

### Completion checkpoint

Voice navigation works reliably without bypassing existing storefront functionality.

---

## Phase 7 — Cart, Checkout, and Secure Order Assistance

**Dependencies:** Phases 5 and 6.

**Priority:** High.

### Objective

Allow the AI Salesman to guide customers through the existing order journey without compromising checkout or payment integrity.

### Backend tasks

- Audit and reuse the existing cart and checkout services.
- Validate product, variant, quantity, and inventory.
- Recalculate prices and totals through authoritative services.
- Validate delivery and discount information.
- Implement safe idempotent order submission.
- Bind approval to the exact reviewed order version.
- Prevent duplicate submission.
- Verify order ownership and status.

### Frontend tasks

- Synchronize voice-selected products with the existing cart.
- Guide the customer through existing checkout fields.
- Support voice-assisted entry of supported customer details.
- Allow manual editing at all times.
- Detect customer edits.
- Present a complete order summary.
- Require explicit final confirmation.
- Display actual submission and payment status.

### Explicit approval requirement

The AI must not place an order based on vague statements such as:

- "Okay."
- "Fine."
- "Looks good."
- "Continue."

Require an unambiguous confirmation such as:

"Yes, place my order."

Bind the confirmation to:

- Active store.
- Customer/session.
- Exact products and variants.
- Quantities.
- Verified prices.
- Delivery details.
- Final payable total.
- Reviewed order version.

Any material change invalidates the earlier confirmation.

### Database impact

Reuse the existing order, cart, and checkout schema.

Only recommend schema changes when a demonstrated integrity or authorization requirement cannot be addressed using existing mechanisms.

### Testing

- Add to cart.
- Update quantity.
- Remove item.
- Unavailable variant.
- Price change.
- Inventory change.
- Voice-assisted form filling.
- Invalid phone number.
- Incorrect address.
- Manual correction.
- Incomplete checkout.
- Incorrect order summary.
- Ambiguous confirmation.
- Explicit confirmation.
- Change after confirmation.
- Duplicate submission.
- Network timeout.
- Payment pending or failed.

### Acceptance criteria

- All commerce facts are verified by backend services.
- Manual checkout remains available.
- Order totals match authoritative calculations.
- Every tested order submission requires explicit approval.
- Material changes invalidate previous approval.
- No duplicate orders are created during retries.
- Order creation is not misrepresented as payment success.
- No unauthorized customer can access another customer's order.

### Completion checkpoint

A customer can complete the approved order journey with explicit confirmation and reliable order-state reporting.

---

## Phase 8 — Animated AI Salesman UI and Existing Storefront Integration

**Dependencies:** Phase 1 voice session and agreed interaction-state contracts. Core voice, interruption, and commerce functionality should already have testable interfaces.

**Priority:** High.

### Objective

Integrate the animated AI Salesman experience into the existing storefront without redesigning or breaking it.

### Frontend tasks

- Audit existing layouts, styles, animations, components, and assets.
- Reuse existing design infrastructure.
- Implement the full-screen black welcome experience.
- Integrate the approved virtual character.
- Implement the natural greeting.
- Support optional customer-name collection.
- Support optional voice preference selection.
- Transition the character to the left.
- Reveal the existing storefront.
- Implement compact persistent assistant controls.
- Synchronize animations with actual voice states.
- Support responsive desktop, tablet, and mobile layouts.
- Support manual shopping mode.
- Preserve all existing customer navigation and shopping controls.

### Backend tasks

- Provide verified store display information and supported AI configuration.
- Reuse existing tenant configuration mechanisms where possible.
- Avoid storing unnecessary customer identity or voice data.

### Testing

- Welcome experience.
- Greeting.
- Name skipped.
- Voice preference changed.
- Welcome transition.
- Listening and speaking animations.
- Stop-speaking animation.
- Microphone denied.
- AI disabled.
- AI reactivated.
- Manual shopping mode.
- Mobile layout.
- Existing storefront interactions.

### Acceptance criteria

- Existing storefront layout and behavior remain intact.
- The AI interface does not block normal shopping.
- Animation states reflect actual system state.
- Microphone and audio resources are correctly released.
- Manual shopping works when the AI is disabled.
- Responsive layouts do not obstruct important storefront controls.

### Completion checkpoint

The AI Salesman interface is integrated and visually consistent without unnecessary storefront redesign.

---

## Phase 9 — Security, Privacy, Reliability, and Performance Hardening

**Dependencies:** Phases 1–8. Security foundations must already be present in earlier phases; this phase validates and hardens the complete integrated system.

**Priority:** Critical release gate.

### Backend tasks

- Validate tenant and customer authorization.
- Validate tool permissions.
- Enforce secure data access.
- Restrict MCP or backend tools.
- Add bounded retries and timeouts.
- Add idempotency.
- Add circuit breakers where appropriate.
- Implement safe service-failure handling.
- Add rate limiting and concurrency controls.
- Protect secrets and sensitive data.
- Establish secure logging and audit events.

### Frontend tasks

- Handle disconnections and reconnections.
- Prevent stale audio and stale action execution.
- Provide clear manual and text fallbacks.
- Prevent duplicate submissions.
- Handle session expiration.
- Recover from microphone and playback failures.

### Privacy requirements

- Clear microphone notice and activation.
- No unintended background recording.
- Explicit pause, mute, stop, and end behavior.
- Minimal audio and transcript retention.
- Encryption in transit and at rest.
- Sensitive data redaction.
- No credentials or payment secrets in logs.
- Defined data deletion and retention policies.
- No use of voice or spoken names as authentication.

### Performance requirements

Measure:

- Speech-end to first audible response.
- STT latency.
- LLM first-token latency.
- TTS first-audio latency.
- Network and playback buffering.
- Product search latency.
- Backend lookup latency.
- Frontend action latency.
- Session startup and cleanup.
- Per-session and per-store AI cost.

### Proposed targets

- Speech-end to first audible response: p50 under 1.5 seconds and p95 under 3 seconds.
- Barge-in cancellation: under 300 ms.
- Local stop: under 150 ms after validated trigger reaches playback controller.
- Product lookup: p95 under 500 ms where infrastructure and data access allow.
- No cross-tenant access.
- No unauthorized commerce operations.
- No duplicate order creation.
- No false success messages.

Treat targets as evaluation objectives, not guaranteed service-level commitments.

### Testing

- Tenant access attacks.
- Forged store context.
- Unauthorized tool calls.
- Prompt injection.
- Malicious product descriptions.
- Expired tokens.
- Database timeout.
- MCP outage.
- LLM outage.
- STT outage.
- TTS outage.
- Rate limiting.
- Concurrent sessions.
- Retry and idempotency.
- Sensitive logging.
- Resource cleanup.
- AI cost spikes.

### Completion checkpoint

Security, privacy, reliability, and performance requirements are independently verified and documented.

---

## Phase 10 — Comprehensive QA, Regression, and Controlled Release

**Dependencies:** All functional phases.

**Priority:** Final release gate.

### Objective

Prove that the AI Salesman works correctly and that existing MerchantBazaar functionality remains intact.

### Required testing layers

1. Unit testing.
2. Component testing.
3. Backend integration testing.
4. Frontend integration testing.
5. End-to-end testing.
6. Voice and audio testing.
7. Tenant isolation testing.
8. Security testing.
9. Performance and load testing.
10. Failure-recovery testing.
11. Accessibility testing.
12. Regression testing.

### Required test coverage

Include:

- Normal voice interaction.
- Background noise.
- Multiple speakers.
- Wake-word and false activation.
- Interruption and stop commands.
- Pause and resume.
- Conversation context.
- Product recommendations.
- Wrong product variants.
- Product and price changes.
- Frontend navigation.
- Automatic scrolling.
- Manual navigation conflicts.
- Cart synchronization.
- Order form filling.
- Explicit final order confirmation.
- Duplicate-order prevention.
- Tenant isolation.
- Unauthorized database access.
- Prompt injection.
- Network failures.
- Service outages.
- Manual shopping mode.
- Responsive UI.
- Accessibility.
- Performance and concurrency.
- Existing platform regression.

### Existing platform regression

Establish and compare the original platform baseline with the AI-enabled platform.

Verify existing behavior for:

- User registration and authentication.
- Storefront loading.
- Store navigation.
- Product listing.
- Product details.
- Product variants.
- Search and filtering.
- Cart.
- Checkout.
- Payment.
- Order creation.
- Customer account.
- Existing store and platform workflows.

Do not assume these features are all implemented. First verify which features actually exist.

### Release gates

- No unresolved critical security defects.
- No cross-tenant data exposure.
- No unauthorized order operations.
- No duplicate order submission.
- No false order or payment success.
- Critical regression tests pass.
- Critical voice and interruption tests pass.
- Manual shopping remains functional.
- Required performance and failure-recovery tests pass.
- Known limitations are documented.

### Completion checkpoint

Provide a QA report, release recommendation, unresolved-risk register, and explicit go/no-go decision.

---

# 5. REQUIRED OUTPUT FOR EVERY PHASE

For each phase, produce the following detailed information.

## 5.1 Phase overview

- Phase number and name.
- Priority.
- Business objective.
- Technical objective.
- Expected result.
- Dependencies.
- Estimated complexity.
- Main risks.

## 5.2 Existing file reuse map

Identify exact verified existing files.

For each file, explain:

- Current responsibility.
- Current behavior.
- Why it should be reused.
- What must be extended, if anything.
- Which other files depend on it.

## 5.3 File-level change plan

Separate:

**Existing files to reuse without changes**

**Existing files likely to be modified**

**Potential new files**

For each proposed new file, justify why an existing component or service cannot reasonably handle the responsibility.

Do not recommend broad folder restructuring.

## 5.4 Backend implementation plan

List:

- Existing services to reuse.
- Existing APIs to extend.
- Required business logic.
- Required validation.
- Security boundaries.
- Error handling.
- Integration dependencies.
- Backend testing.

## 5.5 Frontend implementation plan

List:

- Existing components to reuse.
- Existing pages and layouts to preserve.
- Existing state management to reuse.
- Required UI changes.
- Required interaction states.
- API integration.
- Error and fallback states.
- Frontend testing.

## 5.6 Database impact assessment

Explicitly select one:

- No database changes required.
- Existing database structures can be extended.
- New database structures may be necessary.
- Further investigation required.

If changes are proposed, document:

- Existing tables/models affected.
- Proposed tables/models, if necessary.
- Relationships.
- Tenant ownership.
- Indexing.
- Migration risks.
- Backward compatibility.
- Data migration requirements.
- Rollback considerations.

Do not create or execute migrations during this read-only task.

## 5.7 Testing and acceptance

For each phase, provide:

- Test scenarios.
- Preconditions.
- Test steps.
- Expected results.
- Pass/fail conditions.
- Severity.
- Regression requirements.
- Evidence required.

## 5.8 Completion checkpoint

A phase must not be marked complete merely because code was written.

It is complete only when:

- Its functionality is verified.
- Its acceptance criteria pass.
- Existing functionality remains intact.
- Its dependencies are satisfied.
- No critical unresolved defect remains.
- Its documentation and evidence are available.

---

# 6. DEPENDENCY AND EXECUTION MANAGEMENT

Provide a dependency diagram and a recommended execution sequence.

Use this high-level sequence:

1. Read-only audit.
2. Integration foundation and voice session.
3. Streaming conversation.
4. Noise, echo, interruption, and speaker handling.
5. Store-specific knowledge and secure retrieval.
6. Product discovery and recommendations.
7. Frontend navigation and action execution.
8. Cart, checkout, and order assistance.
9. Animated UI integration.
10. Security, privacy, and performance hardening.
11. Comprehensive QA and controlled release.

Identify opportunities for safe parallel work, but do not allow parallel phases to introduce conflicting changes to shared files or APIs.

For each phase, specify:

- Required input.
- Expected output.
- Blocking dependencies.
- Review point.
- Approval requirement.
- Rollback strategy.
- Definition of done.

---

# 7. CHANGE CONTROL AND APPROVAL PROCESS

Use this approval process for all implementation phases.

**Stage 1 — Audit**

Inspect and document the actual project. No changes.

**Stage 2 — Phase proposal**

Present the exact phase scope, affected files, database impact, risks, and tests.

**Stage 3 — Explicit approval**

Wait for the user's approval for that phase.

**Stage 4 — Implementation**

Only after approval, implement the approved phase and avoid unrelated modifications.

**Stage 5 — Verification**

Run relevant tests and regression checks. Report changed files and actual results.

**Stage 6 — Review and next phase**

Present the completed phase report and wait for approval before proceeding to the next phase.

Approval of one phase does not automatically approve future phases.

If implementation reveals that a new dependency, schema change, architectural refactor, or additional file is necessary beyond the approved scope, stop and request approval before proceeding.

---

# 8. FINAL READ-ONLY DELIVERABLE

At the end of this task, provide a professional final report containing:

1. Executive summary.
2. Actual codebase architecture.
3. Existing functionality and reusable components.
4. Approved AI Salesman architecture mapping.
5. Identified gaps.
6. Detailed phased roadmap.
7. Exact verified existing file paths.
8. Potential new files with justification.
9. Backend and frontend task breakdown.
10. Database impact assessment.
11. Phase dependencies.
12. Testing and acceptance criteria.
13. Performance targets.
14. Security and privacy risks.
15. Technical debt and integration risks.
16. Estimated complexity and relative effort.
17. Phase completion checkpoints.
18. Recommended implementation order.
19. Explicit items requiring user approval.
20. Final recommendation.

Use verified findings and clearly label assumptions or unknowns.

Do not claim implementation has occurred.

Do not generate code.

Do not modify the repository.

Do not make configuration or database changes.

**FINAL INSTRUCTION: This is a read-only final audit and roadmap-planning task. Stop after presenting the report. Wait for explicit user approval before any implementation begins.**