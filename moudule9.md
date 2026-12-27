# IMPLEMENTATION PROMPT: Complete AI Voice Salesman Order Assistance and Secure Order Placement System

## 1. Role and Project Objective

Act as a Senior E-Commerce Order Management Architect, AI Agentic Workflow Engineer, Voice AI Engineer, and Secure Checkout Systems Architect.

We are developing a Shopify-like multi-tenant e-commerce platform where every individual store has its own Customer-Facing AI Voice Salesman.

Design and implement a complete AI-powered Order Assistance System that allows customers to purchase products naturally through voice conversations with their store-specific AI Salesman.

The AI Salesman must behave like a knowledgeable human sales representative who can guide customers through the complete purchasing journey, including:

- Understanding the customer's purchase requirements.
- Selecting products.
- Validating product sizes and colors.
- Selecting quantities.
- Checking current prices and inventory.
- Managing the shopping cart.
- Opening the existing order form or checkout interface.
- Filling customer information through voice.
- Allowing manual form editing.
- Validating contact information and delivery addresses.
- Preparing and explaining the complete order summary.
- Calculating product totals, delivery charges, discounts, and final payable amounts.
- Asking the customer to review the order.
- Handling corrections.
- Obtaining explicit final customer approval.
- Securely submitting the order through the existing order system.
- Confirming the actual order result and providing order status information.

**Critical rule: The AI Salesman must never submit, finalize, or authorize an order without explicit customer approval of the final order summary.**

The objective is to provide a natural, human-like voice shopping and order placement experience without replacing or bypassing the existing e-commerce checkout and order-management architecture.

---

## 2. Existing Architecture Audit and Preservation

Before implementation, inspect the complete existing platform.

Audit:

1. Frontend framework and component architecture.
2. Product listing and product detail systems.
3. Product categories and variants.
4. Product pricing and discount logic.
5. Inventory and stock management.
6. Existing shopping cart implementation.
7. Customer authentication and guest checkout.
8. Existing checkout and order forms.
9. Contact information and delivery address fields.
10. Delivery charge calculation.
11. Coupon and promotion systems.
12. Payment methods and payment integrations.
13. Order creation and order persistence.
14. Order numbers and order status management.
15. Backend APIs and validation logic.
16. AI Salesman conversation and tool-calling architecture.
17. Multi-tenant store isolation and authorization.

### Architecture preservation rules

- Reuse existing product, variant, inventory, cart, checkout, and order services.
- Reuse existing checkout forms and UI components.
- Reuse existing pricing and delivery charge calculations.
- Reuse existing payment and order authorization mechanisms.
- Do not create a second independent cart system.
- Do not create a parallel order database or duplicate order workflow.
- Do not introduce new APIs when existing authorized services already provide the required functionality.
- Do not redesign the existing checkout UI.
- Do not assume database schemas, routes, APIs, or technologies exist without inspecting the source code.
- Introduce additional services only where the existing architecture genuinely lacks the required capability.

The AI should become an intelligent interface and assistant for the existing purchasing system, not a replacement for it.

---

## 3. Core Order Assistance Architecture

Design a dedicated Order Assistance Orchestrator that coordinates the AI Salesman, frontend, and backend commerce services.

Recommended logical workflow:

Customer Voice Input  
→ AI Salesman  
→ Purchase Intent Understanding  
→ Product and Variant Resolution  
→ Product and Inventory Verification  
→ Cart Management  
→ Existing Checkout Interface  
→ Voice-Assisted Form Filling  
→ Form Validation  
→ Order Calculation  
→ Order Review  
→ Customer Correction  
→ Explicit Final Approval  
→ Secure Order Submission  
→ Backend Order Confirmation  
→ Frontend Synchronization  
→ Customer Order Confirmation

Separate the responsibilities:

### AI Salesman
- Understand customer purchase intent.
- Guide customers through shopping and checkout.
- Extract customer information from speech.
- Explain product and order details.
- Request clarification when information is incomplete.
- Prepare the order for review.
- Obtain explicit final approval.
- Report only verified order results.

### Frontend
- Display products and selected variants.
- Manage the existing cart interface.
- Open the existing checkout form.
- Fill authorized form fields.
- Allow manual customer editing.
- Display validation errors.
- Display the order summary.
- Provide the final review and approval interface.
- Show the confirmed order result.

### Backend Commerce System
- Validate products and variants.
- Verify current inventory.
- Determine authoritative prices.
- Calculate discounts and delivery charges.
- Validate customer and delivery information.
- Validate cart ownership and tenant context.
- Create orders.
- Process payment according to existing payment rules.
- Generate order identifiers.
- Maintain authoritative order status.

The AI must not independently calculate or persist authoritative commerce data.

---

## 4. Purchase Intent and Order Context

The AI Salesman must recognize different stages of customer purchasing intent.

Supported intents:

- Product discovery.
- Product recommendation.
- Product comparison.
- Product selection.
- Variant selection.
- Quantity selection.
- Add to cart.
- Update cart.
- Remove cart item.
- View cart.
- Start checkout.
- Fill customer information.
- Update delivery address.
- Review order.
- Correct order information.
- Confirm order.
- Cancel order preparation.
- Check order status.
- Request human assistance.

Maintain an order preparation context containing:

- Active store ID.
- Customer session ID.
- Customer identity, when authenticated.
- Cart ID.
- Selected product IDs.
- Selected variant IDs.
- Selected quantities.
- Confirmed product prices.
- Inventory verification timestamps.
- Customer contact details.
- Delivery address.
- Delivery method.
- Delivery charges.
- Discounts and coupons.
- Calculated order totals.
- Current checkout stage.
- Validation status.
- Order review version.
- Final approval status.
- Order submission status.
- Confirmed order ID, when available.

Distinguish explicitly between:

- Customer-provided information.
- Backend-verified information.
- AI-inferred information.
- Unconfirmed information.
- Information requiring customer correction.

Never silently convert an assumption into confirmed order information.

---

## 5. Product Selection and Validation

The AI must guide customers through selecting the correct products.

Examples:

Customer: "I want to buy that black shirt."

AI:
"Sure. Let me check the selected shirt and its available options."

Requirements:

1. Resolve the product using its stable product ID.
2. Verify that the product belongs to the active store.
3. Verify that it is published and purchasable.
4. Retrieve its current product information.
5. Identify required variant options.
6. Confirm the selected color.
7. Confirm the selected size.
8. Verify the exact variant combination.
9. Retrieve its current price.
10. Verify its current availability.

Never assume that product availability means every size or color combination is available.

### Color and size validation

Examples:

Customer: "I want black, size medium."

AI must:
- Verify that black is an available color.
- Verify that medium is an available size.
- Verify that the black-medium combination exists.
- Verify that the exact variant is available.
- Confirm the selected variant to the customer.

If the requested combination is unavailable, offer actual alternatives.

Example:

"Black in medium is currently unavailable. I can check black in large or medium in another available color."

Do not select a substitute automatically.

### Product changes

If the customer changes the product after selecting it:
- Update the active selection.
- Revalidate the variant.
- Recalculate the cart.
- Invalidate any outdated order summary.
- Require a new final review.

---

## 6. Quantity and Inventory Verification

Support natural quantity requests:

- "Add one."
- "I need two shirts."
- "Make it three."
- "Change the quantity to five."
- "Remove one."

Requirements:

- Validate quantity against platform rules.
- Verify stock for the exact selected variant.
- Respect purchase limits.
- Handle inventory changes between selection and checkout.
- Validate stock again before order submission.
- Never promise availability based only on an old product search result.

If requested quantity exceeds available stock, explain the actual availability.

Example:

Customer: "Add five medium black shirts."

AI:
"Only three are currently available in medium black. Would you like to add three instead?"

Do not silently reduce the quantity.

Inventory must be revalidated at appropriate commerce transaction boundaries. If inventory reservation is supported, reuse the existing reservation mechanism.

---

## 7. Pricing and Discount Verification

The backend must remain the authoritative source for all financial calculations.

Retrieve and verify:

- Current unit price.
- Applicable sale price.
- Product-level discounts.
- Valid coupons.
- Promotion eligibility.
- Quantity-based discounts, if supported.
- Taxes, if applicable.
- Delivery charges.
- Other platform-supported fees.
- Final payable amount.

Never invent prices or discounts.

Never assume an advertised discount is applicable to the customer's cart.

If the price changes during checkout, explain the change and obtain the customer's agreement before final approval.

All displayed and spoken financial values must use the same authoritative calculation result.

---

## 8. Existing Cart Management

Integrate with the existing cart system.

Supported operations:

- Add selected product.
- Add multiple quantities.
- Update quantity.
- Remove item.
- Replace selected variant.
- View cart.
- Review cart contents.
- Continue shopping.
- Start checkout.

Requirements:

1. Use the existing cart API and business logic.
2. Verify cart ownership.
3. Validate the exact product and variant.
4. Validate stock and current price.
5. Prevent duplicate cart mutations.
6. Synchronize frontend and backend cart state.
7. Update item quantities and cart totals.
8. Handle expired or invalid carts.
9. Preserve other valid cart items when modifying one item.
10. Report success only after the backend confirms the mutation and the frontend reflects the resulting cart state.

Example:

Customer: "Add two of those shirts."

AI:
"Certainly. I'm adding two of the selected shirts to your cart."

After confirmed execution:

"Both shirts have been added to your cart."

If the request fails, explain that the items were not successfully added.

---

## 9. Opening the Existing Checkout and Order Form

When the customer says:

- "I want to order."
- "Let's checkout."
- "Proceed with my purchase."
- "Complete my order."

The AI should initiate the existing checkout workflow.

Requirements:

1. Verify that the cart contains valid items.
2. Revalidate prices and stock.
3. Confirm the cart is accessible to the current customer.
4. Open the existing checkout or order form.
5. Verify that the correct checkout page is rendered.
6. Synchronize the AI's order context with the checkout state.
7. Preserve selected products and quantities.
8. Avoid creating a separate checkout form.

The AI may guide the customer through the form while the customer sees the actual existing interface.

The checkout form must remain fully usable manually.

---

## 10. Voice-Assisted Checkout Form Filling

Allow customers to fill the existing checkout form naturally through voice.

Example:

Customer:
"My name is Ahmed Khan."

AI:
"Thanks, Ahmed. I've entered your name. Is that correct?"

Customer:
"My phone number is 03XXXXXXXXX."

AI:
"Let me validate that number."

Customer:
"My address is House 25, Street 4, Faisalabad."

AI:
"Thank you. I've entered your delivery address. Please review it on the screen."

### Supported form information

Use only fields supported by the existing checkout system. Potential fields include:

**Contact information**
- Full name.
- Phone number.
- Email address, if required or supported.

**Delivery information**
- Country.
- Province or state.
- City.
- Area or locality.
- Street address.
- House or building number.
- Apartment or unit.
- Postal code, where supported.
- Delivery instructions, where supported.

**Delivery preferences**
- Supported delivery method.
- Available delivery time or slot, if the platform provides it.

Do not introduce unnecessary mandatory fields.

### Voice input requirements

- Extract one or more fields from natural speech.
- Map extracted information to the correct existing form fields.
- Validate the information before treating it as confirmed.
- Read back important details when appropriate.
- Allow corrections.
- Never invent missing address or contact details.
- Never assume the customer's current location is their delivery address.
- Do not use voice identity as account authentication.

### Phone number validation

- Respect the platform's supported country formats.
- Normalize numbers using the existing validation approach.
- Reject clearly invalid or incomplete numbers.
- Do not silently change digits.
- Ask the customer to repeat unclear numbers.
- Read back digits in a privacy-conscious way when necessary.

### Email validation

- Validate email format if the existing form requires an email.
- Ask for clarification when speech recognition produces an ambiguous email.
- Do not invent domain names or missing characters.

### Address validation

- Check required fields.
- Validate city, locality, postal code, and other supported address fields.
- Use existing address lookup or delivery-zone services where available.
- Never claim an address is deliverable unless the existing delivery system confirms it.
- Allow customers to manually correct speech recognition errors.

### Sensitive information

Do not request or collect payment card details, passwords, authentication codes, or other secrets through ordinary AI conversation.

Use the existing secure payment interface for payment information.

---

## 11. Manual Editing and Voice Synchronization

Customers must always be able to edit checkout information manually.

Support:
- Typing into fields.
- Changing phone numbers.
- Correcting names.
- Updating email addresses.
- Editing addresses.
- Changing delivery preferences.
- Correcting quantities.
- Changing variants.
- Updating the cart.

The AI must detect manual edits and synchronize its order preparation context.

Important rules:

1. The actual checkout form state is authoritative for the current customer-entered values.
2. A manual edit must not be silently overwritten by an older voice command.
3. If voice and manual updates conflict, prioritize the latest confirmed customer input.
4. Revalidate modified fields.
5. Invalidate the previous order review when important information changes.
6. Do not continue final confirmation using an outdated order snapshot.
7. Allow the customer to request voice corrections at any time.

Example:

Customer:
"Change my phone number to another number."

AI:
"Sure. Please provide the updated number."

Customer:
"Actually, I'll edit it myself."

AI:
"Of course. You can update it directly in the form. I'll use the updated value when we review your order."

---

## 12. Real-Time Form Validation

Implement validation through existing frontend and backend form validation mechanisms.

Validate:

- Required fields.
- Name format and length.
- Phone number format.
- Email format, when required.
- Address completeness.
- Supported city and delivery zone.
- Postal code, where applicable.
- Valid delivery method.
- Product and variant validity.
- Quantity.
- Current price.
- Inventory availability.
- Coupon validity.
- Delivery charge eligibility.

Provide clear field-specific errors.

Examples:

- "The phone number appears incomplete."
- "Please provide your house or building number."
- "This area is currently outside our supported delivery zones."
- "The selected size is no longer available."
- "This coupon has expired."

Do not mark the form complete while required fields remain invalid.

The AI should explain errors naturally without exposing technical backend messages.

---

## 13. Order Calculation and Delivery Charges

Use the existing backend pricing and checkout calculation service.

The final calculation may include:

- Product subtotal.
- Item quantities.
- Item-level discounts.
- Cart-level discounts.
- Valid coupon discounts.
- Applicable taxes.
- Delivery charges.
- Other authorized fees.
- Final payable amount.

Conceptual calculation:

Product Subtotal  
− Valid Discounts  
+ Applicable Taxes  
+ Delivery Charges  
+ Other Applicable Fees  
= Final Payable Amount

Do not duplicate financial calculation rules inside the LLM.

### Delivery charge handling

Retrieve delivery charges using the existing delivery or shipping calculation service.

Consider:
- Delivery location.
- Supported delivery zone.
- Delivery method.
- Cart value.
- Promotion eligibility.
- Free delivery thresholds, if supported.
- Other existing shipping rules.

Never promise free delivery without backend confirmation.

If the delivery fee changes after the address is edited, recalculate the order and update the summary.

If a delivery charge cannot be determined, do not fabricate a total or allow final approval of an incomplete financial summary.

---

## 14. Complete Order Summary

Before placing an order, display a complete review of the customer's purchase.

The summary must include:

**Store**
- Correct store name.

**Products**
- Product names.
- Product identifiers internally.
- Selected colors.
- Selected sizes.
- Other selected variants.
- Quantities.
- Current unit prices.
- Line totals.

**Customer information**
- Customer name.
- Masked or appropriately displayed phone number.
- Email, if applicable.

**Delivery information**
- Delivery address.
- City and locality.
- Delivery method.
- Delivery instructions, where applicable.

**Financial summary**
- Product subtotal.
- Discounts.
- Coupon details, if applicable.
- Taxes, if applicable.
- Delivery charges.
- Additional fees, if applicable.
- Final payable amount.
- Currency.

The same verified order summary must be shown visually and communicated clearly through voice.

Example:

"Here is your order summary:

You selected two black cotton shirts in medium size.

The price per shirt is Rs. 1,500.

Your product subtotal is Rs. 3,000.

Your delivery charge is Rs. 200.

Your final total is Rs. 3,200.

Your delivery address is House 25, Street 4, Faisalabad.

Please review everything on the screen. You can ask me to change anything before placing the order."

The example values are illustrative only. Actual values must come from the backend.

---

## 15. Order Review and Correction Handling

The customer must be able to inspect and correct every relevant order detail before approval.

Supported correction requests:

- "Change the size to large."
- "Make the quantity three."
- "Remove the second product."
- "Change the color to blue."
- "Update my phone number."
- "Change the delivery address."
- "Apply this coupon."
- "Remove the coupon."
- "Show me the total again."
- "I want to change the delivery method."

Requirements:

1. Identify exactly which order field or item is being changed.
2. Update through the existing authorized interface or commerce service.
3. Revalidate the changed information.
4. Recalculate all affected totals.
5. Revalidate inventory and variant availability where relevant.
6. Refresh delivery charges where relevant.
7. Generate a new order review version.
8. Present the updated summary.
9. Require explicit approval of the updated summary.

Any material change after final review invalidates the previous approval.

Material changes include:
- Product changes.
- Variant changes.
- Quantity changes.
- Price changes.
- Discounts.
- Delivery charges.
- Customer contact changes.
- Delivery address changes.
- Delivery method changes.
- Final payable amount changes.

Never reuse an approval from an older order version.

---

## 16. Explicit Final Customer Approval

This is a mandatory security and purchase-integrity requirement.

The AI Salesman must never submit an order simply because the customer says:

- "I want to buy this."
- "Let's checkout."
- "Fill in my details."
- "Looks good."
- "Continue."
- "Show me the total."
- "I am interested."

These statements do not automatically authorize order submission.

### Required final approval workflow

1. Complete product and variant validation.
2. Verify quantities and current stock.
3. Verify authoritative prices.
4. Validate customer contact information.
5. Validate delivery information.
6. Calculate delivery charges and the final payable amount.
7. Display the complete order summary.
8. Ask the customer for explicit final approval.
9. Receive a clear approval associated with the exact current order review version.
10. Revalidate critical commerce conditions.
11. Submit the order through the existing secure order system.
12. Wait for authoritative backend confirmation.
13. Synchronize the confirmed result with the frontend.
14. Communicate the actual result to the customer.

### Explicit approval examples

Acceptable approval phrases, subject to clear context:

- "Yes, place my order."
- "Confirm this order."
- "Submit my order."
- "Yes, I approve the order."
- "Place the order for the displayed total."

If the customer says an ambiguous phrase such as "Okay", "Fine", or "Looks good", do not assume that it authorizes submission.

Ask:

"Would you like me to place this order now?"

### Approval must be bound to the reviewed order

The approval must be associated with:
- Active tenant/store.
- Customer session.
- Cart identity.
- Exact order review version.
- Exact reviewed item and variant selections.
- Exact quantities.
- Final payable amount.
- Delivery details.
- Relevant order conditions.
- Approval timestamp.
- Approval method.
- Unique approval/request identifier.

If anything material changes after approval but before submission, invalidate that approval and request a new one.

### Separate order preparation and submission

Use separate logical states:

- DRAFT
- CART_VALIDATED
- CHECKOUT_OPEN
- CUSTOMER_DETAILS_PENDING
- CUSTOMER_DETAILS_VALIDATED
- ORDER_REVIEW_READY
- AWAITING_CUSTOMER_APPROVAL
- APPROVED
- SUBMISSION_PENDING
- ORDER_CONFIRMED
- SUBMISSION_FAILED
- CANCELLED
- EXPIRED

No order submission must be possible from DRAFT, CHECKOUT_OPEN, CUSTOMER_DETAILS_PENDING, CUSTOMER_DETAILS_VALIDATED, ORDER_REVIEW_READY, or AWAITING_CUSTOMER_APPROVAL.

Only the authorized submission workflow may proceed after a valid APPROVED state.

The approval must be checked by the trusted backend submission boundary, not merely by an LLM instruction or frontend button visibility.

### Voice and visual approval

Where supported, provide a clear final confirmation interface in the existing checkout UI.

The customer may explicitly approve through a supported voice confirmation or an existing confirmation control.

Voice approval must be:
- Associated with the active customer session.
- Received during the active order approval step.
- Unambiguous.
- Bound to the latest review version.
- Processed through the trusted approval controller.

Voice similarity or speaker recognition must never be treated as account authentication.

If the voice request is unclear, ask again or require the existing visual confirmation mechanism.

---

## 17. Secure Order Submission

After valid explicit approval, submit through the existing order creation system.

Requirements:

1. Verify active store context.
2. Verify customer/cart ownership.
3. Verify the current order review version.
4. Verify the approval token or trusted approval record.
5. Verify that approval has not expired or been consumed.
6. Revalidate product and variant status.
7. Revalidate inventory.
8. Revalidate current prices.
9. Revalidate discounts and coupons.
10. Recalculate final charges.
11. Verify delivery eligibility.
12. Enforce idempotency.
13. Use the existing secure order creation service.
14. Prevent unauthorized duplicate submissions.
15. Wait for the authoritative order result.
16. Synchronize the result with the frontend.

### Duplicate order prevention

Handle:
- Repeated customer confirmation.
- Repeated speech recognition.
- Duplicate frontend button clicks.
- Tool retries.
- Network timeouts.
- Browser refresh.
- Lost acknowledgments.
- Concurrent submission requests.

Use a unique idempotency mechanism scoped to the order preparation/submission operation.

A retry must not create a second order when the original request has already succeeded.

If a submission times out, first reconcile the request with the existing order system using its request or idempotency identifier.

Do not blindly submit again.

### Payment handling

Respect the existing payment architecture.

- Do not collect card details or payment secrets through ordinary conversation.
- Use the existing secure payment interface.
- Do not mark an unpaid order as paid.
- Do not claim a payment succeeded without authoritative payment confirmation.
- Distinguish order creation from payment authorization and payment settlement.
- If the platform supports cash on delivery, use the existing eligibility and order rules.
- Do not bypass payment or fraud controls.

---

## 18. Order Confirmation and Status Feedback

After submission, distinguish between:

- Order submission accepted.
- Order successfully created.
- Payment pending.
- Payment successful.
- Payment failed.
- Order processing.
- Order confirmed.
- Order cancelled.
- Other existing order statuses.

Do not use these statuses interchangeably.

Only report an order as successfully placed when the backend confirms successful order creation.

After confirmed creation, retrieve:

- Order number or identifier.
- Store name.
- Confirmed items.
- Confirmed total.
- Payment status.
- Current order status.
- Expected delivery information, if available.

Example:

AI:
"Your order has been successfully placed. Your order number is MB-12345. The confirmed total is Rs. 3,200. You can view your order details in your account."

Use actual backend-generated values, never example values.

### Order status assistance

Support requests such as:

- "Where is my order?"
- "Has my order been confirmed?"
- "Is my payment complete?"
- "When will my order arrive?"
- "I want to check my order status."

Requirements:
- Authenticate or otherwise verify access through existing order authorization mechanisms.
- Validate customer ownership of the order.
- Retrieve current order status from the authoritative order service.
- Respect tenant isolation.
- Provide only information the customer is authorized to access.
- Avoid inventing delivery dates or shipment events.
- Explain unavailable status information honestly.

For guest orders, use the platform's existing secure order lookup mechanism. Do not treat possession of a spoken order number alone as proof of authorization.

---

## 19. Detailed Conversational Examples

### Scenario A: Complete successful voice order

Customer:
"I want to buy a black shirt."

AI:
"Certainly. Let me find the available black shirts."

Customer:
"Show me cotton shirts under Rs. 3,000."

AI:
"I found matching shirts. Would you like to see the available sizes?"

Customer:
"Medium."

AI:
"Medium is available for this shirt. Would you like one or more?"

Customer:
"Two."

AI:
"Great. I'll add two medium black shirts to your cart."

After cart and backend confirmation:

AI:
"Both shirts are in your cart. Would you like to proceed to checkout?"

Customer:
"Yes."

AI:
"Your checkout form is open. Let's complete your delivery details."

Customer:
"My name is Ahmed Khan."

AI:
"Thanks. I've entered your name. What is your contact number?"

Customer:
"03XXXXXXXXX."

AI:
"Thank you. Now, what is your delivery address?"

Customer:
"House 25, Street 4, Faisalabad."

AI:
"I've entered your address. Please review it on the screen."

After validation and calculation:

AI:
"Your order summary is ready. You have two black medium shirts. The product subtotal is Rs. 3,000, delivery is Rs. 200, and the total is Rs. 3,200. Please review your contact information and delivery address."

Customer:
"Everything is correct. Place my order."

AI:
"Just a moment. I'm submitting your approved order."

After authoritative backend confirmation:

AI:
"Your order has been successfully placed. Your order number is [actual order number]."

### Scenario B: Incorrect size

Customer:
"Add a black shirt in medium."

AI:
"Medium is unavailable in black. I can offer small or large in black, or medium in another available color. Which would you prefer?"

The AI must not silently select a different variant.

### Scenario C: Stock changes before checkout

Customer:
"I want three of these."

AI:
"Three are currently available. I'll verify availability again when we prepare your order."

At checkout, only two remain.

AI:
"I'm sorry, the available quantity has changed. Only two are currently available. Would you like to continue with two?"

The customer must approve the updated quantity.

### Scenario D: Customer changes the address

Customer:
"Change my delivery address to another area."

AI:
"Certainly. Please provide the updated address."

After the address changes:

AI:
"I've updated your address. Let me check whether delivery is available there and recalculate the delivery charges."

The previous order summary and approval must be invalidated.

### Scenario E: Customer changes their mind

Customer:
"Actually, remove that shirt."

AI:
"Of course. I'll remove the shirt and update your order summary."

The system must recalculate the cart and require a fresh review before submission.

### Scenario F: Ambiguous final approval

AI:
"Your final total is Rs. 3,200. Would you like me to place the order now?"

Customer:
"Okay."

AI:
"Just to confirm, do you approve placing this order for Rs. 3,200?"

The order must not be submitted until approval is unambiguous.

### Scenario G: Customer manually edits the form

Customer:
"I'll correct my phone number myself."

AI:
"Of course. You can edit it directly on the checkout form. I'll use the updated number when we review the order."

The AI must use the actual current form value, not an older spoken value.

### Scenario H: Duplicate submission prevention

Customer:
"Place my order."

The submission succeeds, but the acknowledgment is delayed.

Customer:
"Place it again."

AI:
"Your order submission is already being checked. I won't create another order."

The system must reconcile the original request before any retry.

### Scenario I: Price changes

AI:
"Your total is Rs. 3,200."

The backend reports an updated price before final approval.

AI:
"The price has changed, so your updated total is Rs. 3,400. Please review the new amount before approving."

The old approval cannot authorize the new total.

### Scenario J: Customer asks for status

Customer:
"Has my order been confirmed?"

AI:
"Let me check your latest order status."

After an authorized lookup:

AI:
"Your order is confirmed and currently being processed."

Only say this if the order service returns that status.

---

## 20. Edge Cases and Failure Recovery

Implement reliable handling for at least these situations:

1. Product deleted before checkout.
2. Product unpublished.
3. Variant unavailable.
4. Requested color and size combination does not exist.
5. Quantity exceeds stock.
6. Stock changes during checkout.
7. Price changes during checkout.
8. Discount expires.
9. Coupon is invalid.
10. Coupon eligibility changes.
11. Delivery zone is unsupported.
12. Delivery charge cannot be calculated.
13. Address is incomplete.
14. Phone number is unclear.
15. Phone number is invalid.
16. Email is required but missing.
17. Speech recognition confuses numbers.
18. Customer changes information manually.
19. Voice and manual edits conflict.
20. Customer changes product during checkout.
21. Customer removes an item after review.
22. Customer changes quantity after approval.
23. Customer says "okay" without clearly approving.
24. Customer interrupts the AI during the final summary.
25. Customer pauses or ends the voice session.
26. Customer session expires.
27. Cart expires.
28. Another tab modifies the cart.
29. Backend becomes unavailable.
30. Order creation times out.
31. Backend creates the order but frontend loses the response.
32. Customer repeats the final confirmation.
33. Duplicate tool calls arrive.
34. Payment fails.
35. Payment remains pending.
36. Order creation succeeds but payment is not complete.
37. Store context changes.
38. Customer attempts to access another customer's order.
39. Order status is temporarily unavailable.
40. Customer requests cancellation after submission.

For every failure:
- Preserve valid information.
- Identify the authoritative current state.
- Avoid false success messages.
- Do not silently modify customer choices.
- Use bounded retries for transient failures.
- Reconcile uncertain order submissions before retrying.
- Request fresh approval after material order changes.
- Provide a natural explanation.
- Offer an appropriate recovery path.

If an order is already created, do not create another one as a recovery attempt.

For cancellation requests, use the existing order cancellation policy and authorization flow. Do not claim an order was cancelled until the backend confirms it.

---

## 21. Multi-Tenant Security and Data Isolation

Every order operation must remain isolated to the correct store.

Enforce:
- Trusted tenant context.
- Customer session ownership.
- Cart ownership.
- Order ownership.
- Store-specific product validation.
- Store-specific pricing.
- Store-specific delivery rules.
- Store-specific promotions.
- Authorized checkout operations.

Never trust a tenant ID supplied only by the LLM or customer speech.

Do not expose:
- Other stores' products or order records.
- Other customers' addresses or phone numbers.
- Internal payment information.
- Authentication credentials.
- Database credentials.
- Private order information.

Use the existing authorization architecture and secure backend services.

The AI must not have unrestricted direct database access.

---

## 22. Structured Order Assistance Tool Contracts

Define strict, allowlisted logical tool contracts that map to existing backend and frontend functionality.

Potential action categories:

**Product and inventory**
- search_store_products
- get_product_details
- get_product_variants
- validate_selected_variant
- check_variant_inventory
- get_current_product_price

**Cart**
- get_active_cart
- add_cart_item
- update_cart_item
- remove_cart_item
- validate_cart

**Checkout**
- open_existing_checkout
- get_checkout_form_state
- update_checkout_field
- validate_checkout_form
- validate_delivery_address
- calculate_checkout_total
- get_order_review

**Approval and submission**
- request_final_order_approval
- validate_order_approval
- submit_approved_order
- reconcile_order_submission

**Order status**
- get_customer_order_status
- get_customer_order_details
- request_order_cancellation

These are logical capabilities, not instructions to create duplicate endpoints. Map them to existing services after auditing the codebase.

Every tool must define:
- Input schema.
- Output schema.
- Authorization requirements.
- Tenant requirements.
- Customer ownership checks.
- Validation rules.
- Idempotency behavior.
- Error handling.
- Audit requirements.

The LLM must not be allowed to call the order submission capability unless the trusted approval workflow authorizes that exact order version.

Do not expose unrestricted database or payment tools.

---

## 23. Observability and Order Audit Trail

Maintain an auditable record of the order preparation and submission lifecycle.

Capture appropriate metadata:

- Tenant/store ID.
- Customer/session identifier.
- Cart identifier.
- Order preparation identifier.
- Order review version.
- Action/request ID.
- Product and variant IDs.
- Quantity changes.
- Price verification result.
- Inventory verification result.
- Validation results.
- Delivery calculation result.
- Approval method and timestamp.
- Approval version.
- Submission request identifier.
- Idempotency identifier.
- Backend submission result.
- Confirmed order identifier.
- Error and retry information.

Protect sensitive information.

Do not unnecessarily retain raw voice recordings or complete customer conversations in operational logs.

Never log payment secrets, passwords, or authentication codes.

---

## 24. Testing and Quality Assurance

Create unit, integration, end-to-end, security, and voice-conversation tests.

### Product and cart tests
- Product selection.
- Exact variant selection.
- Color and size validation.
- Quantity changes.
- Stock validation.
- Price changes.
- Cart synchronization.
- Duplicate cart requests.

### Checkout tests
- Open existing checkout.
- Voice-assisted form filling.
- Manual editing.
- Voice/manual synchronization.
- Phone validation.
- Email validation.
- Address validation.
- Delivery-zone validation.
- Delivery fee calculation.
- Coupon and discount calculation.
- Total consistency.

### Approval tests
- Clear explicit approval.
- Ambiguous "okay".
- No approval.
- Approval after order modification.
- Approval expiration.
- Approval from another session.
- Approval for an outdated order version.
- Customer interruption during final confirmation.
- Repeated approval.
- Concurrent approval requests.

### Submission tests
- Successful order creation.
- Duplicate submission.
- Network timeout.
- Lost backend acknowledgment.
- Backend success followed by frontend failure.
- Payment pending.
- Payment failure.
- Order creation failure.
- Reconciliation after uncertain submission.

### Security tests
- Cross-tenant product access.
- Cross-customer cart access.
- Unauthorized order lookup.
- Forged approval state.
- Reused approval token.
- Expired session.
- Arbitrary tool execution attempt.
- Prompt injection.
- Unauthorized payment operation.
- Order submission without explicit approval.

### Conversation tests
Test realistic English, Urdu, and Urdu-English conversations, including unclear speech, corrections, interruptions, numbers, addresses, and changing purchase requirements.

---

## 25. Acceptance Criteria

The implementation must satisfy all of the following:

1. Customers can complete the supported shopping and order preparation workflow through natural voice conversations.
2. The existing product, cart, checkout, payment, and order systems are reused.
3. Exact product variants are validated before adding or ordering them.
4. Current inventory and prices are verified at the appropriate transaction boundaries.
5. Customer contact and delivery details are validated.
6. Customers can manually edit any supported checkout field.
7. Voice and manual form state remain synchronized.
8. Delivery charges and final totals come from authoritative backend calculations.
9. The customer receives a complete visual and spoken order summary.
10. Any material correction invalidates the previous review and approval.
11. Ambiguous statements never authorize order submission.
12. Every submission requires explicit approval for the exact current order version.
13. The trusted backend submission boundary independently verifies approval.
14. No order can be submitted through an unauthorized tool call.
15. Duplicate confirmation and retry requests cannot create duplicate orders.
16. Uncertain submission outcomes are reconciled before retrying.
17. The AI never claims successful order creation without backend confirmation.
18. Order status information is retrieved from authorized backend records.
19. Cross-tenant and cross-customer data access is prevented.
20. Existing manual checkout and order placement remain fully functional.
21. Existing UI design and application architecture are preserved.
22. Payment security and existing order policies are not bypassed.

Proposed initial measurable targets, to be validated through testing:

- 100% of tested order submissions require valid explicit approval.
- 100% of material order changes invalidate outdated approval.
- 100% of order totals match authoritative backend calculations.
- 100% of submitted product variants are validated.
- Zero duplicate orders in tested retry and timeout scenarios.
- Zero unauthorized cross-tenant order operations.
- Zero false order-success acknowledgments.
- At least 98% successful extraction of clearly spoken supported checkout fields in the representative test set.
- At least 99% successful validation and synchronization of valid manually edited checkout fields.
- Measure order preparation, validation, approval, and submission latency separately.

These are proposed acceptance targets, not claims about current system performance.

---

## 26. Recommended Implementation Phases

**Phase 1 — Architecture Audit**

Inspect the existing checkout, cart, order, inventory, payment, and AI architectures.

**Phase 2 — Order Context and State Management**

Establish the order preparation context, lifecycle, state ownership, and versioning.

**Phase 3 — Product, Variant, Inventory, and Cart Integration**

Connect existing commerce services and validate product selection and cart changes.

**Phase 4 — Existing Checkout Integration**

Open the current checkout interface and synchronize its state with the AI Salesman.

**Phase 5 — Voice-Assisted Form Filling**

Implement validated voice entry, manual editing, and form synchronization.

**Phase 6 — Pricing and Order Summary**

Integrate authoritative financial calculations and delivery charge services.

**Phase 7 — Review and Approval Workflow**

Implement version-bound explicit customer approval and approval invalidation.

**Phase 8 — Secure Order Submission**

Integrate the existing order creation system, idempotency, and submission reconciliation.

**Phase 9 — Order Status Assistance**

Provide authorized order status and order detail retrieval.

**Phase 10 — Testing and Production Rollout**

Perform end-to-end, security, reliability, and real-world voice testing before gradual deployment.

---

## 27. Final Non-Negotiable Architectural Principles

1. The AI Salesman assists with ordering; it does not independently authorize purchases.
2. Existing commerce services remain authoritative.
3. The frontend and backend must agree on the current cart and checkout state.
4. Every product and variant must be verified.
5. Every customer-entered field must be validated.
6. Every financial amount must come from authoritative calculations.
7. Every order must be reviewed before submission.
8. Every material change invalidates old approval.
9. Explicit approval must be bound to the exact order version.
10. Duplicate submission must be prevented.
11. Uncertain submissions must be reconciled, never blindly retried.
12. Order success must only be reported after backend confirmation.
13. Payment success must only be reported after payment confirmation.
14. The customer must remain in control throughout the entire workflow.
15. No existing checkout, payment, or security control may be bypassed.

**Final objective:** Build a professional, secure, human-like AI Voice Salesman that can guide a customer from product selection to completed order placement through natural conversation, while preserving the existing e-commerce architecture, maintaining accurate commerce data, and ensuring that no order is ever submitted without the customer's explicit approval.