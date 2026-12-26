# Publishing to the App Store without a Mac

## 1. Accounts
- Apple Developer Program: https://developer.apple.com/programs/ (paid yearly; enrol as a company if you will sign contracts with shops)
- Expo, for cloud builds: https://expo.dev

## 2. Make it yours
- Check that the name "Sufra Week" is free on the App Store and as a trademark, or change `name` in `app.json`.
- Replace both `com.example.sufraweek` values in `app.json` with an ID you own. **The iOS one can't be changed after release.**
- Fill in `docs/PRIVACY.md` and host it at a public web address.

## 3. Build and upload (Windows, Linux or Mac, with Node installed)
```sh
npm install
npx eas-cli@latest login
npx eas-cli@latest init
npx eas-cli@latest build --platform ios --profile production
npx eas-cli@latest submit --platform ios
```
Sign in with your Apple account when asked. Expo creates the certificates.

## 4. Test on a real iPhone
Install the build through TestFlight. Check that "Open Talabat" and "Open InstaShop" do what you expect, and cook-test the recipes.

## 5. Fill in App Store Connect
- Availability: United Arab Emirates only. Primary language: English (UK).
- Category: Food & Drink. Price: Free.
- Subtitle: `Meal plans & grocery lists`
- Description: `Plan a week of meals in one tap. Choose how many people you cook for and what to avoid, swap anything you don't fancy, and get a single grocery list with the quantities added up. Then copy items into your favourite delivery app and keep track of what you spend.`
- Keywords: `meal planner,grocery list,recipes,family,dinner,arabic food,weekly menu,shopping`
- App Privacy: "Data Not Collected" (true for this version only; update it if you add accounts, analytics or payments).
- Screenshots from the TestFlight build, a privacy policy URL and a support URL.
- Don't use Talabat or InstaShop logos, or imply a partnership, without written permission.

## Earning a fee per order
This version is free and takes no fee, because the purchase happens inside the shop's app. Ways to earn:

1. **Referral commission:** the shop pays you per order you send. Needs an agreement with Talabat (which also owns InstaShop); their link then goes in `src/logic/orders.ts`.
2. **Partner checkout:** the shop gives you ordering access, and you add a service fee at checkout. Needs an agreement, a server and a payment provider. Groceries are physical goods, so they're paid by card or Apple Pay, not Apple's in-app purchase.
3. **Independent grocers:** agree a commission directly with local shops. Needs no permission from Talabat, but you run the ordering side.

Don't automate or scrape the shops' apps to place orders. It would be fragile and may breach their terms.
