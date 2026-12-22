---
name: frontend-design
description: Use when designing or substantially reshaping O mobile or marketing interfaces and the work needs intentional visual direction, accessibility, responsive behavior, and product-specific UX.
---

# O Frontend Design

Start from the user, screen purpose, and existing product language. Preserve established tokens and component patterns unless the task explicitly asks for a redesign.

## Surfaces

- `apps/onex-mobile`: React Native, Expo, NativeWind, touch-first interaction, safe areas, platform behavior, and accessible labels.
- `apps/onex-home`: Astro and SolidJS marketing pages with semantic HTML, responsive layout, and strong content hierarchy.
- `apps/onex-home-cms`: Strapi administration and content modeling; avoid styling changes unrelated to CMS workflows.

## Standards

- Build the shortest clear journey for the requested action.
- Use deliberate typography, spacing, hierarchy, and motion rather than generic template decoration.
- Check empty, loading, error, disabled, and long-content states.
- Preserve keyboard, screen-reader, contrast, and reduced-motion behavior where applicable.
- Avoid unnecessary React Effects and duplicated design primitives.
- Verify on the real target surface when tooling is available.

Do not introduce a new design system, font, icon library, or animation dependency for a local change without explicit justification.
