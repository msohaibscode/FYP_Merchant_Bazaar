Merchant Bazaar frontend mein sirf ye 4 fixes karo. Design, layout aur colors mat badlo. Backend ko mat chhedo. Har fix ke baad test karke batao kya verify kiya.

1. Panel reopen par mic dobara on karo
Bug: Shop Manually dabane ke baad jab customer AI Salesman button se panel dobara kholta hai, mic on nahi hota aur agent Ready par atak jata hai. reactivateAgent() mein mic dobara start karo, taake panel khulte hi agent sunna shuru kare.

2. Text input wapas lao
AssistantPanel mein text input box aur send button add karo, taake jo customer bolna na chahe ya jis ka browser voice support na kare, woh type karke baat kar sakay. Type kiya hua message wohi /chat flow use kare jo voice use karta hai, aur jawab awaaz mein bhi aaye aur screen par bhi dikhe.

3. Mic button panel mein dikhao
Panel mein mic on/off ka button rakho, taake customer ko pata ho agent sun raha hai ya nahi, aur woh khud mic band ya on kar sakay.

4. Stock 0 par Add to Cart band karo
Jis product ka stock 0 ho, us par Add to Cart button disabled ho aur Out of Stock likha aaye. Agent bhi stock 0 wali product recommend na kare, ye backend prompt mein check kar lo, lekin is task mein sirf frontend button fix karo.

Kaam khatam karke batao:
- Kaun si files badli
- Har fix kaise test kiya: panel band karke dobara khola to mic chala ya nahi, text bhej kar jawab aaya ya nahi, stock 0 product par button band hua ya nahi