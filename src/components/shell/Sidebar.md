# Sidebar

Existing daisyUI menu with the Signify brand, Home and Practice links, and the
signed-in user card linking to Profile. Active navigation uses the router's
`menu-active` class, with theme color and an indicator dot.

## Hover-expand overlay

The custom wrapper is necessary because expanding the drawer's grid column
would move the page. A 4rem slot stays fixed while its absolutely positioned
aside expands to 14rem on hover or keyboard-visible focus.

Mouse and focus handlers remain on the aside. Focus leaving the aside closes
it. Labels render from React state; collapsed links keep accessible names.
Icons keep their position while labels are revealed.

AppShell must retain `drawer-side overflow-visible` so the overlay isn't
clipped. Width and shadow transition for 200ms, disabled for reduced motion.

There is no pinned state, collapse toggle, tooltip, upsell, or extra navigation.
