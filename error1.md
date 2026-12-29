MODULE 8 - LIVE ERRORS FIX. READ CAREFULLY. IF ANY POINT IS UNCLEAR, STOP AND ASK OWNER BEFORE CODING. DO NOT GUESS. Base 71edd08. Checkpoint first. Zero ElevenLabs credits. Mode stays pipeline. Do not touch anything else.

ERROR 1 MANUAL MODE: After Manual Shopping click, agent still listens and starts speaking. FIX: manual mode = mic OFF, TTS OFF, no replies, no screen actions, no auto restart. Only small icon remains. Agent wakes ONLY when customer taps icon. Test: click Manual, wait 10s, speak/type nothing happens.

ERROR 2 CONVERSATION FLOW: Exact required flow in text AND voice, both pipelines:
Customer: "mujhe watch dikhao" -> show one watch, pitch it.
Customer: "nahi, koi aur" -> show NEXT different watch, stay on it, do not jump back to old watch.
Customer: "haan ye achi hai" -> stay on this watch.
Customer: "blue watch dikhao" -> show Blue Watch.
Customer: "book kar do" -> add to cart, then ASK "Sir, kuch aur lena pasand karenge? Hamare paas aur bhi achi cheezein hain." DO NOT jump to checkout yet.
Customer: "nahi, final hai" -> THEN open checkout smoothly (no sudden jump/flash, smooth transition).
On checkout: NO greeting again, NO "Assalam-o-Alaikum main Ahamd hoon" repeat. Continue same conversation: ask manual fill or tell me, fill form, show review, ask confirm.
Confirm accepts: "haan", "ok", "confirm", "theek hai", "kar do". Agent asks naturally: "Sir, order confirm kar doon?" Never show route/path-like text like "order confirm" as a label to customer.

ERROR 3 WELCOME UI POLISH ONLY: Black welcome screen greeting box border/round box looks odd, Start Shopping and Manual Shopping buttons look odd. Make welcome clean and pretty: soft greeting text without heavy box border, neat buttons, good spacing. Character stays as-is. No other design change anywhere.

ERROR 4 DEEP SAFE CLEANUP: Research remaining useless files again. Delete ONLY files proven unreferenced (grep imports/scripts/config/tests). If 1% doubt, KEEP. Project must have zero effect: tsc + all suites + storefront load must pass after cleanup. List deleted with proof.

VERIFY with exact conversation above in real Chrome text mode + screenshots welcome/manual/checkout. Report each error PASS/FAIL with evidence. No simulation-only claims.