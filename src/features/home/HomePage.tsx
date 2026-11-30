import StreakBanner from "./components/StreakBanner"
import UnitList from "./components/UnitList"

export default function HomePage() {
  return (
    <div className="signify-home flex flex-col gap-9">
      <StreakBanner />
      <UnitList />
    </div>
  )
}
