import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";

export default defineConfig([
  ...nextVitals,
  // Existing state transitions need a separate, behavior-tested refactor.
  // New files retain the recommended error severity.
  {
    files: [
      "app/page.tsx",
      "src/features/league-shell/components/LeagueDashboard/LeagueDashboard.tsx",
      "src/features/league-shell/hooks/useLeagueDashboardData.ts",
      "src/features/matchups/MatchupsView.tsx",
      "src/features/statistics/components/PlayerPerformanceChart/PlayerPerformanceChart.tsx",
      "src/features/statistics/components/StatisticsView/StatisticsView.tsx",
      "src/hooks/useTheme.ts",
    ],
    rules: { "react-hooks/set-state-in-effect": "warn" },
  },
  globalIgnores([".next/**", ".next-build/**", "out/**", "next-env.d.ts"]),
]);
