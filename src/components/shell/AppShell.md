# AppShell

Signed-in layout: daisyUI `drawer drawer-open`, with the active route in
`drawer-content` and the existing hover-expand sidebar in `drawer-side`.

`data-theme="signify"` opts signed-in routes into the Signify daisyUI theme.
Public routes retain their existing theme. Global theme and font wiring lives
in `src/index.css`; no entry-point, router, provider, or dependency changes are
required.

The sidebar reserves a 4rem rail and overlays to 14rem on hover or keyboard
focus. The main content's 12rem desktop left gutter leaves room for that overlay
without moving or covering page content. Content is capped at 64rem with a
smaller right gutter instead of fixed, oversized padding on both sides.
Below 768px the gutters reduce; mobile navigation remains out of scope.
