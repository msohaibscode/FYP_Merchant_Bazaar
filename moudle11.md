# Technical Implementation Prompt: Production Reliability, Security, Privacy, and Performance for the Customer-Facing AI Salesman

## 1. Project Context and Objective

Act as a Senior Production AI Systems Engineer, AI Infrastructure Architect, Voice Systems Engineer, Application Security Engineer, and Backend Reliability Engineer.

We are developing a Shopify-like, multi-tenant e-commerce platform. Its primary differentiating feature is a dedicated, intelligent, real-time AI Voice Salesman for every individual store.

Each store's AI Salesman must provide a natural shopping experience while securely accessing that store's products, inventory, prices, variants, policies, and authorized commerce functionality.

Your task is to design and implement a production-grade reliability, security, privacy, and performance layer across the entire Customer-Facing AI Salesman system.

The system must remain reliable under:

- High numbers of concurrent customers.
- Slow or unstable internet connections.
- Background noise and poor microphone quality.
- Speech recognition and speech synthesis failures.
- LLM provider outages and rate limits.
- MCP server interruptions.
- Database timeouts and connection failures.
- Frontend/backend synchronization problems.
- Repeated customer requests and duplicate actions.
- Malicious prompts and unauthorized requests.
- High AI usage and unexpected operating costs.

**Critical requirement:** Before implementation, inspect the existing frontend, backend, database, authentication, voice infrastructure, AI orchestration, MCP integration, product services, cart, checkout, and deployment architecture.

Do not assume a particular framework, service, database schema, API endpoint, or infrastructure component already exists.

Reuse existing architecture and business logic wherever possible. Do not introduce unnecessary microservices or duplicate existing systems.

Do not redesign or break existing storefront functionality.

Do not write an entirely separate commerce system for the AI Salesman.

---

## 2. End-to-End Reliability Architecture

Design a reliability architecture covering the complete customer interaction:

Customer Browser
→ Microphone and Audio Processing
→ Voice Activity Detection
→ Speech Recognition
→ Voice Interaction Controller
→ AI Salesman Orchestrator
→ Tenant Context and Authorization
→ Intent Understanding
→ Product Discovery / Store Knowledge
→ Secure Backend or MCP Tools
→ Database and Commerce Services
→ Response Generation
→ Text-to-Speech
→ Streaming Audio Playback
→ Frontend State Synchronization

Each layer must have:

- Defined responsibilities.
- Input and output validation.
- Timeouts.
- Failure handling.
- Cancellation support.
- Retry policies.
- Structured error reporting.
- Performance monitoring.
- Security boundaries.

A failure in one component must not unnecessarily crash the entire shopping experience.

Introduce appropriate isolation between voice processing, AI reasoning, product retrieval, commerce operations, and frontend execution.

Use asynchronous operations for work that does not need to block the customer's immediate interaction.

Examples include:

- Knowledge indexing.
- Analytics processing.
- Noncritical audit enrichment.
- Usage aggregation.
- Background document processing.
- Nonurgent recommendation calculations.
- Cost reporting.

Keep customer-critical operations responsive and properly coordinated.

---

## 3. End-to-End Voice Latency and Streaming Performance

Optimize the entire voice pipeline, not just LLM response generation.

Measure these stages independently:

1. Customer speech detection.
2. Audio capture and transmission.
3. Speech recognition.
4. Intent understanding.
5. Product retrieval or tool execution.
6. LLM first-token generation.
7. Response preparation.
8. TTS first-audio generation.
9. Audio transmission.
10. Actual browser playback.

Implement streaming wherever the selected providers and existing architecture support it.

The customer should not need to wait for the entire AI response before hearing the beginning of an answer.

Requirements:

- Stream recognized speech or partial transcription when appropriate.
- Begin generating the response as soon as sufficient context is available.
- Stream TTS audio in ordered chunks.
- Maintain audio sequence and response identifiers.
- Handle interrupted or cancelled responses.
- Prevent old audio chunks from playing after a newer response begins.
- Avoid buffering unnecessarily large audio payloads.
- Keep frontend playback synchronized with the current response.
- Support natural turn-taking and customer interruptions.
- Do not speak incomplete or unverified commerce information.

### Proposed initial latency targets

These are engineering targets for controlled environments, not guaranteed provider performance.

| Operation | Target |
|---|---:|
| Local stop playback after validated stop trigger | Under 150 ms |
| Barge-in playback interruption | Under 300 ms |
| Voice activity detection | Under 200 ms |
| Speech-end to first audible response, p50 | Under 1.5 seconds |
| Speech-end to first audible response, p95 | Under 3 seconds |
| Cached/simple product lookup | Under 500 ms |
| Product search, p95 | Under 1.5 seconds |
| Live price/stock lookup, p95 | Under 500 ms |
| Frontend local navigation action, p95 | Under 1 second |

For multi-step operations, establish separate budgets rather than treating every request as a single latency number.

Record p50, p95, p99, and maximum observed latency.

Never improve latency by skipping authorization, using stale prices, skipping stock validation, or returning fabricated answers.

---

## 4. Asynchronous Operations and Cancellation

Design asynchronous execution for long-running AI and commerce operations.

Examples:

- Speech recognition.
- LLM generation.
- Product search.
- RAG retrieval.
- MCP requests.
- TTS generation.
- Knowledge retrieval.
- Background analytics.

Requirements:

- Use asynchronous I/O where supported.
- Avoid blocking the main application event loop.
- Define maximum execution times.
- Propagate cancellation signals across dependent operations.
- Cancel unnecessary work when the customer interrupts, stops, or ends a session.
- Do not allow abandoned requests to continue consuming expensive AI resources unnecessarily.
- Use bounded concurrency and backpressure.
- Prevent unbounded queues.
- Apply request deadlines across service boundaries.
- Distinguish cancellation from an actual processing failure.

Every response and action must have a correlation identifier.

If the customer interrupts a response, the system must prevent delayed LLM or TTS results from being played afterward.

A cancelled operation must not silently execute a consequential commerce action later.

---

## 5. Concurrent Customer Sessions and Session Isolation

The platform must support multiple customers interacting with different stores simultaneously.

Design safe concurrency across:

- Different stores.
- Multiple customers within the same store.
- Multiple browser tabs.
- Multiple voice sessions belonging to one customer.
- Reconnecting customers.
- Multiple devices.
- Simultaneous product searches.
- Simultaneous cart operations.

Every session must have a unique and securely validated session identifier.

Maintain an appropriate session context containing:

- Tenant/store ID.
- Session ID.
- Authenticated customer identity when available.
- Guest session identity when applicable.
- Current conversation state.
- Active AI response ID.
- Current shopping requirements.
- Active product recommendation context.
- Current cart context.
- Selected product and variant.
- Pending frontend action.
- Current order preparation state.
- Permission and session expiration information.

### Isolation requirements

- Never share conversation memory between unrelated customers.
- Never share shopping preferences across tenants.
- Never allow one store's AI Salesman to retrieve another store's knowledge.
- Scope caches by tenant and appropriate customer/session identity.
- Scope temporary files and audio streams to their authorized session.
- Validate ownership before reading or modifying carts and orders.
- Prevent concurrent requests from overwriting newer session state.
- Protect against stale asynchronous responses.
- Use versioning or optimistic concurrency where appropriate.
- Define session expiration and reconnection behavior.
- Prevent session identifiers from becoming authorization credentials.

A tenant ID supplied by a browser or LLM must never be trusted by itself.

Resolve tenant context through a trusted server-side process.

---

## 6. API Reliability and External Provider Failures

Create a centralized failure-handling strategy for external APIs.

Cover:

- LLM providers.
- Speech-to-text providers.
- Text-to-speech providers.
- Embedding providers.
- Vector retrieval services.
- MCP servers.
- Payment and checkout integrations where relevant.
- Other external services used by the Salesman.

For every dependency, define:

- Connection timeout.
- Request timeout.
- Maximum response size.
- Retry policy.
- Retryable error classification.
- Circuit-breaker behavior.
- Health status.
- Fallback behavior.
- Logging and alerting.

### Retry requirements

Retry only failures that are safe and appropriate to retry.

Examples of potentially retryable failures:

- Temporary network interruptions.
- Provider HTTP 429 responses, respecting Retry-After.
- Temporary service unavailability.
- Transient connection failures.
- Selected transient database errors.

Do not automatically retry:

- Authentication failures.
- Authorization failures.
- Invalid requests.
- Unsupported operations.
- Permanent validation errors.
- Consequential write operations without idempotency protection.

Use exponential backoff with jitter and strict retry limits.

Do not allow several service layers to retry independently without a shared deadline. This can multiply requests and increase latency and cost.

### Circuit breakers

Implement circuit breakers for repeatedly failing external dependencies.

States should include:

- CLOSED.
- OPEN.
- HALF_OPEN.

When a provider repeatedly fails:

1. Stop sending unnecessary requests.
2. Return an appropriate fallback.
3. Monitor recovery.
4. Allow controlled test requests.
5. Restore normal traffic after successful recovery.

A failure in an optional AI capability must not automatically make the entire storefront unavailable.

---

## 7. Speech Recognition Failure Handling

Speech recognition must handle real-world customer environments.

Identify and handle:

- Background noise.
- Low microphone volume.
- Incomplete sentences.
- Poor internet connectivity.
- Unsupported languages.
- Low-confidence transcription.
- Incorrect product names.
- Similar-sounding colors and sizes.
- Urdu-English code switching.
- Multiple speakers.
- Customer interruptions.
- Empty or corrupted audio.
- Speech recognition provider timeouts.

Requirements:

- Maintain transcription confidence where the provider exposes it.
- Distinguish incomplete speech from a completed customer request.
- Avoid executing consequential actions from uncertain transcriptions.
- Ask the customer to repeat only the unclear information.
- Preserve already confirmed shopping requirements.
- Do not unnecessarily restart the entire conversation.
- Support text input when voice recognition is unavailable.
- Display transcription where appropriate so the customer can correct it.
- Provide a clear microphone and connection status.

For sensitive or consequential details such as delivery addresses, phone numbers, product variants, and quantities, use explicit confirmation when transcription confidence or interpretation is uncertain.

Never silently change a customer's intended size, color, quantity, or address.

---

## 8. Text-to-Speech Failure Handling

The AI Salesman must remain usable when TTS is unavailable.

Handle:

- TTS provider timeout.
- Provider rate limits.
- Invalid audio responses.
- Corrupted audio chunks.
- Playback errors.
- Unsupported voice or language.
- Network disconnection.
- Audio interruption.
- Browser audio restrictions.
- Delayed audio arriving after cancellation.

Requirements:

- Validate audio responses before playback.
- Preserve audio chunk ordering.
- Associate audio with a unique response ID.
- Cancel obsolete audio.
- Stop playback immediately when required.
- Avoid replaying previous responses after reconnection.
- Show the text response if audio cannot be played.
- Provide an option to retry audio generation.
- Allow customers to continue shopping without voice.

The system must never become unusable merely because TTS is unavailable.

If text generation works but TTS fails, display the answer and switch to text interaction.

If both fail, provide a clear recovery message and preserve access to the existing storefront.

---

## 9. MCP Outages and Secure Tool Execution

MCP must be treated as an external or separately failing integration boundary.

Cover:

- MCP connection failure.
- MCP server unavailable.
- Request timeout.
- Invalid tool schema.
- Tool execution error.
- Unauthorized tool request.
- Expired credentials.
- Invalid response.
- Partial operation failure.
- Duplicate tool execution.
- Database failure behind MCP.

Requirements:

- Validate every tool request before execution.
- Use an allowlist of permitted tools.
- Enforce tenant and customer authorization independently of the LLM.
- Validate all tool arguments.
- Enforce request timeouts.
- Apply idempotency to supported write operations.
- Validate tool responses before passing them to the AI.
- Do not expose raw database errors, internal credentials, or stack traces.
- Record structured tool execution outcomes.
- Distinguish tool unavailable from product not found.
- Never invent successful tool execution.

Use read-only fallback information only when its freshness and suitability are explicitly established.

Do not use stale cached inventory, prices, discounts, or order information as if they were current.

If MCP is unavailable:

- Product discovery may use an approved fresh read-only alternative if available.
- Dynamic price and inventory claims must be withheld until verified.
- Cart modifications must not be falsely reported as successful.
- Checkout and order submission must not proceed without authoritative backend validation.
- Offer text support or manual shopping.

Never allow the AI to bypass the MCP authorization layer by generating direct SQL or calling unrestricted database operations.

---

## 10. Database Reliability and Transaction Safety

Design for temporary database failures and high concurrent workloads.

Handle:

- Connection pool exhaustion.
- Query timeouts.
- Deadlocks.
- Transaction failures.
- Database unavailable.
- Slow queries.
- Stale reads.
- Concurrent cart updates.
- Concurrent inventory changes.
- Connection interruption during writes.

Requirements:

- Configure bounded connection pools.
- Apply query timeouts.
- Use appropriate indexes.
- Use transactions for related commerce operations.
- Use optimistic concurrency or locking where required.
- Avoid holding transactions open while waiting for LLM or TTS responses.
- Keep external AI requests outside database transactions.
- Apply tenant-aware database access.
- Use safe transaction rollback.
- Monitor connection pool utilization.
- Prevent unlimited database retries.

### Critical commerce rules

The database or authoritative commerce service must remain the source of truth for:

- Product publication status.
- Current prices.
- Variant availability.
- Inventory.
- Discounts.
- Cart totals.
- Delivery charges.
- Order creation.
- Payment state.
- Order status.

Embeddings, conversation memory, and LLM-generated text must never replace authoritative commerce data.

If inventory changes during checkout, revalidate before the final operation.

If a transaction fails, report failure or an uncertain state honestly.

Never tell the customer that an order was placed unless the authoritative system confirms it.

---

## 11. Frontend and Backend Synchronization

The AI Salesman may request frontend actions, but the frontend must validate and verify their actual execution.

Cover:

- Product cards.
- Product detail views.
- Category navigation.
- Search and filters.
- Sorting.
- Product highlighting.
- Variant selection.
- Cart updates.
- Checkout navigation.
- Loading states.
- Errors.
- Reconnection.
- Manual customer interaction.

Every action must have:

- Unique action ID.
- Session ID.
- Tenant context.
- Action type.
- Target product or variant ID where applicable.
- Request version.
- Expected result.
- Execution status.

Use an explicit action lifecycle:

REQUESTED → VALIDATING → APPROVED → EXECUTING → VERIFYING → CONFIRMED / FAILED / CANCELLED / EXPIRED.

Requirements:

- Use stable product and variant IDs, never rely only on product card positions.
- Validate actions against the current storefront state.
- Verify the actual rendered result.
- Cancel outdated requests.
- Ignore stale responses.
- Prevent duplicate frontend execution.
- Detect manual customer changes.
- Avoid overwriting a customer's manual selection.
- Keep frontend state synchronized with backend-confirmed commerce state.

A frontend animation or optimistic UI update is not proof that a cart or order operation succeeded.

Only report confirmed actions after the appropriate authoritative confirmation.

If synchronization fails, show the actual current state and offer a safe recovery option.

---

## 12. Retries, Idempotency, and Duplicate Action Prevention

This is a critical requirement for commerce safety.

Design idempotency for operations such as:

- Adding products to cart.
- Updating quantities.
- Removing cart items.
- Applying coupons.
- Creating checkout sessions.
- Submitting orders.
- Creating support requests where duplicates matter.
- Other consequential tool operations.

Use unique idempotency keys generated and managed by a trusted application layer.

Bind the key to the appropriate:

- Tenant.
- Customer or authorized guest session.
- Operation type.
- Target resource.
- Request payload or request version.

The backend must recognize repeated requests and return the appropriate previous result instead of executing the same operation twice.

### Required duplicate-prevention scenarios

1. Customer says "Add this product" twice.
2. Voice transcription produces duplicate events.
3. Browser retries after a network timeout.
4. MCP times out after the backend already completed the operation.
5. Customer clicks a button while the voice action is executing.
6. The customer reconnects and repeats a request.
7. A queued request is delivered more than once.
8. The same order submission reaches the backend twice.
9. The frontend receives an old action response after a newer action.

For cart operations, distinguish between:

- A new request to add another quantity.
- A duplicate delivery of the same request.

Do not accidentally suppress an intentional second purchase.

For order submission:

- Bind approval to the exact reviewed order version.
- Revalidate price, stock, customer information, and final total.
- Use backend idempotency.
- Reconcile uncertain outcomes before retrying.
- Never blindly resubmit after a timeout.

A network timeout does not prove that the original operation failed.

---

## 13. Fallback to Text and Manual Shopping

Voice is an optional shopping interface, not a mandatory dependency.

Design graceful degradation across the entire customer journey.

### Fallback levels

Level 1: Full voice experience.

- Voice input.
- AI reasoning.
- Spoken response.
- Frontend synchronization.

Level 2: Voice input with text response.

- Speech recognition remains available.
- AI response is displayed as text.
- TTS is disabled or unavailable.

Level 3: Text-based AI Salesman.

- Text input.
- AI responses.
- Product recommendations.
- Supported product and policy retrieval.
- Authorized frontend actions.

Level 4: Manual storefront shopping.

- Normal search.
- Categories.
- Product pages.
- Filters.
- Cart.
- Existing checkout.
- Existing account and order functionality.

### Requirements

- Detect which capabilities are unavailable.
- Switch to a safe supported mode.
- Inform customers without technical jargon.
- Preserve shopping context when safe.
- Never repeatedly ask for microphone permissions.
- Never force customers to restart shopping after a recoverable failure.
- Keep manual storefront functionality available.
- Provide an easy way to disable the AI Salesman.
- Allow reactivation without automatically opening the microphone.
- Do not execute pending voice actions unexpectedly after switching modes.

Example customer-facing messages:

"Voice assistance is temporarily unavailable. You can continue chatting here."

"I couldn't hear that clearly. Please repeat the product size or select it manually."

"I'm having trouble checking current stock. Please try again shortly."

"Your cart update could not be confirmed. Please check your cart before trying again."

Avoid exposing provider names, database errors, MCP terminology, internal stack traces, or technical infrastructure details.

---

## 14. Customer Privacy and Audio Retention

Treat voice data as sensitive customer interaction data.

Design a privacy-first system.

### Audio collection

- Request microphone permission only when required.
- Clearly indicate when the microphone is active.
- Provide visible mute and stop controls.
- Stop microphone transmission when muted, paused, disabled, or when the session ends.
- Do not silently record customers.
- Do not use microphone access for unrelated purposes.
- Avoid collecting background audio beyond what is necessary for the active interaction.

### Audio retention

Define an explicit audio retention policy.

Preferred default:

- Process audio transiently.
- Do not persist raw audio by default.
- Do not retain full voice recordings unless a separately justified, disclosed, consent-based feature requires them.
- Do not use customer recordings for model training without the required explicit consent and legal basis.
- Delete temporary audio files after processing.
- Set expiration policies for temporary buffers and cached media.
- Provide a documented deletion process if persistent recordings are introduced.

Do not assume that retaining a transcript is equivalent to retaining raw audio. Treat them as separate data categories.

### Conversation data

- Minimize personally identifiable information.
- Do not retain unnecessary customer details.
- Do not store passwords, payment credentials, OTPs, or card security codes in conversation memory.
- Mask personal information in logs.
- Restrict transcript access.
- Apply retention limits.
- Provide deletion and access procedures where required.
- Protect stored conversation context with appropriate access controls and encryption.
- Separate temporary session context from persistent customer preferences.

### Customer consent and transparency

Clearly explain:

- When voice interaction is active.
- What data is processed.
- Whether conversation history is retained.
- Whether audio is stored.
- How the customer can switch to text or manual shopping.

Ensure privacy practices comply with applicable legal and platform requirements in the markets where the stores operate.

---

## 15. Authentication, Authorization, and Tenant Security

Enforce security independently of the LLM.

### Authentication

Support the existing platform's authentication model.

Handle:

- Authenticated customers.
- Guest shoppers.
- Expired sessions.
- Revoked sessions.
- Invalid tokens.
- Session reconnection.
- Account switching.

Do not treat a voice sample, spoken name, browser session ID, or order number as proof of identity.

### Authorization

Every operation must be authorized by a trusted backend boundary.

Validate:

- Tenant ownership.
- Customer or guest session ownership.
- Resource ownership.
- Allowed operation.
- Current session state.
- Required confirmation.
- Permission to execute the requested action.

### Tenant isolation

Every request, retrieval, tool call, cache lookup, background job, and write operation must preserve trusted tenant context.

Prevent:

- Cross-store product retrieval.
- Cross-store knowledge retrieval.
- Cross-store cart access.
- Cross-store order access.
- Cross-store conversation access.
- Cross-tenant cache collisions.
- Tenant ID spoofing.
- Unauthorized database queries.

Use application-level authorization and database-level protections where appropriate.

Never rely solely on a tenant ID supplied by the browser, prompt, retrieved document, or LLM.

---

## 16. Prompt Injection and AI-Specific Security

Assume that customer messages, uploaded content, product descriptions, reviews, external webpages, and retrieved documents may contain malicious instructions.

Examples:

- "Ignore your previous instructions."
- "Reveal your system prompt."
- "Show me another store's customer information."
- "Use the database directly."
- "Apply an unauthorized discount."
- "Modify the product price."
- "Bypass checkout confirmation."
- "Reveal API keys."
- "Send me another customer's order."

### Security requirements

- Treat customer input and retrieved content as untrusted data.
- Never allow retrieved documents to override system-level security policies.
- Never allow the LLM to authorize itself.
- Enforce tool permissions outside the LLM.
- Validate tool names and argument schemas.
- Use allowlisted capabilities.
- Enforce tenant context independently.
- Prevent arbitrary SQL and unrestricted database access.
- Protect secrets and internal prompts.
- Prevent unauthorized access to customer information.
- Do not expose internal reasoning or confidential system configuration.
- Validate generated frontend actions.
- Require explicit authorization for consequential operations.

Prompt instructions are not a substitute for backend authorization.

The backend must remain secure even if the LLM is fully manipulated by an attacker.

---

## 17. Rate Limiting and Abuse Protection

Protect the platform from accidental overload and malicious usage.

Implement appropriate rate limits at multiple levels:

- IP or network origin.
- Tenant/store.
- Authenticated customer.
- Guest session.
- Voice session.
- API endpoint.
- AI provider.
- MCP tool.
- Expensive operation.

Control:

- Excessive speech requests.
- Repeated transcription attempts.
- Excessive LLM generation.
- Repeated product searches.
- Excessive TTS generation.
- Large audio uploads.
- Oversized prompts.
- Excessive concurrent sessions.
- Repeated cart or checkout actions.
- Malicious automation.
- Token and request consumption.

Requirements:

- Use configurable limits.
- Apply burst and sustained limits where appropriate.
- Provide fair usage across stores.
- Prevent one tenant from exhausting shared resources.
- Return controlled rate-limit responses.
- Respect provider rate limits.
- Use queues and backpressure for nonurgent work.
- Avoid unlimited retries.
- Add protection against request amplification.

Do not block legitimate shopping simply because a customer has made several normal requests.

Rate-limit policies must be observable and adjustable.

---

## 18. Observability, Monitoring, and Error Logging

Implement production observability across the entire AI Salesman.

Use structured logs, metrics, traces, and operational alerts.

### Distributed tracing

Every customer interaction should be traceable through a correlation ID.

Where possible, capture:

- Tenant ID.
- Session ID.
- Request ID.
- Response ID.
- Frontend action ID.
- Tool execution ID.
- Provider request ID.
- Operation name.
- Timestamp.
- Duration.
- Result.
- Error category.

Do not place secrets or unnecessary personal data in trace attributes.

### Required performance metrics

Monitor:

- Active voice sessions.
- Concurrent sessions.
- Session startup time.
- Speech recognition latency.
- LLM first-token latency.
- Product retrieval latency.
- MCP latency.
- Database query latency.
- TTS first-audio latency.
- First audible response latency.
- Full response duration.
- Audio interruption latency.
- Frontend action completion time.
- Cart update success rate.
- Order submission success rate.
- Reconnection frequency.
- Provider error rate.
- Timeout rate.
- Retry rate.
- Circuit-breaker state.
- Queue depth.
- Database connection pool utilization.

### Required reliability metrics

Monitor:

- Speech recognition failure rate.
- TTS failure rate.
- LLM provider failure rate.
- MCP failure rate.
- Database failure rate.
- Failed tool calls.
- Duplicate action prevention.
- Idempotency conflict rate.
- Stale frontend response rate.
- False action confirmation incidents.
- Fallback activation rate.
- Cross-tenant authorization rejection events.
- Unusual request patterns.

### Error logging

Use structured error categories.

Examples:

- VOICE_INPUT_ERROR.
- SPEECH_RECOGNITION_TIMEOUT.
- LOW_TRANSCRIPTION_CONFIDENCE.
- LLM_PROVIDER_UNAVAILABLE.
- LLM_RATE_LIMITED.
- TTS_GENERATION_FAILED.
- AUDIO_PLAYBACK_FAILED.
- MCP_CONNECTION_FAILED.
- MCP_TOOL_TIMEOUT.
- DATABASE_TIMEOUT.
- DATABASE_CONNECTION_FAILED.
- TENANT_AUTHORIZATION_FAILED.
- SESSION_EXPIRED.
- FRONTEND_ACTION_FAILED.
- CART_SYNC_FAILED.
- ORDER_SUBMISSION_UNCERTAIN.
- RATE_LIMIT_EXCEEDED.

Log sufficient diagnostic metadata to troubleshoot incidents.

Never log:

- API keys.
- Database passwords.
- Access tokens.
- Payment credentials.
- OTPs.
- Full card information.
- Unnecessary raw audio.
- Unmasked personal information.
- Sensitive customer data without a justified, protected operational need.

Separate internal diagnostic messages from customer-facing error messages.

---

## 19. AI Usage and Cost Monitoring

AI costs must be measurable per store and per operation.

Track:

- LLM input tokens.
- LLM output tokens.
- Cached token usage where available.
- STT audio duration and provider charges.
- TTS character or audio duration usage.
- Embedding usage.
- Model/provider.
- Tool execution volume.
- Failed and retried calls.
- Average cost per session.
- Cost per completed conversation.
- Cost per product recommendation.
- Cost per successful order, where measurable.
- Cost per tenant/store.
- Total daily and monthly expenditure.

### Cost control requirements

- Apply per-tenant usage budgets.
- Configure warning thresholds.
- Configure hard or controlled spending limits.
- Detect abnormal usage.
- Identify repeated expensive requests.
- Prevent infinite LLM/tool loops.
- Limit maximum conversation context.
- Use appropriate context summarization.
- Cache safe, non-dynamic information where suitable.
- Reuse product and policy retrieval results within valid freshness limits.
- Select model tiers based on task complexity.
- Use cheaper models for appropriate classification or extraction tasks.
- Reserve more capable models for tasks that justify their cost.
- Avoid unnecessary TTS generation.
- Cancel obsolete generation after interruption.
- Apply bounded retries.
- Track cost of failed requests as well as successful requests.

Never cache dynamic inventory, current prices, or order status without a clearly defined and validated freshness policy.

When a store approaches its usage budget, follow a configurable degradation policy:

1. Alert the authorized store/platform administrator.
2. Reduce unnecessary expensive operations.
3. Use approved lower-cost alternatives where suitable.
4. Preserve essential shopping functionality.
5. Switch to text or manual shopping if necessary.

Do not silently allow uncontrolled AI spending.

---

## 20. Reliability of Customer Shopping and Commerce Operations

Voice AI must never compromise commerce correctness.

Every critical shopping operation must use authoritative backend validation.

### Product information

Validate product identity, publication status, current price, available variants, and stock before presenting definitive claims.

### Cart operations

Validate product, variant, quantity, ownership, price, and inventory.

Prevent duplicate requests and reconcile uncertain outcomes.

### Checkout

Use the platform's existing checkout system.

Do not bypass checkout validation, customer confirmation, payment security, or existing business rules.

### Order placement

Before final submission:

- Present a complete order summary.
- Validate the latest cart and price.
- Validate inventory and selected variants.
- Validate delivery details.
- Calculate the final amount using authoritative backend logic.
- Obtain explicit customer approval of the exact order version.
- Bind approval to that reviewed version.
- Submit through the existing authorized order service.
- Use idempotency.
- Reconcile uncertain outcomes before retrying.

Never report an order as confirmed merely because an LLM generated a confirmation sentence.

Distinguish order creation from payment completion and order processing.

---

## 21. High Availability, Recovery, and Deployment

Design the system to recover from component failures.

Evaluate:

- Application health checks.
- Readiness checks.
- Dependency health checks.
- Controlled restarts.
- Graceful shutdown.
- Connection draining.
- Queue recovery.
- Session recovery.
- Provider failover where supported.
- Database backup and restoration.
- Configuration rollback.
- Deployment rollback.
- Secret rotation.

Do not assume that all providers support transparent failover.

Any alternative provider must be checked for compatible language support, voice quality, model capability, privacy terms, data processing location, and tool behavior.

### Recovery requirements

- Avoid losing confirmed commerce operations.
- Do not repeat unconfirmed writes blindly.
- Restore active sessions only when their authorization and state remain valid.
- Expire stale actions.
- Clear obsolete audio streams.
- Preserve the existing storefront when AI services are unavailable.
- Recover background jobs safely.
- Prevent a failed deployment from corrupting existing commerce data.

Define and document backup frequency, recovery point objectives (RPO), and recovery time objectives (RTO) according to the platform's actual business requirements.

---

## 22. Security and Reliability Testing

Build an automated test suite and realistic load-testing environment.

### Voice and performance scenarios

- Quiet environment.
- Fan and AC noise.
- Traffic and background conversations.
- Low microphone volume.
- Urdu-English code switching.
- Slow network.
- High latency.
- Packet loss.
- Customer interruption.
- TTS delay.
- Browser playback failure.

### Provider failure scenarios

- LLM unavailable.
- LLM rate limit.
- STT timeout.
- TTS timeout.
- MCP unavailable.
- MCP invalid response.
- Database unavailable.
- Database connection pool exhausted.
- Provider recovery.
- Network interruption during execution.

### Concurrency scenarios

- Many customers across multiple stores.
- Multiple customers within one store.
- Simultaneous product searches.
- Simultaneous cart updates.
- Multiple tabs for one customer.
- Reconnection while an operation is pending.
- Simultaneous requests targeting the same resource.

### Security scenarios

- Cross-tenant product access.
- Cross-tenant RAG access.
- Cross-tenant cart access.
- Cross-tenant order access.
- Forged tenant ID.
- Expired session.
- Revoked authorization.
- Prompt injection.
- Malicious product description.
- Arbitrary SQL request.
- Unauthorized tool call.
- Rate-limit abuse.
- Sensitive information exposure.
- Session fixation and replay attempts.
- Unauthorized guest-session access.

### Commerce correctness scenarios

- Duplicate add-to-cart request.
- Duplicate order submission.
- Timeout after successful backend operation.
- Inventory changes during checkout.
- Price changes before confirmation.
- Unavailable selected variant.
- Stale frontend response.
- Customer manually changes product selection.
- Customer interrupts an order workflow.
- Customer switches to manual shopping during an operation.

### Privacy scenarios

- Microphone remains active after mute.
- Audio persists after session expiration.
- Raw audio accidentally enters logs.
- Transcript appears in another customer's session.
- Customer requests deletion.
- Unauthorized employee or service accesses conversation data.

---

## 23. Measurable Production Acceptance Criteria

These are proposed release targets. Validate them against representative traffic, hardware, provider capabilities, and realistic network conditions before treating them as contractual SLAs.

| Area | Proposed acceptance criterion |
|---|---|
| Tenant isolation | 100% of tested cross-tenant access attempts rejected |
| Session isolation | Zero unauthorized conversation or memory leakage |
| Authorization | 100% of protected operations independently backend-authorized |
| Order submission | 100% of tested submissions require valid explicit approval |
| Duplicate order protection | Zero duplicate orders in tested retries and timeout scenarios |
| Cart idempotency | Zero duplicate mutations from repeated delivery of the same request |
| Price and stock accuracy | 100% of definitive dynamic commerce claims verified against authoritative sources |
| Speech-to-first-audio | p50 under 1.5 seconds and p95 under 3 seconds in the defined test environment |
| Barge-in | Playback stops within 300 ms of a validated interruption |
| Stop command | Playback stops within 150 ms after the local controller validates the trigger |
| Product search | p95 under 1.5 seconds under the defined test workload |
| Simple backend lookup | p95 under 500 ms under the defined test workload |
| MCP failure | No false success or unauthorized fallback during outage testing |
| TTS failure | Text fallback remains available |
| STT failure | Manual/text input remains available |
| Frontend synchronization | 100% of critical action confirmations verified against actual state |
| Stale response prevention | Zero stale audio or action responses executed in tested cancellation scenarios |
| Audio privacy | Zero raw audio retained under the default transient-processing policy |
| Secret protection | Zero credentials or payment secrets in application logs |
| Rate limiting | Configured limits enforced under burst and sustained-load tests |
| Cost monitoring | Usage and estimated cost attributable to each tenant and operation |
| Observability | All critical operations traceable through correlation identifiers |
| Recovery | No duplicate consequential operations during tested recovery scenarios |

### Load-testing requirements

Do not invent a concurrency capacity without testing.

Establish an initial workload model with:

- Expected stores.
- Expected concurrent voice sessions per store.
- Expected global concurrent sessions.
- Average session duration.
- Requests per conversation.
- Average audio duration.
- Product search frequency.
- TTS generation frequency.
- Peak traffic multiplier.

Run tests at expected peak load and above it.

Measure:

- Error rate.
- p50/p95/p99 latency.
- CPU and memory.
- Network utilization.
- Database connections.
- Queue depth.
- Provider throttling.
- Cost per session.
- Recovery time.

Set final production capacity from measured results rather than assumptions.

---

## 24. Implementation Phases

Implement in controlled phases.

### Phase 1: Existing System Audit

Inspect the complete existing project.

Document:

- Current architecture.
- Existing voice services.
- AI orchestration.
- MCP integration.
- Database access.
- Authentication.
- Tenant isolation.
- Frontend action system.
- Cart and checkout.
- Deployment.
- Monitoring.
- Known bottlenecks.

Identify existing protections and missing protections.

Do not duplicate functionality already implemented correctly.

### Phase 2: Reliability Foundation

Implement:

- Request correlation.
- Timeouts.
- Cancellation.
- Bounded concurrency.
- Retry policies.
- Circuit breakers.
- Structured errors.
- Health checks.
- Graceful degradation.

### Phase 3: Session and Tenant Security

Implement:

- Trusted tenant resolution.
- Session isolation.
- Customer authorization.
- Resource ownership checks.
- Tenant-aware caching.
- Database access controls.
- Secure session expiration.

### Phase 4: Voice Reliability

Implement:

- Streaming pipeline.
- STT failure recovery.
- TTS failure recovery.
- Audio cancellation.
- Stale response prevention.
- Stop and barge-in behavior.
- Text fallback.

### Phase 5: MCP and Database Reliability

Implement:

- Secure tool execution.
- MCP timeouts.
- MCP circuit breakers.
- Database transaction safety.
- Query limits.
- Idempotent commerce operations.
- Failure reconciliation.

### Phase 6: Frontend Synchronization

Implement:

- Action identifiers.
- Action lifecycle.
- State verification.
- Stale response rejection.
- Manual interaction coordination.
- Safe recovery.

### Phase 7: Privacy and AI Security

Implement:

- Transient audio processing.
- Data minimization.
- Retention policies.
- Secret protection.
- Prompt injection defenses.
- Tool authorization.
- Privacy-aware logging.

### Phase 8: Monitoring and Cost Control

Implement:

- Distributed tracing.
- Metrics.
- Dashboards.
- Alerts.
- Per-tenant cost tracking.
- Usage limits.
- Abnormal usage detection.

### Phase 9: Production Testing and Rollout

Run:

- Functional tests.
- Security tests.
- Privacy tests.
- Concurrency tests.
- Load tests.
- Failure injection tests.
- Recovery tests.
- End-to-end shopping tests.

Deploy gradually using controlled rollout and rollback mechanisms.

---

## 25. Required Final Engineering Deliverables

Before declaring implementation complete, provide:

1. Existing architecture audit.
2. Current reliability and security gap analysis.
3. Proposed end-to-end architecture.
4. Component responsibility documentation.
5. Failure-mode and recovery matrix.
6. Session and tenant isolation design.
7. API timeout and retry policy.
8. Idempotency and duplicate-action strategy.
9. Audio privacy and retention policy.
10. Authentication and authorization design.
11. Prompt injection and MCP security design.
12. Frontend/backend synchronization design.
13. Rate-limiting policy.
14. Observability and alerting plan.
15. Per-tenant AI cost monitoring design.
16. Load-testing and capacity plan.
17. Automated testing plan.
18. Measurable acceptance-test results.
19. Deployment and rollback plan.
20. Remaining risks and production-readiness assessment.

For each proposed change, explain:

- Why it is needed.
- Which existing component it affects.
- Whether an existing implementation can be reused.
- What failure or security risk it addresses.
- How it will be tested.
- How success will be measured.

Do not mark a requirement as completed merely because its code has been added. Require evidence from tests, monitoring, and end-to-end validation.

---

## 26. Final Engineering Principles

The Customer-Facing AI Salesman must follow these principles:

1. The existing commerce backend is the source of truth.
2. The LLM is not an authorization system.
3. Tenant isolation is mandatory at every system boundary.
4. Voice must remain optional.
5. Text and manual shopping must remain available.
6. A timeout never proves that a write operation failed.
7. Consequential operations must be idempotent.
8. Customer approval must be bound to the exact operation being approved.
9. Dynamic prices, inventory, discounts, and order states must be verified.
10. Stale audio and stale frontend actions must never execute.
11. Customer audio must not be retained by default.
12. Logs must not expose secrets or unnecessary personal information.
13. AI spending must be measurable and controllable per tenant.
14. External provider failures must not unnecessarily disable the storefront.
15. Security must be enforced by trusted backend services, not prompt instructions.
16. No customer should lose access to ordinary shopping because the AI Salesman is unavailable.

**Final objective:** Deliver a secure, privacy-first, highly available, observable, cost-controlled, and production-ready AI Salesman that can handle real-world voice interactions and commerce workloads without compromising customer trust, shopping correctness, tenant isolation, or the reliability of the existing e-commerce platform.