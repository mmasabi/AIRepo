# Sufra Week

iPhone app (Expo / React Native) that plans a week of meals for a household, builds the grocery list, and hands it to Talabat or InstaShop to order.

```sh
npm install
npm start           # run it (press w for the browser)
npm test
npm run typecheck
```

- `src/data/recipes.ts`: recipes and ingredients. Add recipes here.
- `src/logic/`: planning, grocery totals, orders (tested in `tests/`)
- `src/screens/`: the four tabs
- `src/logic/orders.ts`: shop links. Partner or referral links go here.

Publishing: [docs/APP_STORE.md](docs/APP_STORE.md). Privacy policy: [docs/PRIVACY.md](docs/PRIVACY.md).
