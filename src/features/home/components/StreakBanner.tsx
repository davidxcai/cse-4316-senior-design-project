import { IconFlame, IconStar } from "@tabler/icons-react"
import { useStreak } from "../../../hooks/useStreak"
import HomeError from "./HomeError"
import ResumeButton from "./ResumeButton"
import StatItem from "../../../components/StatItem"
import WeekStrip from "./WeekStrip"

export default function StreakBanner() {
  const { data, isPending, error } = useStreak()

  if (error) return <HomeError />
  if (isPending || !data)
    return (
      <div
        className="skeleton h-36 w-full rounded-3xl"
        role="status"
        aria-label="Loading streak"
      />
    )

  return (
    <section
      className="signify-streak card card-border bg-base-100 shadow-sm"
      aria-label="Weekly streak"
    >
      <div className="card-body gap-6 p-6 lg:p-8">
        <div className="flex flex-wrap items-center justify-between gap-6">
          <WeekStrip week={data.week} />
          <div className="flex items-center gap-6 rounded-2xl bg-base-200 px-5 py-3">
            <StatItem
              icon={IconFlame}
              value={data.current}
              label="Current streak"
              className="text-secondary"
            />
            <StatItem
              icon={IconStar}
              value={data.best}
              label="Best streak"
              className="text-primary"
            />
          </div>
        </div>
        <div className="card-actions justify-end">
          <ResumeButton />
        </div>
      </div>
    </section>
  )
}
