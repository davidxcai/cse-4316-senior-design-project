import { IconHandStop, IconHome, IconTargetArrow } from "@tabler/icons-react"
import { Link } from "@tanstack/react-router"
import { useState } from "react"
import { useAuth } from "../../hooks/useAuth"
import UserCard from "./UserCard"

const NAV = [
  { to: "/home", label: "Home", Icon: IconHome },
  { to: "/practice", label: "Practice", Icon: IconTargetArrow },
] as const

export default function Sidebar() {
  const { user } = useAuth()
  const [hovering, setHovering] = useState(false)

  return (
    // Slot: holds the grid column at rail width. The aside overlays wider on hover/focus.
    <div className="relative h-full w-16">
      <aside
        onMouseEnter={() => setHovering(true)}
        onMouseLeave={() => {
          setHovering(false)
        }}
        onFocus={(e) => {
          // Only keyboard focus opens the overlay; mouse clicks are covered by hover.
          if (e.target.matches(":focus-visible")) {
            setHovering(true)
          }
        }}
        onBlur={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget)) setHovering(false)
        }}
        className={`signify-sidebar absolute inset-y-0 left-0 flex flex-col gap-2 overflow-hidden whitespace-nowrap bg-base-100 p-2 transition-[width,box-shadow] duration-200 ease-out motion-reduce:transition-none ${
          hovering ? "z-50 w-56 shadow-xl" : "w-16"
        }`}
      >
        {/* Icons keep the same x position in both widths, so the slide only reveals labels. */}
        <div className="flex items-center justify-between px-2">
          <div className="flex items-center gap-3 py-2">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-content shadow-sm">
              <IconHandStop size={22} aria-hidden />
            </span>
            {hovering && (
              <span className="text-xl font-extrabold tracking-tight">
                signify
              </span>
            )}
          </div>
        </div>

        <ul
          className="menu mt-8 w-full grow gap-2 p-0"
          aria-label="Main navigation"
        >
          {NAV.map(({ to, label, Icon }) => (
            <li key={to}>
              <Link
                to={to}
                className="relative gap-3 rounded-xl px-3 py-3 font-semibold"
                aria-label={hovering ? undefined : label}
                activeProps={{ className: "menu-active" }}
              >
                <Icon size={22} className="shrink-0" aria-hidden />
                {hovering && <span>{label}</span>}
              </Link>
            </li>
          ))}
        </ul>

        <UserCard name={user?.name ?? ""} showLabel={hovering} />
      </aside>
    </div>
  )
}
