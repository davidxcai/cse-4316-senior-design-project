import { Outlet } from "@tanstack/react-router"
import Sidebar from "./Sidebar"

export default function AppShell() {
  return (
    <div className="signify-app drawer drawer-open" data-theme="signify">
      <input
        id="app-sidebar"
        type="checkbox"
        className="drawer-toggle"
        aria-label="Sidebar"
      />
      {/* The desktop gutter reserves room for the hover overlay without moving the page. */}
      <main className="signify-main drawer-content">
        <div className="mx-auto w-full max-w-5xl">
          <Outlet />
        </div>
      </main>
      <div className="drawer-side overflow-visible">
        <Sidebar />
      </div>
    </div>
  )
}
