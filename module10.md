# IMPLEMENTATION PROMPT: Animated AI Salesman Integration into the Existing Multi-Tenant E-Commerce Frontend

## 1. Role and Objective

Act as a Senior UI/UX Designer, Frontend Animation Architect, Creative Interaction Designer, and Real-Time AI Voice Interface Engineer.

We are developing a Shopify-like multi-tenant e-commerce platform where every individual store has its own Customer-Facing AI Voice Salesman.

Our objective is to integrate a beautiful, animated virtual AI Salesman character into the existing e-commerce frontend.

The experience must begin with an immersive, full-screen black welcome interface featuring one animated virtual character.

The character should naturally greet the customer, introduce itself as the store's AI Salesman, and politely ask the customer for their name.

After the introduction, the character must smoothly transition to the left side of the screen while the existing shopping website is revealed on the right.

The customer should then be able to:
- Talk naturally with the AI Salesman.
- Receive spoken shopping assistance.
- Watch the character animate according to the AI's current state.
- Browse the existing website while interacting with the character.
- Control microphone access.
- Mute or stop the agent.
- Temporarily disable or reactivate the AI Salesman.
- Switch to manual shopping mode at any time.

**Critical objective:** Add a premium, animated AI Salesman experience without redesigning, replacing, or breaking any existing e-commerce pages, components, layouts, styling, colors, or working functionality.

---

## 2. Existing Frontend Preservation

Before implementation, inspect the actual frontend codebase.

Audit:
- Existing frontend framework and architecture.
- Current homepage and storefront layout.
- Navigation bar and header.
- Product listing pages.
- Product detail pages.
- Category pages.
- Cart and checkout.
- Existing responsive layouts.
- Current global styling and design tokens.
- Existing state management.
- Routing architecture.
- Existing AI Salesman integration.
- Existing voice interaction services.
- Available character assets, illustrations, animations, or 3D models.

### Mandatory preservation rules

1. Preserve the existing website design.
2. Do not replace existing pages.
3. Do not redesign the homepage.
4. Do not change existing color schemes.
5. Do not replace existing navigation.
6. Do not modify existing product cards or product detail layouts unnecessarily.
7. Do not change existing checkout or cart functionality.
8. Do not introduce a second shopping interface.
9. Do not duplicate existing components.
10. Do not introduce unnecessary frontend libraries or animation frameworks.
11. Reuse existing frontend architecture and design patterns wherever possible.
12. Introduce only the UI components and layout behavior required for the AI Salesman.

The AI Salesman should function as an additional intelligent interface layered onto the existing storefront.

---

## 3. Overall User Experience

Design the experience in two primary visual modes.

### Mode A: Full-Screen Welcome Experience

<Conceptual visual direction>

A completely black, immersive full-screen background.

One beautiful animated virtual AI Salesman character appears prominently in the center.

The character is the main visual focus.

The interface should feel:
- Premium.
- Modern.
- Cinematic.
- Minimal.
- Friendly.
- Intelligent.
- Professional.
- Human-like without pretending to be a real human.

The screen should avoid unnecessary buttons, cards, product content, navigation elements, or distracting decorations.

Only display the animated character and the essential welcome conversation.

### Mode B: Integrated Shopping Experience

After the customer completes the introduction or skips it:

- The character smoothly moves toward the left side.
- The existing storefront becomes visible.
- The existing website maintains its original appearance.
- The AI Salesman remains available as a persistent assistant.
- The character occupies a compact, carefully designed area.
- The customer can continue normal shopping while interacting with the AI.

The transition must feel like the character is becoming part of the shopping experience rather than opening a separate application.

---

## 4. Welcome Screen Design

### Initial screen

When the welcome experience starts:

- Use a full-viewport black background.
- Display one central animated virtual character.
- Keep the composition clean and uncluttered.
- Use subtle lighting and shadows only where they improve character visibility.
- Use smooth animation rather than excessive glow or distracting effects.
- Maintain good visual quality across desktop and mobile.

The character should be large enough to establish a strong visual connection with the customer.

The welcome interface should not reveal the full shopping website prematurely.

### Character appearance

Use the approved character design or existing character asset if one is available.

Preserve its:
- Face.
- Clothing.
- Body proportions.
- Hair and facial appearance.
- Colors.
- Overall identity.

Do not randomly generate different character appearances between animation states.

If no approved character asset exists, define a reusable character asset specification and keep the character appearance consistent across all states.

The system should support the available animation format, whether that is a 2D animated character, a 3D character, or another existing approved visual asset.

Do not require an unnecessarily expensive real-time 3D rendering system if the existing project can deliver the intended experience with a simpler approach.

---

## 5. Natural Voice Welcome Conversation

The character should begin with a natural spoken greeting.

The greeting should be generated using the active store's identity and the AI Salesman's configured voice.

Example:

AI Salesman:

"Hello! Welcome to [Store Name]. I'm your AI shopping assistant. I'm here to help you discover products, explore collections, compare options, and make shopping easier."

After introducing itself:

"Before we begin, what should I call you?"

The character should appear friendly, attentive, and welcoming while speaking.

### Conversation requirements

- Use the store's actual name.
- Use the configured AI Salesman identity.
- Speak naturally.
- Avoid excessively long introductions.
- Ask for the customer's name politely.
- Wait for the customer's response.
- Do not force the customer to provide a name.
- Allow the customer to skip the introduction.
- Allow the customer to continue without sharing a name.
- Do not treat a spoken name as account authentication.

### Name handling

If the customer responds:

"My name is Ahmed."

The agent may say:

"Nice to meet you, Ahmed! I'm here whenever you need help."

If the customer says:

"Just call me Ali."

Use Ali as the customer's preferred conversational name for the session.

If the customer refuses:

"That's completely fine. Let's start shopping!"

If the name is unclear:

"Sorry, I didn't catch that. What should I call you?"

Ask only when necessary.

Never infer gender, preferred voice, or identity from the customer's name.

Do not infer gender from voice characteristics either.

---

## 6. Voice Preference and Voice Selection

Provide a respectful voice preference experience.

The customer should not be assigned a voice based on their name, presumed gender, or appearance.

### Initial voice behavior

Use the store's configured default AI Salesman voice when no customer preference is available.

The default voice must be:
- Clear.
- Natural.
- Friendly.
- Professional.
- Comfortable for longer conversations.
- Appropriate for the supported languages.

### Customer voice preference

Allow the customer to choose a preferred available voice.

Depending on the configured voice provider, choices may include:
- Voice A.
- Voice B.
- Voice C.
- Other supported voice options.

Do not label a voice as male or female unless the provider explicitly defines and exposes that classification and the customer chooses to use it.

A better approach is to offer neutral labels such as:
- Voice 1.
- Voice 2.
- Voice 3.

Allow the customer to preview an available voice before selecting it.

### Voice selection behavior

- Keep voice selection optional.
- Use the configured default if the customer makes no selection.
- Allow changes later through agent settings.
- Synchronize the selected voice with the existing TTS system.
- Handle unavailable voice providers gracefully.
- Preserve the selected preference according to existing session and privacy rules.
- Never interrupt an active sentence unexpectedly when switching voices.

### Language behavior

Support the languages already configured in the platform.

For the initial Pakistan-focused experience, consider:
- English.
- Urdu.
- Urdu-English code-switching.

The customer should be able to switch language naturally during conversation.

The character's spoken language and voice must remain synchronized.

---

## 7. Character Animation System

Create a reusable character animation controller.

The character must have clearly defined animation states.

### A. Greeting Animation

When the experience begins:
- Character appears smoothly.
- Performs a natural greeting gesture.
- Makes an appropriate friendly facial expression.
- Uses subtle head and body movements.
- Transitions into the speaking animation when audio begins.

Avoid exaggerated or robotic movements.

### B. Idle Animation

When the AI is not speaking or listening:
- Subtle breathing.
- Natural blinking.
- Small head movements.
- Relaxed posture.
- Occasional natural facial expressions.

Idle animation should make the character feel alive without distracting from shopping.

Avoid continuous large movements.

### C. Listening Animation

When the microphone is active and the system is listening:
- Character adopts an attentive posture.
- Eyes or head direction indicate attention.
- Use a subtle listening indicator.
- Animate only as much as needed to communicate active listening.

Do not show the listening animation when microphone access is unavailable, denied, muted, or disabled.

### D. Thinking Animation

When the customer finishes speaking and the AI is processing:
- Character shows a subtle thoughtful expression.
- Use a natural head or eye movement.
- Optionally display a small processing indicator.
- Avoid excessive loading animations.

Thinking must be visually distinguishable from listening and speaking.

### E. Speaking Animation

When TTS audio is playing:
- Character performs synchronized mouth movement.
- Facial expressions should match the conversational tone where supported.
- Use natural head and body movements.
- Avoid random lip movement unrelated to audio.

Where the animation technology supports it, use audio-driven lip synchronization.

Otherwise, use carefully designed speaking animation cycles synchronized with audio playback.

The character must stop speaking animation when the actual audio playback ends or is cancelled.

### F. Transition Animation

During the transition from welcome mode to shopping mode:
- Character smoothly moves from the center toward the left.
- Character scales down appropriately.
- The welcome conversation area fades or transitions away.
- The existing storefront becomes visible.
- The compact AI Salesman interface appears.
- The character enters its idle state when the transition completes.

Avoid abrupt jumps, flashing, or unnecessary page reloads.

### G. Error and Recovery Animation

If microphone access or voice services fail:
- Character returns to a calm idle state.
- Show a clear but minimal explanation.
- Provide a retry or manual interaction option.
- Do not display misleading listening or speaking animations.

---

## 8. Welcome-to-Storefront Transition

This is the most important UI transition.

### Initial state

- Black full-screen background.
- Character centered.
- Welcome conversation visible.
- Existing storefront visually hidden behind the welcome experience without destroying or unnecessarily reloading its state.

### Transition trigger

The transition should happen when:
- The customer finishes the introduction and name interaction.
- The customer skips the introduction.
- The customer explicitly chooses to start shopping.

Do not require a customer to provide a name before allowing shopping.

### Transition sequence

1. Finish or gracefully stop the current welcome speech.
2. Preserve valid conversation and voice preferences.
3. Begin moving the character toward the left side.
4. Reduce the character's size smoothly.
5. Transition the welcome content away.
6. Reveal the existing storefront.
7. Introduce the compact AI Salesman interface.
8. Synchronize the AI Salesman's state with the shopping frontend.
9. Activate the appropriate idle or listening state.

### Desktop layout

Use a two-area experience:

Left area:
- AI Salesman character.
- Compact conversation interface.
- Voice status.
- Essential controls.

Right area:
- Existing shopping website.

The existing website must retain its established design.

The AI Salesman must not cover important shopping controls or make product browsing difficult.

Use an adaptive layout rather than hard-coding widths that break existing pages.

### Mobile layout

On mobile:
- Do not permanently reserve a large left sidebar.
- Use a compact assistant panel, floating assistant launcher, or expandable overlay.
- Preserve existing storefront width and scrolling.
- Allow the customer to expand the AI Salesman when needed.
- Allow the customer to collapse it to continue manual shopping.
- Avoid blocking product cards, navigation, cart buttons, or checkout controls.

The mobile experience must feel natural rather than like a compressed desktop layout.

---

## 9. Persistent AI Salesman Interface

After the introduction, keep the AI Salesman accessible throughout shopping.

The interface should include:

- Animated character.
- Short conversation display.
- Voice activity indicator.
- Microphone control.
- Mute control.
- Stop-speaking control.
- Agent enable/disable control.
- Manual shopping mode control.
- Optional voice settings.
- Optional expand/collapse control.

Do not display every control permanently if doing so creates visual clutter.

Use an appropriate compact design that follows the existing storefront's styling.

### Character positioning

On desktop:
- Keep the assistant on the left side.
- Ensure the character remains visually recognizable.
- Allow the storefront to retain sufficient width.
- Prevent overlap with existing website navigation and controls.

On mobile:
- Use a compact or expandable presentation.
- Make controls easy to access.
- Keep the character and essential status visible when expanded.

---

## 10. Agent Control System

Provide clear customer control over the AI Salesman.

These controls must have distinct meanings.

### A. Microphone Permission

When the customer activates voice interaction:

1. Check the current microphone permission state.
2. Request browser/device microphone permission when required.
3. Explain why microphone access is needed.
4. Begin listening only after permission is granted and the customer has activated voice interaction.
5. Clearly indicate when the microphone is active.

Permission states:
- NOT_REQUESTED.
- REQUESTING.
- GRANTED.
- DENIED.
- UNAVAILABLE.
- REVOKED.

If permission is denied:
- Do not repeatedly prompt the customer.
- Explain how they can enable microphone access through browser/device settings.
- Keep text interaction available where supported.
- Preserve manual shopping functionality.

Never pretend to listen when microphone access is unavailable.

### B. Mute Microphone

Mute means:
- Stop sending microphone audio to the AI.
- Stop speech recognition input.
- Preserve the current shopping session where appropriate.
- Keep the website usable.
- Clearly display the muted state.

The AI must not continue listening in the background after mute.

### C. Stop Speaking

Provide an immediate stop control.

When activated:
- Stop current TTS playback.
- Cancel or invalidate pending speech playback.
- Clear queued audio.
- Stop speaking animation.
- Prevent stale audio from restarting.
- Preserve the shopping context.

This action must not automatically end the entire AI Salesman session.

### D. Pause Interaction

Pause means:
- Suspend active voice interaction.
- Stop listening.
- Stop or cancel current speech when appropriate.
- Preserve valid session context.
- Do not automatically resume because of background speech.

Require explicit customer action to resume.

### E. Disable AI Salesman

Provide a clear control for temporarily disabling the AI Salesman.

When disabled:
- Stop microphone capture.
- Stop speech recognition.
- Stop TTS playback.
- Cancel active AI voice interactions.
- Cancel or safely resolve pending conversational actions.
- Hide or collapse the assistant interface as appropriate.
- Preserve the existing shopping website.
- Keep normal manual shopping fully functional.

Do not confuse agent disable with account logout or store session termination.

### F. Reactivate AI Salesman

When the customer reactivates the assistant:
- Restore the assistant interface.
- Reconnect required voice services.
- Check microphone permission again.
- Restore valid session context where appropriate.
- Require microphone activation according to the existing consent model.
- Return to the idle state until the customer starts interaction.

Do not automatically begin listening simply because the agent has been reactivated.

### G. Manual Shopping Mode

Allow customers to shop without interacting with the AI Salesman.

In manual mode:
- Hide or minimize the character.
- Stop voice interaction.
- Preserve all existing website functionality.
- Do not automatically interrupt the customer with greetings or sales messages.
- Provide an obvious way to reactivate the AI Salesman.

Manual shopping mode must never disable the storefront.

---

## 11. State Management and Animation Synchronization

Implement a centralized AI Salesman UI state controller.

Recommended logical UI states:

- WELCOME.
- GREETING.
- INTRODUCING.
- ASKING_CUSTOMER_NAME.
- WAITING_FOR_NAME.
- VOICE_PREFERENCE.
- TRANSITIONING_TO_STORE.
- IDLE.
- LISTENING.
- THINKING.
- SPEAKING.
- MUTED.
- PAUSED.
- DISABLED.
- MANUAL_MODE.
- MICROPHONE_PERMISSION_DENIED.
- CONNECTION_ERROR.
- RECOVERING.

Define valid transitions between states.

Examples:

WELCOME → GREETING  
GREETING → INTRODUCING  
INTRODUCING → ASKING_CUSTOMER_NAME  
ASKING_CUSTOMER_NAME → WAITING_FOR_NAME  
WAITING_FOR_NAME → VOICE_PREFERENCE or TRANSITIONING_TO_STORE  
VOICE_PREFERENCE → TRANSITIONING_TO_STORE  
TRANSITIONING_TO_STORE → IDLE  
IDLE → LISTENING  
LISTENING → THINKING  
THINKING → SPEAKING  
SPEAKING → IDLE  
LISTENING → MUTED  
ANY_ACTIVE_STATE → PAUSED  
ANY_ACTIVE_STATE → DISABLED  
DISABLED → IDLE  
IDLE → MANUAL_MODE

These are logical states; implementation must account for valid interruption, cancellation, and recovery transitions.

### Synchronization rules

The character animation must reflect actual system behavior.

- Listening animation only when microphone input is genuinely active.
- Thinking animation only while processing.
- Speaking animation only during actual audio playback.
- Idle animation when no active voice operation is running.
- Muted animation or indicator when the microphone is disabled.
- Disabled mode must not show active listening or speaking.
- Stop must immediately terminate the speaking state.

Do not let frontend animation state be driven solely by an LLM-generated status message.

Use actual voice session and audio playback events.

---

## 12. Character and Voice Synchronization

Connect the animation controller to the existing voice architecture.

Events may include:
- Microphone activated.
- Microphone muted.
- Speech detected.
- Customer finished speaking.
- AI processing started.
- First audio chunk received.
- Audio playback started.
- Audio playback progress.
- Audio playback interrupted.
- Audio playback completed.
- Voice session disconnected.
- Voice session restored.

Use these events to drive the character state.

### Lip synchronization

If supported by the selected character technology:
- Synchronize mouth movement with actual TTS audio.
- Avoid mouth movement during silence.
- Stop movement immediately when playback is interrupted.
- Maintain correct synchronization for streamed audio.

If accurate phoneme-level synchronization is not supported, use natural speaking animation without claiming precise lip sync.

### Audio interruption

When a customer interrupts:
- Stop or cancel the AI's current speech.
- Transition the character from speaking to listening.
- Process the customer's new input.
- Prevent old audio from restarting.
- Preserve valid conversation context.

---

## 13. Responsive Design

Design and test the experience across:

- Large desktop screens.
- Standard desktop screens.
- Laptops.
- Tablets.
- Mobile phones.
- Portrait and landscape orientations.

### Desktop

- Full-screen welcome experience.
- Centered character.
- Smooth transition to left-side assistant.
- Existing storefront revealed on the right.
- Compact persistent controls.

### Tablet

- Adapt assistant width.
- Avoid product content obstruction.
- Allow the character area to collapse.
- Preserve touch interaction.

### Mobile

- Full-screen welcome character.
- Compact greeting text.
- Large accessible microphone control.
- Expandable or floating assistant panel after introduction.
- Existing storefront remains the primary shopping area.
- Character must not cover essential buttons.
- Support manual browsing without the assistant panel.

Use responsive layout rules rather than device-specific hard-coded positioning.

---

## 14. Loading, Network and Failure States

Handle the following situations:

1. Character asset loading is delayed.
2. Animation asset fails.
3. Voice provider is unavailable.
4. TTS connection fails.
5. Speech recognition fails.
6. Microphone permission is denied.
7. Microphone device is unavailable.
8. Customer revokes microphone permission.
9. Browser tab loses microphone access.
10. Network connection is interrupted.
11. Voice session expires.
12. Audio playback fails.
13. Customer interrupts the greeting.
14. Customer skips the introduction.
15. Customer does not provide a name.
16. Customer chooses not to use voice.
17. Customer changes voice preference.
18. Customer disables the AI Salesman during speech.
19. Customer reactivates the agent.
20. Character animation becomes unavailable.

Recovery requirements:
- Preserve the storefront.
- Keep manual shopping available.
- Display concise error feedback.
- Allow retry where appropriate.
- Stop misleading animation states.
- Avoid repeatedly requesting permissions.
- Prevent stale audio.
- Avoid unexpected automatic listening.
- Provide text-based interaction where supported.

If the character asset fails, show a clean fallback assistant interface instead of blocking the shopping website.

---

## 15. Accessibility and User Control

Implement:
- Keyboard-accessible controls.
- Screen-reader labels.
- Sufficient contrast.
- Accessible focus indicators.
- Reduced-motion support.
- Touch-friendly controls.
- Clear microphone status.
- Clear mute and disabled indicators.
- Text fallback for voice interactions.
- A visible way to skip or close the introduction.

Respect system reduced-motion preferences.

When reduced motion is enabled:
- Replace large character transitions with simpler fades or position changes.
- Reduce idle animation.
- Avoid excessive motion and flashing.

The character must never prevent a customer from accessing the storefront.

---

## 16. Performance and Resource Management

The animated character should not make the e-commerce website slow.

Requirements:
- Load essential storefront content independently of character assets.
- Lazy-load large animation assets when appropriate.
- Avoid unnecessary continuous rendering.
- Stop or reduce animation when the assistant is hidden or the tab is inactive.
- Release unused microphone and audio resources.
- Avoid memory leaks from animation loops and audio streams.
- Avoid unnecessary frontend rerenders.
- Keep voice and animation processing separate from core product browsing.
- Use an efficient asset format suitable for the chosen character technology.
- Provide appropriate fallback behavior for low-performance devices.

The storefront must remain responsive while the character is animated.

---

## 17. Multi-Tenant Character and Store Configuration

Each store must be able to use its own AI Salesman configuration where supported.

Potential store-specific configuration:

- Character asset.
- AI Salesman display name.
- Welcome greeting.
- Introduction message.
- Default voice.
- Supported voice choices.
- Supported languages.
- Animation configuration.
- Welcome screen enablement.
- Character positioning preferences.
- Assistant availability.

Requirements:
- Resolve the correct configuration from the active store.
- Never display another store's character or welcome information.
- Use secure tenant-aware configuration retrieval.
- Provide safe defaults when optional configuration is missing.
- Do not allow customer input to change privileged store configuration.

The platform should control the underlying AI Salesman behavior and permissions while stores use authorized configuration options.

---

## 18. Detailed Interaction Examples

### Scenario A: First-time customer

Screen:
Black background with the animated character centered.

Character:
"Hello! Welcome to Sohaib Cloth. I'm your AI shopping assistant. I can help you find products, compare options, and make shopping easier. What should I call you?"

Customer:
"You can call me Ahmed."

Character:
"Nice to meet you, Ahmed! I'm here to help whenever you need me."

The character smoothly moves to the left and the existing storefront appears.

AI:
"Let's explore the collection. What are you looking for today?"

### Scenario B: Customer skips the introduction

Customer selects "Start Shopping."

The introduction closes.

The character smoothly moves to the left.

The existing website appears.

The assistant enters idle mode.

No name is required.

### Scenario C: Customer does not want to share a name

AI:
"What should I call you?"

Customer:
"I don't want to share my name."

AI:
"No problem. Let's start shopping!"

Continue without a name.

### Scenario D: Customer chooses a voice

AI:
"Would you like to use my default voice or preview another available voice?"

Customer selects an alternative voice.

The system previews the selected option.

Customer confirms.

The preference is applied without restarting the entire storefront.

### Scenario E: Microphone denied

Customer activates voice.

The browser denies microphone permission.

The assistant displays:

"Microphone access is currently unavailable. You can enable it in your browser settings or continue shopping manually."

The character returns to a calm idle state.

### Scenario F: Customer mutes the microphone

Customer presses mute.

The microphone stops transmitting audio.

The UI clearly shows that the assistant is muted.

The website remains usable.

### Scenario G: Customer stops the AI from speaking

AI is speaking.

Customer presses Stop.

Audio playback stops immediately.

The speaking animation stops.

The assistant does not replay the cancelled response.

### Scenario H: Customer disables the agent

Customer selects Disable AI Salesman.

The assistant stops listening and speaking.

The character disappears or minimizes gracefully.

The existing website remains completely functional.

### Scenario I: Customer reactivates the agent

Customer presses the AI Salesman launcher.

The assistant reappears.

The character enters idle mode.

The customer can explicitly activate the microphone and resume conversation.

### Scenario J: Customer uses manual shopping

Customer minimizes the assistant.

The character disappears from the shopping area.

The storefront remains unchanged.

The customer can browse products, open product pages, use filters, manage the cart, and checkout normally.

---

## 19. UI Component Architecture

Design the integration using reusable components that fit the existing project.

Potential logical components:

**AISalesmanExperience**
Controls the welcome and shopping assistant experience.

**WelcomeScreen**
Provides the initial full-screen black welcome interface.

**AnimatedSalesmanCharacter**
Renders the character and its animation states.

**SalesmanIntroduction**
Manages greeting, introduction, and customer-name interaction.

**VoicePreferenceSelector**
Allows selection and preview of supported voices.

**SalesmanTransitionController**
Controls the center-to-left character transition.

**AISalesmanPanel**
Provides the persistent compact assistant interface.

**SalesmanConversationView**
Displays the relevant conversation content.

**SalesmanVoiceControls**
Manages microphone, mute, stop, and pause.

**SalesmanSettings**
Provides voice and assistant preferences.

**SalesmanStateController**
Synchronizes UI state with actual voice events.

These are suggested logical responsibilities, not a requirement to create separate files or duplicate existing architecture.

Reuse existing components where possible.

---

## 20. Testing and Acceptance Criteria

Test the integration across desktop, tablet, and mobile.

### Welcome experience
1. Black full-screen welcome experience appears correctly.
2. Character is centered and visually consistent.
3. Greeting audio plays correctly.
4. Character speaking animation synchronizes with actual audio.
5. Customer-name interaction works.
6. Customer can skip the introduction.
7. Customer can continue without providing a name.

### Voice preference
8. Default voice works when no preference is selected.
9. Customer can preview supported voices.
10. Customer can change the selected voice.
11. Voice selection is not inferred from name or presumed gender.
12. Voice provider failure does not block shopping.

### Transition
13. Character smoothly moves from center to left.
14. Character scales appropriately.
15. Existing storefront is revealed without unnecessary reload.
16. Existing page styling remains unchanged.
17. Existing navigation and product functionality remain operational.

### Animation
18. Greeting animation works.
19. Idle animation works.
20. Listening animation reflects actual microphone state.
21. Thinking animation reflects actual processing state.
22. Speaking animation reflects actual audio playback.
23. Stop and interruption cancel speaking animation.
24. Disabled mode never shows active listening.
25. Reduced-motion preferences are respected.

### Controls
26. Microphone permission is requested appropriately.
27. Permission denial is handled.
28. Mute stops microphone transmission.
29. Stop immediately cancels audio playback.
30. Pause and resume behave correctly.
31. Disable stops AI interaction.
32. Reactivation does not automatically start listening.
33. Manual shopping mode preserves normal website behavior.

### Responsive behavior
34. Desktop layout works without covering storefront controls.
35. Tablet layout remains usable.
36. Mobile layout does not block product browsing.
37. Assistant can be expanded and collapsed.
38. Touch and keyboard interactions work.

### Reliability
39. Character asset failure does not block the storefront.
40. Network failure is handled gracefully.
41. Audio and animation resources are cleaned up.
42. Stale audio cannot restart after Stop.
43. Existing cart and checkout continue working.
44. The character remains synchronized with the real AI interaction state.

### Proposed performance targets

Validate these targets on representative devices:

- Initial storefront usability must not depend on the character finishing its asset load.
- Target welcome character readiness within 2 seconds on a suitable broadband connection.
- Target transition completion within approximately 600–1,000 milliseconds.
- Stop-speaking response should be immediate, with a target under 150 milliseconds after the stop action reaches the local playback controller.
- Avoid sustained unnecessary high CPU/GPU usage during idle animation.
- No blocking main-thread work from character rendering.
- No microphone or audio resource leaks after disable or page navigation.

These are initial engineering targets, not guaranteed performance.

---

## 21. Recommended Implementation Phases

**Phase 1 — Existing Frontend Audit**

Inspect the current storefront, styling, routing, component architecture, character assets, and voice integration.

**Phase 2 — Welcome Experience**

Implement the black full-screen welcome UI, animated character, greeting, introduction, and optional customer-name interaction.

**Phase 3 — Voice Preferences**

Integrate default voice selection, customer-selected voice preferences, and supported voice previews.

**Phase 4 — Character Animation Controller**

Implement greeting, idle, listening, thinking, and speaking states synchronized with actual voice events.

**Phase 5 — Storefront Transition**

Implement the smooth center-to-left character transition and reveal the existing website without redesigning it.

**Phase 6 — Persistent Assistant Interface**

Add the compact assistant panel and responsive controls.

**Phase 7 — Microphone and Agent Controls**

Implement permission handling, mute, stop, pause, disable, reactivation, and manual shopping mode.

**Phase 8 — Responsive and Accessibility Validation**

Test mobile, tablet, desktop, keyboard, screen readers, and reduced-motion behavior.

**Phase 9 — Performance and Reliability**

Validate asset loading, animation performance, voice synchronization, resource cleanup, and failure recovery.

**Phase 10 — Production Integration**

Roll out behind a feature flag and monitor performance and customer interaction.

---

## 22. Final Non-Negotiable Requirements

- One consistent animated virtual AI Salesman character.
- Full-screen black welcome experience.
- Natural spoken greeting and agent introduction.
- Polite optional customer-name interaction.
- Default or customer-selected voice without gender assumptions.
- Smooth character movement from center to left.
- Existing storefront revealed without redesign.
- Persistent but unobtrusive AI Salesman interface.
- Greeting, idle, listening, thinking, and speaking animations.
- Real microphone permission handling.
- Mute, stop, pause, disable, and reactivation controls.
- Manual shopping mode.
- Responsive desktop, tablet, and mobile layouts.
- Animation synchronized with real voice events.
- No automatic microphone activation without the required customer consent.
- No misleading listening or speaking indicators.
- No interference with existing shopping functionality.
- Graceful fallback when character or voice services fail.
- No unnecessary architectural replacement or duplicated systems.

**Final objective:** Transform the existing e-commerce storefront into an interactive shopping experience with a beautiful, animated, voice-enabled AI Salesman who personally welcomes customers, introduces the shopping assistant, smoothly joins the storefront, and remains available throughout shopping—while preserving the original website design and keeping the customer fully in control.