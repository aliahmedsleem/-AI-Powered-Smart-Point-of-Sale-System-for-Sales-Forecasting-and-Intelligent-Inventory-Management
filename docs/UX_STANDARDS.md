# Aster POS — UI/UX Quality Standard

## Visual foundations
- Clean, information-dense but breathable SaaS dashboard with refined navy, cobalt blue, teal, and warm neutral surfaces.
- Inter for English/numeric content and IBM Plex Sans Arabic for Arabic text, with responsive typographic scale.
- Spacing uses a 4px base grid; predictable 8/12/16/24px rhythms.
- 12–16px corner radii for major surfaces, restrained shadows, consistent icon sizing.
- Light mode first; no decorative gradients that obstruct information.

## Accessibility
- WCAG 2.2 AA target: readable 4.5:1 body text, 3:1 focus indicators and UI component boundaries, keyboard operation.
- Every form field has a label; dynamic errors are conveyed in text and not by color alone.
- Touch targets 44×44px where practical; no icon-only action without an accessible name.
- Honor reduced-motion settings; never use autoplay or distracting animation.

## Layout and user flows
- Desktop navigation has persistent sidebar, top toolbar, and clear page title/actions.
- Tablet and mobile navigation collapse gracefully; POS checkout remains operable at 360px.
- Loading, empty, error, success, and confirmation states are first-class designs.
- Use explicit language for demo/sample/forecast data; never silently fabricate financial performance.
- Checkout must show product, quantity, unit price, subtotal, total, and confirmation feedback.

## Engineering quality gate
- TypeScript strict mode, production build, responsive spot-checks at 360, 768, 1024, 1440px.
- Test keyboard navigation, contrast, empty data states, network failures, and high-zoom settings.
- Backend order processing must use a single transaction with negative-stock prevention.
